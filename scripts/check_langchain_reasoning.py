"""Does the LangChain path send DeepSeek's reasoning_content back? A live check.

A two-step tool conversation in thinking mode (the second query needs the
first one's result), run three ways:
  A. stock langchain_deepseek.ChatDeepSeek, every step with thinking on;
  B. stock ChatDeepSeek, first step produced with thinking off, then thinking on
     (what happens when one agent's history meets another setting);
  C. app.deep.model.DeepSeekChat, both of the above.
For each it prints whether the request payload carried reasoning_content on
the assistant messages and whether the API accepted it. Costs well under
CNY 0.01. Output is kept in eval/langchain_reasoning_check.txt.

Usage: python scripts/check_langchain_reasoning.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage  # noqa: E402
from langchain_core.tools import tool  # noqa: E402
from langchain_deepseek import ChatDeepSeek  # noqa: E402

from app.config import load_settings  # noqa: E402
from app.deep.model import DeepSeekChat, build_model  # noqa: E402
from app.tools import sql_tool  # noqa: E402

TASK = ("Step 1: run SELECT revenue % 9973 AS k FROM income_statements WHERE company_ticker='AAPL' AND fiscal_year=2025. "
        "Step 2: run a second query SELECT <k> * 3 AS answer with the k you got. Then reply with the answer only.")


@tool
def run_sql(sql: str) -> str:
    """Run one read-only SQL SELECT against the financial database and return the rows."""
    return sql_tool.format_result(sql_tool.run_sql(sql))


def stock(settings, thinking: bool) -> ChatDeepSeek:
    options = {"model": settings.chat_model, "api_key": settings.deepseek_api_key, "api_base": settings.deepseek_base_url,
               "temperature": 0.0, "max_tokens": 9000, "max_retries": 0,
               "extra_body": {"thinking": {"type": "enabled" if thinking else "disabled"}}}
    if thinking:
        options["reasoning_effort"] = "high"
    return ChatDeepSeek(**options)


def expected_answer() -> str:
    result = sql_tool.run_sql("SELECT (revenue % 9973) * 3 AS answer FROM income_statements "
                              "WHERE company_ticker='AAPL' AND fiscal_year=2025")
    return str(int(result.rows[0][0]))


def loop(first, rest, label: str, expected: str) -> None:
    """Run the conversation; `first` answers the first turn, `rest` the later ones."""
    messages = [SystemMessage("You are a careful assistant. Use the tool; never compute in your head."), HumanMessage(TASK)]
    sent, steps, error = [], 0, None
    for turn in range(5):
        model = (first if turn == 0 else rest).bind_tools([run_sql])
        payload = model.bound._get_request_payload(messages, **model.kwargs)
        assistants = [m for m in payload["messages"] if m["role"] == "assistant"]
        sent.append(f"{sum('reasoning_content' in m for m in assistants)}/{len(assistants)}")
        try:
            reply = model.invoke(messages)
        except Exception as exc:  # noqa: BLE001 - the point is to show the API's answer
            error = f"{type(exc).__name__}: HTTP {getattr(exc, 'status_code', '?')} {str(exc)[:110]}"
            break
        messages.append(reply)
        if not reply.tool_calls:
            break
        steps += 1
        for call in reply.tool_calls:
            messages.append(ToolMessage(run_sql.invoke(call["args"]), tool_call_id=call["id"]))
    answer = messages[-1].content if not error and not getattr(messages[-1], "tool_calls", None) else None
    reasoning = [len(m.additional_kwargs.get("reasoning_content") or "") for m in messages if m.type == "ai"]
    status = "OK  " if error is None and answer and expected in str(answer).replace(",", "") else "FAIL"
    print(f"{status} {label:58s} tool_steps={steps} reasoning_content sent per request (assistant messages)={sent} "
          f"reasoning chars received={reasoning} answer={str(answer)[:30]!r} error={error}")


def main() -> int:
    settings = load_settings()
    expected = expected_answer()
    print(f"model {settings.chat_model}; expected answer {expected}")
    loop(stock(settings, True), stock(settings, True), "A stock ChatDeepSeek, thinking on throughout", expected)
    loop(stock(settings, False), stock(settings, True), "B stock ChatDeepSeek, first turn thinking off, then on", expected)
    ours = build_model(settings, reasoning_effort="high")
    loop(ours, ours, "C DeepSeekChat, thinking on throughout", expected)
    loop(build_model(settings, reasoning_effort="none"), ours, "C DeepSeekChat, first turn thinking off, then on", expected)
    assert isinstance(ours, DeepSeekChat)
    return 0


if __name__ == "__main__":
    sys.exit(main())
