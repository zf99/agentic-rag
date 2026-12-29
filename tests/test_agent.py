"""Spec for app/agent.py. Run: pytest tests/test_agent.py

No network: the model is a scripted ChatFn that replays ModelTurns and records
what it was asked; search_filings is a canned executor; run_sql runs for real
against data/financials.db (read-only, milliseconds). The model adapter is
tested against a fake create() shaped like the OpenAI client's response, and
against one that enforces DeepSeek's thinking-mode rule about reasoning_content.
"""
from __future__ import annotations

import copy
import json
import os
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import openai
import pytest

try:                                  # openai >= 3 vendors httpx as httpx2
    import httpx2 as httpx
except ImportError:                   # pragma: no cover
    import httpx

from app import agent, budget
from app.agent import ModelTurn, ToolRequest
from app.coverage import V1, Coverage
from app.tools import pdf_tool

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "financials.db"
AAPL_REVENUE_SQL = ("SELECT revenue FROM income_statements "
                    "WHERE company_ticker='AAPL' AND fiscal_year=2025 AND period_type='FY'")
AAPL_REVENUE = 416161000000
QUESTION = "What was Apple's total net revenue in fiscal year 2025?"


# ---- fakes -------------------------------------------------------------------

def turn(content="", calls=(), reasoning=None, usage=None, finish=None) -> ModelTurn:
    calls = list(calls)
    return ModelTurn(
        content=content, tool_calls=calls, reasoning=reasoning,
        finish_reason=finish or ("tool_calls" if calls else "stop"),
        usage=usage or {"prompt_tokens": 100, "completion_tokens": 10, "reasoning_tokens": 2, "cached_tokens": 50},
    )


_ids = iter(range(1, 10_000))


def call(name, arguments, purpose=None) -> ToolRequest:
    """arguments: a dict (serialised with purpose added) or a raw string sent as is."""
    if isinstance(arguments, dict):
        arguments = json.dumps({**arguments, **({"purpose": purpose} if purpose else {})})
    return ToolRequest(id=f"call_{next(_ids)}", name=name, arguments=arguments)


class ScriptedChat:
    """A ChatFn that replays turns and records (messages, tools, tool_choice) per call."""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.calls: list[tuple[list[dict], list[dict], str]] = []

    def __call__(self, messages, tools, tool_choice):
        self.calls.append((copy.deepcopy(messages), tools, tool_choice))
        assert self.turns, "the loop asked for more turns than scripted"
        return self.turns.pop(0)

    @property
    def tool_choices(self):
        return [c[2] for c in self.calls]


def fake_search(arguments) -> str:
    hits = [{
        "company": arguments.get("company") or "GOOGL", "fiscal_year": arguments.get("fiscal_year") or 2025,
        "section": "7", "pages": "36-37", "score": 0.0487,
        "text": "YouTube ads revenues increased $4.2 billion from 2024 to 2025.\n\nYouTube ads | 36,147 | 40,367",
    }]
    filters = {k: arguments[k] for k in ("company", "fiscal_year", "section") if arguments.get(k) is not None}
    return pdf_tool.format_result(pdf_tool.SearchResult(query=arguments["query"], filters=filters, hits=hits))


@pytest.fixture
def tools():
    return agent.build_tools(DB_PATH)


@pytest.fixture
def executors():
    return {"run_sql": agent.sql_executor(DB_PATH), "search_filings": fake_search}


def run(chat, executors, tools, question=QUESTION, **kw):
    return agent.run_agent(question, chat_fn=chat, executors=executors, tools=tools, **kw)


# ---- prompt and tools --------------------------------------------------------

def test_tools_are_the_two_specs_with_the_live_schema(tools):
    assert [t["function"]["name"] for t in tools] == list(agent.TOOL_NAMES) == ["run_sql", "search_filings"]
    assert "income_statements" in tools[0]["function"]["description"]


def test_system_prompt_states_data_bounds_rules_and_format():
    for must in ("run_sql", "search_filings", "2023-2025", "2024 and 2025", "September", "June", "December",
                 "figure or a fact from memory", "arithmetic in SQL", "Stop as soon as", "say so", "billion",
                 "10-K, p.", "[p. N]"):
        assert must in agent.SYSTEM_PROMPT, must


def test_system_prompt_states_the_bounds_of_another_dataset():
    wider = Coverage(sql_years=(("AAPL", 2019, 2026), ("MSFT", 2019, 2026), ("GOOGL", 2019, 2025)),
                     filings=(("AAPL", (2023, 2024, 2025, 2026)), ("MSFT", (2023, 2024, 2025, 2026)),
                              ("GOOGL", (2023, 2024, 2025))))
    prompt = agent.build_system_prompt(wider)
    for must in ("fiscal years 2019-2026 (GOOGL 2019-2025)", "the eleven 10-K filings",
                 "AAPL and MSFT: fiscal years 2023 to 2026; GOOGL: fiscal years 2023 to 2025",
                 "narrative from before FY2023"):
        assert must in prompt, must
    assert "2023-2025" not in prompt and "{" not in prompt
    assert agent.build_system_prompt() == agent.SYSTEM_PROMPT


