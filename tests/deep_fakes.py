"""A scripted chat model for offline tests of the Deep Agent.

`responder(who, messages, tool_names)` returns the next AIMessage; `who` is
"lead", "financial_analyst", "filing_reader" or "fact_checker", recognised by
the first words of the system prompt. Every request is recorded in `calls`.
"""
from __future__ import annotations

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

ROLES = (("You are the lead analyst", "lead"), ("You are an equity research analyst", "lead"),
         ("You are the financial analyst", "financial_analyst"), ("You read ONE 10-K filing", "filing_reader"),
         ("You are the fact checker", "fact_checker"))


def role_of(messages) -> str:
    system = next((m.text for m in messages if isinstance(m, SystemMessage)), "")
    return next((role for start, role in ROLES if system.startswith(start)), "unknown")


def call(name: str, args: dict[str, Any], call_id: str) -> dict[str, Any]:
    return {"name": name, "args": args, "id": call_id, "type": "tool_call"}


class ScriptedChatModel(BaseChatModel):
    responder: Any
    calls: list = []
    usage: dict = {"input_tokens": 1000, "output_tokens": 100, "total_tokens": 1100,
                   "input_token_details": {"cache_read": 600}, "output_token_details": {"reasoning": 10}}

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self.bind(tools=[convert_to_openai_tool(tool) for tool in tools], tool_choice=tool_choice)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        names = [tool["function"]["name"] for tool in kwargs.get("tools") or []]
        who = role_of(messages)
        self.calls.append({"who": who, "tools": names, "tool_choice": kwargs.get("tool_choice"),
                           "messages": list(messages),
                           "descriptions": {tool["function"]["name"]: tool["function"].get("description", "")
                                            for tool in kwargs.get("tools") or []}})
        message = self.responder(who, messages, names)
        if message.usage_metadata is None:
            message.usage_metadata = dict(self.usage)
        return ChatResult(generations=[ChatGeneration(message=message)])

    @property
    def _llm_type(self) -> str:
        return "scripted"
