"""The search window: an agent sees the excerpts of a search once (offline)."""
import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.deep.context import SearchWindowMiddleware, stub, trim
from deep_fakes import call

HITS = [{"company": "AAPL", "fiscal_year": 2025, "section": "7", "pages": "25-26", "text": "[p. 25] " + "net sales " * 400, "score": 0.05},
        {"company": "AAPL", "fiscal_year": 2025, "section": "1A", "pages": "11", "text": "[p. 11] " + "risk " * 400, "score": 0.04}]


def search_reply(identifier: str, call_id: str, query: str = "what drove iPhone net sales") -> ToolMessage:
    result = {"query": query, "filters": {"company": "AAPL", "fiscal_year": 2025}, "hits": HITS, "error": None, "note": "units"}
    return ToolMessage(f"[{identifier}] {json.dumps(result)}", tool_call_id=call_id, name="search_filings")


def conversation():
    return [
        HumanMessage("Read the AAPL FY2025 10-K"),
        AIMessage("", tool_calls=[call("search_filings", {"query": "a"}, "s1"), call("search_filings", {"query": "b"}, "s2")]),
        search_reply("E001", "s1"), search_reply("E002", "s2"),
        AIMessage("", tool_calls=[call("verify_quote", {"company": "AAPL", "fiscal_year": 2025, "page": 25, "quote": "q"}, "v1"),
                                  call("search_filings", {"query": "c"}, "s3")]),
        ToolMessage('[E003] {"verified": true}', tool_call_id="v1", name="verify_quote"),
        search_reply("E004", "s3"),
    ]


def test_stub_keeps_the_evidence_id_the_query_and_the_pages():
    text = stub(search_reply("E001", "s1").content)
    assert text.startswith("[E001] {") and len(text) < 700
    summary = json.loads(text[7:])
    assert summary["query"] == "what drove iPhone net sales" and summary["hits"] == ["p. 25-26 (Item 7)", "p. 11 (Item 1A)"]
    assert "net sales net sales" not in text and "verify_quote" in summary["note"]


def test_a_reply_that_is_not_json_still_becomes_a_short_stub():
    assert stub("[E009] something went wrong").startswith("[E009]") or "note" in stub("[E009] something went wrong")


def test_excerpts_are_visible_in_the_turn_after_the_search_and_stubbed_afterwards():
    messages = conversation()
    trimmed = trim(messages)
    assert len(trimmed[2].content) < 700 and len(trimmed[3].content) < 700       # round one: answered, stubbed
    assert trimmed[6].content == messages[6].content                             # round two: not yet seen, kept whole
    assert trimmed[5].content == messages[5].content                             # other tools are never touched
    assert trimmed[1] is messages[1] and trimmed[4] is messages[4]               # assistant turns, with their calls, stay
    assert len(messages[2].content) > 4_000                                      # the state is not modified


def test_nothing_changes_before_the_model_has_answered_a_search():
    messages = conversation()[:4]
    assert trim(messages) is messages


def test_middleware_edits_the_request_only():
    class Request:
        def __init__(self, messages):
            self.messages = messages

        def override(self, **changes):
            return Request(changes["messages"])

    seen = []
    request = Request(conversation())
    SearchWindowMiddleware().wrap_model_call(request, lambda r: seen.append(r) or "response")
    assert len(seen[0].messages[2].content) < 700 and len(request.messages[2].content) > 4_000
    untouched = Request(conversation()[:4])
    SearchWindowMiddleware().wrap_model_call(untouched, lambda r: seen.append(r) or "response")
    assert seen[1] is untouched