def test_system_prompt_names_the_price_range_only_for_a_dataset_that_has_prices():
    from dataclasses import replace
    priced = replace(V1, prices=("2018-12-31", "2026-12-21", ("AAPL", "MSFT", "GOOGL", "QQQ", "SPY")))
    prompt = agent.build_system_prompt(priced)
    assert "daily closing share prices of AAPL, MSFT, GOOGL, QQQ, SPY (SPY and QQQ are index funds) from 2018-12-31 to 2026-12-21" in prompt
    assert "No price after 2026-12-21 exists in the data." in prompt
    assert prompt.replace(priced.prices_sentence(), "") == agent.SYSTEM_PROMPT          # nothing else changes
    assert "share price" not in agent.SYSTEM_PROMPT and V1.prices is None and V1.prices_sentence() == ""


# ---- executors ---------------------------------------------------------------

def test_sql_executor_runs_against_the_database():
    payload = json.loads(agent.sql_executor(DB_PATH)({"sql": "SELECT count(*) FROM companies", "purpose": "count"}))
    assert payload["rows"] == [[3]] and payload["error"] is None


def test_sql_executor_returns_rejections_as_json():
    payload = json.loads(agent.sql_executor(DB_PATH)({"sql": "DELETE FROM companies"}))
    assert payload["error"].startswith("rejected")


def test_search_executor_maps_arguments_and_drops_the_rest(monkeypatch):
    seen = {}

    def fake_run_search(query, **kw):
        seen.update(query=query, **kw)
        return pdf_tool.SearchResult(query=query)

    monkeypatch.setattr(pdf_tool, "run_search", fake_run_search)
    out = agent.search_executor(Path("/p"), Path("/i"))(
        {"query": "x", "company": "AAPL", "fiscal_year": 2025, "section": "1A", "top_k": 3, "purpose": "p", "junk": 1})
    assert json.loads(out)["hits"] == []
    assert seen == {"query": "x", "company": "AAPL", "fiscal_year": 2025, "section": "1A", "top_k": 3,
                    "pdf_dir": Path("/p"), "index_dir": Path("/i")}


def test_search_executor_defaults_the_optional_arguments(monkeypatch):
    seen = {}
    monkeypatch.setattr(pdf_tool, "run_search",
                        lambda query, **kw: (seen.update(kw), pdf_tool.SearchResult(query=query))[1])
    agent.search_executor()({"query": "x"})
    assert seen["top_k"] == pdf_tool.DEFAULT_TOP_K
    assert seen["company"] is None and seen["fiscal_year"] is None and seen["section"] is None


def test_default_executors_cover_both_tools():
    from app.config import Settings
    executors = agent.default_executors(Settings(deepseek_api_key="x", db_path=DB_PATH))
    assert set(executors) == set(agent.TOOL_NAMES)
    assert json.loads(executors["run_sql"]({"sql": "SELECT 1"}))["rows"] == [[1]]


# ---- the loop: happy paths ---------------------------------------------------

def test_sql_question_is_answered_in_two_model_calls(executors, tools):
    chat = ScriptedChat(
        turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL}, purpose="Apple FY2025 revenue")],
             reasoning="The user wants revenue."),
        turn("Apple's total net revenue was $416.2 billion in FY2025 (income_statements)."),
    )
    result = run(chat, executors, tools)
    assert result.ok and result.stop_reason == "answer"
    assert result.answer.startswith("Apple's total net revenue was $416.2 billion")
    assert chat.tool_choices == ["auto", "auto"]
    # The second call saw the system prompt, the question, the assistant's tool
    # call in OpenAI format, and one tool message answering it by id.
    messages = chat.calls[1][0]
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "tool"]
    assert messages[0]["content"] == agent.SYSTEM_PROMPT and messages[1]["content"] == QUESTION
    (tool_call,) = messages[2]["tool_calls"]
    assert tool_call["type"] == "function" and tool_call["function"]["name"] == "run_sql"
    assert json.loads(tool_call["function"]["arguments"])["sql"] == AAPL_REVENUE_SQL
    assert messages[3]["tool_call_id"] == tool_call["id"]
    assert json.loads(messages[3]["content"])["rows"] == [[AAPL_REVENUE]]
    # Evidence comes from what the model saw; steps log the run in order.
    assert result.evidence["filings"] == []
    (sql,) = result.evidence["sql"]
    assert sql["purpose"] == "Apple FY2025 revenue" and sql["sql"] == AAPL_REVENUE_SQL
    assert sql["rows"] == [[AAPL_REVENUE]] and sql["columns"] == ["revenue"]
    assert sql["error"] is None and sql["truncated"] is False
    assert [s["type"] for s in result.steps] == ["model", "tool", "model"]
    assert result.steps[0]["tool_calls"] == ["run_sql"] and result.steps[0]["reasoning"] == "The user wants revenue."
    assert result.steps[1]["name"] == "run_sql" and result.steps[1]["purpose"] == "Apple FY2025 revenue"
    assert result.steps[1]["ok"] is True and result.steps[1]["duplicate"] is False
    assert result.usage.calls == 2 and result.elapsed > 0


