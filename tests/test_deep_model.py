"""DeepSeekChat: reasoning_content goes back to the API in thinking mode (offline)."""
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.config import Settings
from app.deep.model import DeepSeekChat, build_model, thinking_enabled

SETTINGS = Settings(deepseek_api_key="test-key", openai_api_key="test-key")


def conversation():
    first = AIMessage("", tool_calls=[{"name": "run_sql", "args": {"sql": "SELECT 1"}, "id": "c1", "type": "tool_call"}],
                      additional_kwargs={"reasoning_content": "I need the revenue first."})
    second = AIMessage("", tool_calls=[{"name": "run_sql", "args": {"sql": "SELECT 2"}, "id": "c2", "type": "tool_call"}])
    return [SystemMessage("s"), HumanMessage("q"), first, ToolMessage("1", tool_call_id="c1"),
            second, ToolMessage("2", tool_call_id="c2")]


def test_thinking_model_sends_reasoning_back_and_pads_missing_reasoning():
    model = build_model(SETTINGS, reasoning_effort="high")
    assert isinstance(model, DeepSeekChat)
    payload = model._get_request_payload(conversation())
    assert thinking_enabled(payload) and payload["reasoning_effort"] == "high"
    assistants = [m for m in payload["messages"] if m["role"] == "assistant"]
    assert [m["reasoning_content"] for m in assistants] == ["I need the revenue first.", ""]


def test_thinking_off_sends_no_reasoning_and_no_effort():
    model = build_model(SETTINGS, reasoning_effort="none")
    payload = model._get_request_payload(conversation())
    assert payload["extra_body"] == {"thinking": {"type": "disabled"}}
    assert "reasoning_effort" not in payload
    assert all("reasoning_content" not in m for m in payload["messages"])


def test_thinking_mode_gets_room_for_reasoning_tokens():
    assert build_model(SETTINGS, reasoning_effort="high").max_tokens > build_model(SETTINGS, reasoning_effort="none").max_tokens


def test_unknown_effort_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        build_model(SETTINGS, reasoning_effort="extreme")
