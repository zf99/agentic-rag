"""DeepSeek chat model for LangChain that keeps thinking mode usable with tools.

`langchain_deepseek.ChatDeepSeek` (1.2.1) stores the model's reasoning in
`AIMessage.additional_kwargs["reasoning_content"]` but does not send it back
on the next request. DeepSeek's thinking mode requires every earlier
assistant message of a tool conversation to carry `reasoning_content`
(HTTP 400 otherwise, see docs/deep_agent_debug_log.md DL-02 and DL-10).
`DeepSeekChat` restores the field on every assistant message of a
thinking-mode request and pads it with an empty string where a message has
none (a message produced with thinking off, or one written by middleware).

Offline tests: tests/test_deep_model.py. Live check:
scripts/check_langchain_reasoning.py.
"""
from __future__ import annotations

from typing import Any

from langchain_core.language_models import LanguageModelInput
from langchain_core.messages import AIMessage
from langchain_deepseek import ChatDeepSeek

from app.config import Settings

THINKING_EFFORTS = ("low", "high", "max")
MAX_OUTPUT_TOKENS = 32_000       # a three-company report in one write_file call is about 15,000 tokens
THINKING_EXTRA_TOKENS = 64_000   # DeepSeek counts reasoning inside max_tokens (valid range 1 to 393,216). With 8,192
                                 # a lead that reasoned for 27,191 tokens had its write_file call cut off (DL-21).
REQUEST_TIMEOUT_SECONDS = 300.0
MAX_RETRIES = 3                  # the OpenAI client's own retries on 429, 5xx, connection errors


def thinking_enabled(payload: dict[str, Any]) -> bool:
    return ((payload.get("extra_body") or {}).get("thinking") or {}).get("type") == "enabled"


class DeepSeekChat(ChatDeepSeek):
    """ChatDeepSeek that sends `reasoning_content` back in thinking mode."""

    def _get_request_payload(self, input_: LanguageModelInput, *, stop: list[str] | None = None,
                             **kwargs: Any) -> dict:
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        if not thinking_enabled(payload):
            return payload
        source = [m for m in self._convert_input(input_).to_messages() if isinstance(m, AIMessage)]
        target = [m for m in payload["messages"] if m.get("role") == "assistant"]
        aligned = len(source) == len(target)
        for position, message in enumerate(target):
            reasoning = source[position].additional_kwargs.get("reasoning_content") if aligned else None
            message["reasoning_content"] = reasoning or ""
        return payload


def build_model(settings: Settings, *, model: str | None = None, reasoning_effort: str | None = "high",
                max_tokens: int = MAX_OUTPUT_TOKENS) -> DeepSeekChat:
    """A DeepSeek chat model; `reasoning_effort` of None or "none" switches thinking off."""
    thinking = reasoning_effort in THINKING_EFFORTS
    if reasoning_effort not in (None, "none", *THINKING_EFFORTS):
        raise ValueError(f"reasoning_effort must be none, low, high or max, got {reasoning_effort!r}")
    options: dict[str, Any] = {
        "model": model or settings.chat_model,
        "api_key": settings.deepseek_api_key,
        "api_base": settings.deepseek_base_url,
        "temperature": 0.0,
        "max_tokens": max_tokens + (THINKING_EXTRA_TOKENS if thinking else 0),
        "timeout": REQUEST_TIMEOUT_SECONDS,
        "max_retries": MAX_RETRIES,
        "extra_body": {"thinking": {"type": "enabled" if thinking else "disabled"}},
    }
    if thinking:
        options["reasoning_effort"] = reasoning_effort
    return DeepSeekChat(**options)