def test_parallel_tool_calls_get_one_tool_message_each_in_order(executors, tools):
    chat = ScriptedChat(
        turn("Let me check both.", calls=[
            call("search_filings", {"query": "YouTube ads revenues", "company": "GOOGL", "fiscal_year": 2025},
                 purpose="find the YouTube row"),
            call("run_sql", {"sql": "SELECT revenue FROM income_statements WHERE company_ticker='GOOGL' "
                                    "AND fiscal_year=2025 AND period_type='FY'"}),
        ]),
        turn("YouTube ads revenue was $40.4 billion in FY2025 (GOOGL FY2025 10-K, p. 36)."),
    )
    result = run(chat, executors, tools, question="How did YouTube ads revenue change?")
    messages = chat.calls[1][0]
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "tool", "tool"]
    ids = [c["id"] for c in messages[2]["tool_calls"]]
    assert [m["tool_call_id"] for m in messages[3:]] == ids
    assert "hits" in json.loads(messages[3]["content"]) and "rows" in json.loads(messages[4]["content"])
    assert len(result.evidence["filings"]) == 1 and len(result.evidence["sql"]) == 1
    filing = result.evidence["filings"][0]
    assert filing["purpose"] == "find the YouTube row" and filing["query"] == "YouTube ads revenues"
    assert filing["filters"] == {"company": "GOOGL", "fiscal_year": 2025}
    assert filing["hits"][0]["pages"] == "36-37" and filing["error"] is None
    assert result.steps[0]["content"] == "Let me check both."       # a progress note, not the answer
    assert result.answer.startswith("YouTube ads revenue was")


def test_reasoning_is_passed_back_unless_switched_off(executors, tools):
    def script():
        return (turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})], reasoning="thinking"), turn("Done."))

    assert agent.PASS_REASONING_BACK is True          # DeepSeek's thinking mode answers 400 without it
    chat = ScriptedChat(*script())
    run(chat, executors, tools)
    assert chat.calls[1][0][2]["reasoning_content"] == "thinking"
    chat = ScriptedChat(*script())
    run(chat, executors, tools, pass_reasoning=False)
    assert "reasoning_content" not in chat.calls[1][0][2]


def test_a_turn_without_reasoning_is_appended_without_the_field(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})], reasoning=None), turn("Done."))
    run(chat, executors, tools)
    assert "reasoning_content" not in chat.calls[1][0][2]      # the adapter adds "" when the request needs it
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})], reasoning=""), turn("Done."))
    run(chat, executors, tools)
    assert chat.calls[1][0][2]["reasoning_content"] == ""      # an empty reasoning the model sent is kept


# ---- the loop: guards --------------------------------------------------------

def test_duplicate_call_is_not_executed_again(executors, tools):
    chat = ScriptedChat(
        turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL}, purpose="first")]),
        # Same tool and arguments (purpose and key order aside) -> not run again.
        turn(calls=[ToolRequest("call_dup", "run_sql", json.dumps({"purpose": "again", "sql": AAPL_REVENUE_SQL}))]),
        turn("Answer."),
    )
    result = run(chat, executors, tools)
    assert result.answer == "Answer."
    second = chat.calls[2][0][-1]
    assert second["tool_call_id"] == "call_dup" and "duplicate" in json.loads(second["content"])["error"]
    assert len(result.evidence["sql"]) == 1
    assert [s["duplicate"] for s in result.steps if s["type"] == "tool"] == [False, True]


def test_bad_json_arguments_go_back_to_the_model_as_an_error(executors, tools):
    chat = ScriptedChat(turn(calls=[ToolRequest("call_bad", "run_sql", '{"sql": "SELECT 1"')]), turn("Answer."))
    result = run(chat, executors, tools)
    message = chat.calls[1][0][-1]
    assert message["tool_call_id"] == "call_bad" and "JSON" in json.loads(message["content"])["error"]
    assert result.ok and result.evidence == {"sql": [], "filings": []}
    assert result.steps[1]["ok"] is False


def test_non_object_arguments_are_an_error_too(executors, tools):
    chat = ScriptedChat(turn(calls=[ToolRequest("c", "run_sql", '["SELECT 1"]')]), turn("Answer."))
    result = run(chat, executors, tools)
    assert "error" in json.loads(chat.calls[1][0][-1]["content"]) and result.evidence["sql"] == []


def test_unknown_tool_name_is_reported(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_python", {"code": "1+1"})]), turn("Answer."))
    result = run(chat, executors, tools)
    assert "unknown tool" in json.loads(chat.calls[1][0][-1]["content"])["error"]
    assert result.ok and result.evidence == {"sql": [], "filings": []}


def test_tool_errors_are_evidence_and_the_loop_continues(executors, tools):
    chat = ScriptedChat(
        turn(calls=[call("run_sql", {"sql": "DELETE FROM companies"})]),
        turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]),
        turn("Answer."),
    )
    result = run(chat, executors, tools)
    assert result.ok and result.answer == "Answer."
    assert result.evidence["sql"][0]["error"].startswith("rejected")
    assert result.evidence["sql"][1]["rows"] == [[AAPL_REVENUE]]
    assert [s["ok"] for s in result.steps if s["type"] == "tool"] == [False, True]


