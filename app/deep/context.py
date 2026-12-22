"""Keeping a subagent's context small: search excerpts are shown to the model once.

Why. A search_filings reply is 5,000 to 9,000 tokens of excerpts, and every
later model call sends the whole conversation again. Ten searches kept in
context therefore cost about 70,000 tokens on every call: the first trial run
used 864,000 tokens to read one filing in 14 calls, almost all of it old
excerpts sent again and again.

What the reader needs. An excerpt matters until the reader has copied its
quotations out of it with verify_quote. After that the quotation lives in the
arguments of the reader's own tool call, with its page and evidence id.

What this does. `SearchWindowMiddleware` lets the model see the excerpts of a
search in the model call right after the search, and replaces them in every
later request by a stub that keeps the evidence id, the query and the pages of
the hits. Only the request is edited: the agent's state, the transcript and
the evidence log keep the full text. The reader's prompt states the rule, so
the reader verifies what it wants to keep in the turn in which it sees it.

Cost of the edit: the request prefix changes where a reply turns into a stub,
so the provider's prompt cache misses from that point on. What follows that
point is small by then, which is the purpose.
"""
from __future__ import annotations

import json
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, ToolMessage

SEARCH_TOOL = "search_filings"
STUB_NOTE = ("excerpts removed from your context: you saw them in the turn after this search. Quotations you verified "
             "from them are in your verify_quote calls. Search again only if you need a passage you did not verify.")


def stub(content: str) -> str:
    """A search reply reduced to its evidence id, query and hit pages."""
    text = str(content)
    head, brace = text[: text.find("{")].strip() if "{" in text else "", text.find("{")
    try:
        result = json.loads(text[brace:]) if brace >= 0 else {}
    except ValueError:
        result = {}
    hits = [f"p. {hit.get('pages')} (Item {hit.get('section')})" for hit in result.get("hits") or []]
    summary: dict[str, Any] = {"query": result.get("query"), "filters": result.get("filters"), "hits": hits, "note": STUB_NOTE}
    if result.get("error"):
        summary["error"] = result["error"]
    return f"{head} {json.dumps(summary, ensure_ascii=False)}".strip()


def trim(messages: list[Any], tool_name: str = SEARCH_TOOL) -> list[Any]:
    """`messages` with every search reply stubbed that the model has already answered once.

    A reply has been answered when an assistant message follows it. Returns
    the same list object when nothing changes.
    """
    last_ai = max((i for i, message in enumerate(messages) if isinstance(message, AIMessage)), default=-1)
    names = {call["id"]: call["name"] for message in messages if isinstance(message, AIMessage)
             for call in message.tool_calls}
    edited = None
    for i, message in enumerate(messages[: last_ai + 1]):
        if not isinstance(message, ToolMessage) or names.get(message.tool_call_id, message.name) != tool_name:
            continue
        if edited is None:
            edited = list(messages)
        edited[i] = message.model_copy(update={"content": stub(message.content)})
    return messages if edited is None else edited


class SearchWindowMiddleware(AgentMiddleware):
    """Shows each search_filings reply to the model once; later requests carry a stub instead."""

    def __init__(self, tool_name: str = SEARCH_TOOL):
        super().__init__()
        self.tool_name = tool_name

    def wrap_model_call(self, request, handler):
        messages = trim(request.messages, self.tool_name)
        if messages is not request.messages:
            request = request.override(messages=messages)
        return handler(request)