def test_answer_without_any_tool_call_is_retried_once_with_required(executors, tools):
    chat = ScriptedChat(
        turn("Apple's revenue was about $400 billion."),           # from memory: not accepted
        turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]),  # the required retry
        turn("Apple's revenue was $416.2 billion in FY2025."),
    )
    result = run(chat, executors, tools)
    assert chat.tool_choices == ["auto", "required", "auto"]
    assert chat.calls[1][0] == chat.calls[0][0]                   # asked again on the same messages
    assert result.answer == "Apple's revenue was $416.2 billion in FY2025." and result.stop_reason == "answer"


def test_required_retry_that_still_answers_is_accepted(executors, tools):
    chat = ScriptedChat(turn("The data does not cover Tesla."), turn("The data does not cover Tesla."))
    result = run(chat, executors, tools, question="What was Tesla's revenue?")
    assert chat.tool_choices == ["auto", "required"]
    assert result.answer == "The data does not cover Tesla." and result.stop_reason == "answer" and result.ok


def test_no_required_retry_once_a_tool_has_run(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Answer."))
    run(chat, executors, tools)
    assert "required" not in chat.tool_choices


# ---- the loop: budgets -------------------------------------------------------

def test_max_steps_forces_an_answer_without_tools(executors, tools):
    chat = ScriptedChat(
        turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]),
        turn(calls=[call("search_filings", {"query": "why did it change"})]),
        turn("Partial answer from the evidence so far."),
    )
    result = run(chat, executors, tools, max_steps=2)
    assert chat.tool_choices == ["auto", "auto", "none"]
    assert chat.calls[2][0][-1] == {"role": "user", "content": agent.FORCED_ANSWER_NOTE}
    assert result.answer == "Partial answer from the evidence so far." and result.stop_reason == "max_steps"
    assert result.ok and len(result.evidence["sql"]) == 1 and len(result.evidence["filings"]) == 1
    assert result.steps[-1]["type"] == "model" and result.steps[-1]["tool_choice"] == "none"


def test_time_budget_forces_an_answer(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Out of time."))
    result = run(chat, executors, tools, time_budget=0.0)
    assert chat.tool_choices == ["auto", "none"]
    assert result.answer == "Out of time." and result.stop_reason == "time_budget"


def test_forced_answer_with_empty_content_falls_back(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn(""), turn("   "))
    result = run(chat, executors, tools, max_steps=1)
    assert chat.tool_choices == ["auto", "none", "none"]
    assert result.stop_reason == "max_steps" and result.answer and result.error


def test_empty_forced_answer_is_asked_once_more(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn(""), turn("From the evidence."))
    result = run(chat, executors, tools, max_steps=1)
    assert chat.tool_choices == ["auto", "none", "none"]
    assert result.answer == "From the evidence." and result.stop_reason == "max_steps" and result.ok


def test_empty_final_answer_is_asked_once_more(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn(""), turn("Answer."))
    result = run(chat, executors, tools)
    assert chat.tool_choices == ["auto", "auto", "auto"]
    assert result.answer == "Answer." and result.stop_reason == "answer" and result.ok


def test_two_empty_final_replies_end_with_an_error_and_keep_the_evidence(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn(""), turn(""))
    result = run(chat, executors, tools)
    assert result.stop_reason == "error" and result.error and result.answer.startswith("The assistant could not complete")
    assert result.evidence["sql"][0]["rows"] == [[AAPL_REVENUE]]


# ---- the loop: failures ------------------------------------------------------

def test_chat_failure_gives_an_error_result_not_an_exception(executors, tools):
    def broken(messages, tools, tool_choice):
        raise RuntimeError("boom")

    result = run(broken, executors, tools)
    assert not result.ok and result.stop_reason == "error" and "boom" in result.error
    assert result.answer == agent.FAILURE_ANSWER.format(error="boom")


def test_executor_failure_gives_an_error_result(tools):
    def exploding(arguments):
        raise ValueError("index missing")

    chat = ScriptedChat(turn(calls=[call("search_filings", {"query": "x"})]), turn("never"))
    result = run(chat, {"run_sql": agent.sql_executor(DB_PATH), "search_filings": exploding}, tools)
    assert result.stop_reason == "error" and "index missing" in result.error and result.answer


def test_empty_question_is_rejected_without_calling_the_model(executors, tools):
    chat = ScriptedChat()
    result = run(chat, executors, tools, question="   ")
    assert result.stop_reason == "error" and "question" in result.error and chat.calls == []


# ---- the loop: accounting ----------------------------------------------------

def test_usage_sums_every_model_call(executors, tools):
    chat = ScriptedChat(
        turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})],
             usage={"prompt_tokens": 2000, "completion_tokens": 150, "reasoning_tokens": 40, "cached_tokens": 0,
                    "cache_miss_tokens": 2000, "cost_cny": 0.0026}),
        turn("Answer.", usage={"prompt_tokens": 2300, "completion_tokens": 90}),   # details absent count as zero
    )
    result = run(chat, executors, tools)
    assert asdict(result.usage) == {"prompt_tokens": 4300, "completion_tokens": 240, "reasoning_tokens": 40,
                                    "cached_tokens": 0, "cache_miss_tokens": 2000, "calls": 2, "cost_cny": 0.0026}
    assert result.steps[0]["usage"]["prompt_tokens"] == 2000


def test_on_step_sees_every_step_in_order(executors, tools):
    seen = []
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Answer."))
    result = run(chat, executors, tools, on_step=seen.append)
    assert seen == result.steps and [s["step"] for s in seen] == [1, 1, 2]
    assert all(s["seconds"] >= 0 for s in seen)


def test_finish_reason_is_logged_and_a_truncated_answer_is_flagged(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Half an ans", finish="length"))
    result = run(chat, executors, tools)
    assert result.answer == "Half an ans" and result.truncated is True and result.ok
    assert [s["finish_reason"] for s in result.steps if s["type"] == "model"] == ["tool_calls", "length"]
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Whole answer."))
    assert run(chat, executors, tools).truncated is False


def test_on_step_errors_do_not_cost_the_answer(executors, tools):
    def listener(entry):
        raise RuntimeError("client went away")

    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Answer."))
    result = run(chat, executors, tools, on_step=listener)
    assert result.ok and result.answer == "Answer." and len(result.steps) == 3


def test_result_to_dict_is_json_with_the_api_fields(executors, tools):
    chat = ScriptedChat(turn(calls=[call("run_sql", {"sql": AAPL_REVENUE_SQL})]), turn("Answer."))
    payload = json.loads(json.dumps(run(chat, executors, tools).to_dict()))
    assert {"question", "answer", "evidence", "steps", "usage", "elapsed", "stop_reason", "error", "truncated"} <= set(payload)
    assert payload["usage"]["calls"] == 2 and set(payload["evidence"]) == {"sql", "filings"}


# ---- the model adapter -------------------------------------------------------

def openai_response(content="", tool_calls=(), reasoning=None, finish="stop", usage=True, details=True, cache=None):
    message = SimpleNamespace(
        content=content,
        tool_calls=[SimpleNamespace(id=i, type="function", function=SimpleNamespace(name=n, arguments=a))
                    for i, n, a in tool_calls] or None,
        model_extra={"reasoning_content": reasoning} if reasoning is not None else {},
    )
    usage_obj = SimpleNamespace(
        prompt_tokens=1946, completion_tokens=166,
        completion_tokens_details=SimpleNamespace(reasoning_tokens=37) if details else None,
        prompt_tokens_details=SimpleNamespace(cached_tokens=1945) if details else None,
    ) if usage else None
    if cache and usage_obj is not None:               # DeepSeek's own fields: (hit, miss)
        usage_obj.prompt_cache_hit_tokens, usage_obj.prompt_cache_miss_tokens = cache
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish)], usage=usage_obj)


def test_adapter_converts_the_response_and_passes_the_settings():
    seen = {}

    def create(**kw):
        seen.update(kw)
        return openai_response("Let me look.", [("call_1", "run_sql", '{"sql": "SELECT 1"}')],
                               reasoning="thinking", finish="tool_calls")

    chat = agent.openai_compat_chat_fn(create, model="m", reasoning_effort=None)
    got = chat([{"role": "user", "content": "q"}], [{"type": "function"}], "auto")
    assert seen["model"] == "m" and seen["tool_choice"] == "auto" and seen["tools"] == [{"type": "function"}]
    assert seen["messages"] == [{"role": "user", "content": "q"}]
    assert seen["temperature"] == agent.TEMPERATURE and seen["max_tokens"] == agent.MAX_TOKENS
    assert not seen.get("extra_body")                 # effort None: the provider's default, nothing sent
    assert got.content == "Let me look." and got.reasoning == "thinking" and got.finish_reason == "tool_calls"
    assert [(c.id, c.name, c.arguments) for c in got.tool_calls] == [("call_1", "run_sql", '{"sql": "SELECT 1"}')]
    assert got.usage == {"prompt_tokens": 1946, "completion_tokens": 166, "reasoning_tokens": 37,
                         "cached_tokens": 1945, "cache_miss_tokens": 1}


def test_adapter_handles_missing_content_details_and_usage():
    got = agent.openai_compat_chat_fn(lambda **kw: openai_response(None, usage=False), model="m")([], [], "none")
    assert got.content == "" and got.tool_calls == [] and got.reasoning is None
    assert got.usage == {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0, "cached_tokens": 0,
                         "cache_miss_tokens": 0}
    got = agent.openai_compat_chat_fn(lambda **kw: openai_response("x", details=False), model="m")([], [], "none")
    assert got.usage["reasoning_tokens"] == 0 and got.usage["cached_tokens"] == 0
    assert got.usage["cache_miss_tokens"] == 1946     # no cache information: every prompt token is a miss


def test_adapter_reads_deepseeks_cache_hit_and_miss_fields_and_prices_the_call():
    create = lambda **kw: openai_response("x", cache=(1500, 446))
    got = agent.openai_compat_chat_fn(create, model="m", cost_fn=lambda usage: 0.25)([], [], "auto")
    assert got.usage["cached_tokens"] == 1500 and got.usage["cache_miss_tokens"] == 446
    assert got.usage["cached_tokens"] + got.usage["cache_miss_tokens"] == got.usage["prompt_tokens"]
    assert got.usage["cost_cny"] == 0.25
    priced = agent.openai_compat_chat_fn(create, model="deepseek-flash",
                                         cost_fn=budget.deepseek_cost_fn("deepseek-flash"))([], [], "auto")
    off_peak = (1500 * 0.02 + 446 * 1.0 + 166 * 4.0) / 1e6
    assert priced.usage["cost_cny"] == pytest.approx(off_peak * (2 if budget.is_peak() else 1))


@pytest.mark.parametrize("effort,body", [
    (None, None),
    ("none", {"thinking": {"type": "disabled"}}),
    ("low", {"thinking": {"type": "enabled"}, "reasoning_effort": "low"}),
    ("high", {"thinking": {"type": "enabled"}, "reasoning_effort": "high"}),
    ("max", {"thinking": {"type": "enabled"}, "reasoning_effort": "max"}),
])
def test_adapter_maps_reasoning_effort_to_deepseeks_thinking_switch(effort, body):
    seen = {}
    chat = agent.openai_compat_chat_fn(lambda **kw: (seen.update(kw), openai_response("x"))[1],
                                       model="m", reasoning_effort=effort)
    chat([], [], "auto")
    assert seen.get("extra_body") == body
    thinking = effort in ("low", "high", "max")
    assert seen["max_tokens"] == agent.MAX_TOKENS + (agent.THINKING_EXTRA_TOKENS if thinking else 0)


def test_default_reasoning_effort_is_one_of_the_documented_values():
    assert agent.DEFAULT_REASONING_EFFORT in ("none", "low", "high", "max")


TOOL_TURN = {"role": "assistant", "content": "", "tool_calls": [
    {"id": "call_1", "type": "function", "function": {"name": "run_sql", "arguments": "{}"}}]}
TOOL_REPLY = {"role": "tool", "tool_call_id": "call_1", "content": "{}"}


def test_adapter_in_thinking_mode_sends_reasoning_content_with_every_tool_call_turn():
    seen = {}
    chat = agent.openai_compat_chat_fn(lambda **kw: (seen.update(kw), openai_response("x"))[1],
                                       model="m", reasoning_effort="high")
    with_reasoning = {**TOOL_TURN, "reasoning_content": "I need the revenue."}
    messages = [{"role": "user", "content": "q"}, with_reasoning, TOOL_REPLY, TOOL_TURN, TOOL_REPLY,
                {"role": "assistant", "content": "A note without tool calls."}]
    before = copy.deepcopy(messages)
    chat(messages, [], "auto")
    sent = seen["messages"]
    assert sent[1]["reasoning_content"] == "I need the revenue."      # real reasoning goes back as it is
    assert sent[3]["reasoning_content"] == ""                         # a turn without it gets the empty field
    assert "reasoning_content" not in sent[5] and "reasoning_content" not in sent[0]
    assert messages == before                                         # the caller's history is not modified


def test_adapter_with_thinking_off_leaves_the_messages_alone():
    seen = {}
    chat = agent.openai_compat_chat_fn(lambda **kw: (seen.update(kw), openai_response("x"))[1],
                                       model="m", reasoning_effort="none")
    messages = [{"role": "user", "content": "q"}, TOOL_TURN, TOOL_REPLY]
    chat(messages, [], "auto")
    assert seen["messages"] is messages


def test_adapter_sends_a_forced_tool_choice_with_thinking_off():
    # DeepSeek documents "required" and named tool choices as unsupported in thinking mode.
    seen = {}
    chat = agent.openai_compat_chat_fn(lambda **kw: (seen.update(kw), openai_response("x"))[1],
                                       model="m", reasoning_effort="high")
    chat([{"role": "user", "content": "q"}], [], "required")
    assert seen["extra_body"] == {"thinking": {"type": "disabled"}} and seen["max_tokens"] == agent.MAX_TOKENS
    chat([{"role": "user", "content": "q"}], [], "none")              # "none" is allowed in thinking mode
    assert seen["extra_body"]["thinking"] == {"type": "enabled"}


class DeepSeekLikeCreate:
    """A create() that applies the rule observed on DeepSeek's API on 2026-12-22: a thinking-mode request
    whose history has an assistant tool-call message without reasoning_content is rejected with HTTP 400."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests: list[dict] = []

    def __call__(self, **kwargs):
        self.requests.append(copy.deepcopy(kwargs))
        thinking = (kwargs.get("extra_body") or {}).get("thinking", {}).get("type") == "enabled"
        if thinking:
            for message in kwargs["messages"]:
                if message.get("role") == "assistant" and message.get("tool_calls") and "reasoning_content" not in message:
                    raise api_error(openai.BadRequestError, 400)
        reply = self.replies.pop(0)
        return reply(thinking) if callable(reply) else reply


def test_two_step_tool_loop_in_thinking_mode_passes_reasoning_back(executors, tools):
    sql = lambda ticker: json.dumps({"sql": AAPL_REVENUE_SQL.replace("AAPL", ticker)})
    create = DeepSeekLikeCreate(
        openai_response(tool_calls=[("call_a", "run_sql", sql("AAPL"))], reasoning="First Apple.", finish="tool_calls"),
        openai_response(tool_calls=[("call_b", "run_sql", sql("MSFT"))], reasoning="Now Microsoft.", finish="tool_calls"),
        openai_response("Apple $416.2 billion, Microsoft $281.7 billion.", reasoning="Both found."),
    )
    chat = agent.openai_compat_chat_fn(create, model="deepseek-flash", reasoning_effort="high")
    result = run(chat, executors, tools)
    assert result.ok and result.answer.startswith("Apple $416.2 billion") and result.usage.calls == 3
    third = create.requests[2]["messages"]
    assert [m.get("reasoning_content") for m in third if m["role"] == "assistant"] == ["First Apple.", "Now Microsoft."]
    assert [s["reasoning"] for s in result.steps if s["type"] == "model"] == ["First Apple.", "Now Microsoft.", "Both found."]
    # The same history without the field is what the provider rejects.
    stripped = [{k: v for k, v in m.items() if k != "reasoning_content"} for m in third]
    with pytest.raises(openai.BadRequestError):
        create(model="deepseek-flash", messages=stripped, extra_body=agent.thinking_fields("high"))


def test_loop_without_reasoning_pass_back_fails_in_thinking_mode(executors, tools):
    create = DeepSeekLikeCreate(
        openai_response(tool_calls=[("call_a", "run_sql", json.dumps({"sql": AAPL_REVENUE_SQL}))], reasoning=None,
                        finish="tool_calls"),
        openai_response("never reached"),
    )
    # A chat function that forwards the history as it is, which is what the old adapter did.
    def chat(messages, tools_, tool_choice):
        response = create(model="m", messages=messages, extra_body=agent.thinking_fields("high"))
        message = response.choices[0].message
        return ModelTurn(content=message.content or "", finish_reason=response.choices[0].finish_reason,
                         tool_calls=[ToolRequest(c.id, c.function.name, c.function.arguments) for c in message.tool_calls or []])
    result = run(chat, executors, tools, pass_reasoning=False)
    assert result.stop_reason == "error" and not result.ok


def test_required_retry_runs_without_thinking_and_the_next_thinking_call_still_passes(executors, tools):
    create = DeepSeekLikeCreate(
        openai_response("Apple's revenue was about $400 billion.", reasoning="I recall it."),      # from memory
        lambda thinking: openai_response(tool_calls=[("call_r", "run_sql", json.dumps({"sql": AAPL_REVENUE_SQL}))],
                                         reasoning="should not think" if thinking else None, finish="tool_calls"),
        openai_response("Apple's revenue was $416.2 billion in FY2025.", reasoning="Found."),
    )
    chat = agent.openai_compat_chat_fn(create, model="deepseek-flash", reasoning_effort="high")
    result = run(chat, executors, tools)
    assert result.ok and "416.2" in result.answer
    assert [r["tool_choice"] for r in create.requests] == ["auto", "required", "auto"]
    assert [r["extra_body"]["thinking"]["type"] for r in create.requests] == ["enabled", "disabled", "enabled"]
    (assistant,) = [m for m in create.requests[2]["messages"] if m["role"] == "assistant"]
    assert assistant["reasoning_content"] == ""       # produced without thinking, padded for the thinking request


def test_adapter_turns_http_402_into_insufficient_balance():
    attempts = []

    def create(**kw):
        attempts.append(1)
        raise api_error(openai.APIStatusError, 402)

    chat = agent.openai_compat_chat_fn(create, model="m", retries=2, backoff=0)
    with pytest.raises(budget.InsufficientBalance):
        chat([], [], "auto")
    assert len(attempts) == 1                         # not retried
    result = agent.run_agent(QUESTION, chat_fn=chat, executors={}, tools=[])
    assert result.stop_reason == "error" and "insufficient balance" in result.error


def api_error(cls, status):
    request = httpx.Request("POST", "https://api.deepseek.com/chat/completions")
    return cls("simulated", response=httpx.Response(status, request=request), body=None)


def test_adapter_retries_rate_limits_and_server_errors_then_succeeds():
    attempts = []

    def create(**kw):
        attempts.append(1)
        if len(attempts) == 1:
            raise api_error(openai.RateLimitError, 429)
        if len(attempts) == 2:
            raise api_error(openai.InternalServerError, 500)
        return openai_response("ok")

    chat = agent.openai_compat_chat_fn(create, model="m", retries=2, backoff=0)
    assert chat([], [], "auto").content == "ok" and len(attempts) == 3


def test_adapter_gives_up_after_the_retries():
    attempts = []

    def create(**kw):
        attempts.append(1)
        raise api_error(openai.RateLimitError, 429)

    chat = agent.openai_compat_chat_fn(create, model="m", retries=2, backoff=0)
    with pytest.raises(openai.RateLimitError):
        chat([], [], "auto")
    assert len(attempts) == 3


def test_adapter_does_not_retry_client_errors():
    attempts = []

    def create(**kw):
        attempts.append(1)
        raise api_error(openai.BadRequestError, 400)

    chat = agent.openai_compat_chat_fn(create, model="m", retries=2, backoff=0)
    with pytest.raises(openai.BadRequestError):
        chat([], [], "auto")
    assert len(attempts) == 1


def test_adapter_retries_connection_errors():
    attempts = []

    def create(**kw):
        attempts.append(1)
        if len(attempts) == 1:
            raise openai.APIConnectionError(request=httpx.Request("POST", "https://x"))
        return openai_response("ok")

    chat = agent.openai_compat_chat_fn(create, model="m", retries=1, backoff=0)
    assert chat([], [], "auto").content == "ok" and len(attempts) == 2


# ---- integration (real model) -----------------------------------------------

@pytest.mark.skipif(
    not (os.environ.get("RUN_INTEGRATION") and os.environ.get("DEEPSEEK_API_KEY")),
    reason="set RUN_INTEGRATION=1 and DEEPSEEK_API_KEY to call the chat model",
)
def test_integration_q001_with_the_real_model():
    result = agent.answer_question(QUESTION)
    assert result.ok, result.error
    assert "416.2" in result.answer and result.evidence["sql"]
    assert result.usage.calls >= 2 and result.elapsed < 60


def test_adapter_retries_timeouts_with_exponential_backoff(monkeypatch):
    waits, attempts = [], []
    monkeypatch.setattr(agent.time, 'sleep', waits.append)

    def create(**kwargs):
        attempts.append(1)
        if len(attempts) <= 2:
            raise openai.APITimeoutError(request=httpx.Request('POST', 'https://x'))
        return openai_response('ok')

    chat = agent.openai_compat_chat_fn(create, model='m', retries=2, backoff=0.25)
    assert chat([], [], 'auto').content == 'ok'
    assert waits == [0.25, 0.5] and len(attempts) == 3


def test_parallel_duplicate_requests_are_answered_but_only_executed_once(tools):
    executed = []

    def execute(arguments):
        executed.append(arguments)
        return json.dumps({'sql': 'SELECT 1', 'columns': ['value'], 'rows': [[1]],
                           'truncated': False, 'error': None})

    first = call('run_sql', {'sql': 'SELECT 1'}, purpose='first')
    second = call('run_sql', {'sql': 'SELECT 1'}, purpose='same query')
    chat = ScriptedChat(turn(calls=[first, second]), turn('Done.'))
    result = run(chat, {'run_sql': execute}, tools)
    assert result.ok and len(executed) == 1 and len(result.evidence['sql']) == 1
    replies = chat.calls[1][0][-2:]
    assert [m['tool_call_id'] for m in replies] == [first.id, second.id]
    assert 'duplicate' in json.loads(replies[1]['content'])['error']


def test_answer_question_wires_settings_client_and_real_sql(monkeypatch):
    from app.config import Settings

    seen, steps = {}, []
    responses = iter([
        openai_response(tool_calls=[('call_1', 'run_sql', json.dumps({'sql': AAPL_REVENUE_SQL}))]),
        openai_response('Apple revenue was $416.2 billion.'),
    ])

    def create(**kwargs):
        seen['model'] = kwargs['model']
        seen['extra_body'] = kwargs.get('extra_body')
        return next(responses)

    class FakeClient:
        chat = SimpleNamespace(completions=SimpleNamespace(create=create))

        def with_options(self, **kwargs):
            seen['options'] = kwargs
            return self

    monkeypatch.setattr(agent, 'ChatLLM', lambda settings: SimpleNamespace(client=FakeClient()))
    result = agent.answer_question(
        QUESTION, settings=Settings(deepseek_api_key='test-only', chat_model='fake-model', db_path=DB_PATH),
        on_step=steps.append, reasoning_effort="none",
    )
    assert result.ok and '416.2' in result.answer
    assert result.evidence['sql'][0]['rows'] == [[AAPL_REVENUE]]
    assert seen['model'] == 'fake-model' and seen['options']['max_retries'] == 0
    assert seen['options']['timeout'] == agent.REQUEST_TIMEOUT_SECONDS
    assert seen['extra_body'] == {'thinking': {'type': 'disabled'}}     # the override reaches the model call
    assert result.usage.calls == 2 and steps == result.steps
