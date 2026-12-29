"""The Deep Agent's wiring, budgets and metering, with a scripted model (offline).

No DeepSeek call is made: `ScriptedChatModel` plays the lead and the three
subagents. The data tools are the real ones on the v1 data; search_filings is
not called (it would embed the query).
"""
import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent import coverage_of
from app.config import load_settings
from app.deep import checks, prompts
from app.deep import evidence as ev
from app.deep.agent import build_agent
from app.deep.limits import LEAD, RunLimits, RunState
from app.deep.quotes import QuoteIndex
from app.deep.usage import RunUsage
from app.tools import pdf_tool
from deep_fakes import ScriptedChatModel, call

QUOTE = "Azure and other cloud services, comprising cloud and AI consumption-based services, GitHub cloud services"
REVENUE_SQL = ("SELECT fiscal_year, ROUND(revenue / 1e9, 1) AS revenue_bn, ROUND(100.0 * (revenue - LAG(revenue) OVER "
               "(ORDER BY fiscal_year)) / LAG(revenue) OVER (ORDER BY fiscal_year), 1) AS growth_pct "
               "FROM income_statements WHERE company_ticker = 'AAPL' ORDER BY fiscal_year")


@pytest.fixture(scope="module")
def settings():
    return load_settings("v1")


@pytest.fixture(scope="module")
def quote_index(settings):
    return QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)


def ai_count(messages) -> int:
    return sum(isinstance(m, AIMessage) for m in messages)


def tool_reply(messages, call_id: str) -> str:
    return next(str(m.content) for m in messages if isinstance(m, ToolMessage) and m.tool_call_id == call_id)


def happy_path(who, messages, tools):
    step = ai_count(messages)
    if who == LEAD:
        if step == 0:
            return AIMessage("", tool_calls=[call("write_todos", {"todos": [
                {"content": "delegate", "status": "in_progress"}, {"content": "write the report", "status": "pending"}]}, "l0")])
        if step == 1:
            return AIMessage("", tool_calls=[
                call("task", {"description": "Company task: AAPL", "subagent_type": "financial_analyst"}, "l1"),
                call("task", {"description": "Read the MSFT FY2025 10-K", "subagent_type": "filing_reader"}, "l2")])
        if step == 2:
            report = ("# Equity research report: Apple (AAPL)\n\n> Prepared from local data. This report gives no rating, "
                      "no price target and no forecast.\n\n## Summary\n- " + tool_reply(messages, "l1") + "\n\n"
                      "## Apple (AAPL)\n### Management on AI and investment\n- " + tool_reply(messages, "l2") + "\n")
            return AIMessage("", tool_calls=[call("write_file", {"file_path": "/report.md", "content": report}, "l3"),
                                             call("write_file", {"file_path": "/evidence.jsonl", "content": "x"}, "l4"),
                                             call("write_file", {"file_path": "/../escape.md", "content": "x"}, "l5")])
        if step == 3:
            return AIMessage("", tool_calls=[call("check_report", {}, "l7"), call("read_file", {"file_path": "/evidence.jsonl"}, "l8")])
        if step == 4:
            return AIMessage("", tool_calls=[call("revise_report", {"edits": [
                {"old": "## Summary", "new": "## Summary\n- Revised once."},
                {"old": "a passage that is not in the draft", "new": "x"},
                {"old": "(AAPL)", "new": "(AAPL)"}]}, "l9")])
        if step == 5:
            return AIMessage("", tool_calls=[call("task", {"description": "Check /report.md", "subagent_type": "fact_checker"}, "l6")])
        return AIMessage("The report is at /report.md.")
    if who == "financial_analyst":
        if step == 0:
            return AIMessage("", tool_calls=[call("run_sql", {"sql": REVENUE_SQL}, "a0")])
        if step == 1:
            return AIMessage("", tool_calls=[call("write_file", {"file_path": "/notes/financials_AAPL.md", "content": "tables"}, "a1"),
                                             call("write_file", {"file_path": "/report.md", "content": "not mine to write"}, "a2")])
        identifier = tool_reply(messages, "a0")[:6]
        return AIMessage(f"Apple's revenue was $416.2 billion {identifier}, up 6.4% {identifier}.")
    if who == "filing_reader":
        if step == 0:
            return AIMessage("", tool_calls=[call("verify_quote", {"company": "MSFT", "fiscal_year": 2025, "page": 7, "quote": QUOTE}, "r0")])
        return AIMessage(f'Azure includes GitHub. "{QUOTE}" (MSFT FY2025 10-K, p. 7) {tool_reply(messages, "r0")[:6]}')
    if who == "fact_checker":
        if step == 0:
            return AIMessage("", tool_calls=[call("check_report", {}, "c0"), call("read_file", {"file_path": "/report.md"}, "c1"),
                                             call("get_evidence", {"ids": ["E001", "[E002]", "E999"]}, "c2"),
                                             call("read_file", {"file_path": "/evidence.jsonl"}, "c3")])
        return AIMessage("RESULT: PASS")
    raise AssertionError(f"unexpected agent {who}")


def run_scripted(settings, quote_index, tmp_path, responder, *, limits=None, mode="isolated", companies=("AAPL",)):
    scope = prompts.read_scope(companies, coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    run = RunState(RunUsage("deepseek-flash"), limits or RunLimits())
    log = ev.EvidenceLog(tmp_path / "evidence.jsonl")
    model = ScriptedChatModel(responder=responder, calls=[])
    agent = build_agent(settings, scope, run, log, quote_index, tmp_path, mode=mode, model=model)
    state = agent.invoke({"messages": [HumanMessage(prompts.task_message(scope))]}, config={"recursion_limit": 200})
    return state, run, model, scope


def test_each_agent_gets_only_its_tools_and_never_a_shell(settings, quote_index, tmp_path):
    _, _, model, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    tools = {entry["who"]: entry["tools"] for entry in model.calls}
    assert sorted(tools[LEAD]) == sorted(["ls", "read_file", "write_file", "task", "write_todos", "check_report",
                                          "revise_report"])
    assert sorted(tools["financial_analyst"]) == sorted(["read_file", "write_file", "run_sql"])
    assert sorted(tools["filing_reader"]) == sorted(["read_file", "write_file", "search_filings", "verify_quote"])
    assert sorted(tools["fact_checker"]) == sorted(["ls", "read_file", "write_file", "check_report", "get_evidence",
                                                    "run_sql", "verify_quote"])
    assert not {"run_sql", "search_filings", "verify_quote", "get_evidence"} & set(tools[LEAD])   # the lead has no data tools
    assert all("revise_report" not in names for who, names in tools.items() if who != LEAD)        # only the lead edits the draft
    assert not any(name in names for names in tools.values() for name in ("execute", "delete", "glob", "grep"))


def test_only_the_three_specialists_can_be_called(settings, quote_index, tmp_path):
    _, _, model, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    offered = model.calls[0]["descriptions"]["task"]
    assert "- general-purpose:" not in offered                   # deepagents adds this subagent unless told not to
    assert offered.count("\n- ") >= 3 and "- financial_analyst:" in offered
    assert all(name in offered for name in ("financial_analyst", "filing_reader", "fact_checker"))


def test_files_stay_inside_the_run_directory_and_protected_files_are_refused(settings, quote_index, tmp_path):
    state, _, _, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    replies = {m.tool_call_id: str(m.content) for m in state["messages"] if isinstance(m, ToolMessage)}
    assert "permission denied" in replies["l4"] and "raversal" in replies["l5"]
    assert not (tmp_path.parent / "escape.md").exists()
    assert (tmp_path / "report.md").read_text().startswith("# Equity research report")       # the lead's, not the analyst's
    assert (tmp_path / "notes" / "financials_AAPL.md").read_text() == "tables"
    assert (tmp_path / "evidence.jsonl").read_text().count("\n") == 2                           # written by the log only


def test_subagent_starts_from_the_task_description_alone(settings, quote_index, tmp_path):
    _, _, model, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    first = next(entry for entry in model.calls if entry["who"] == "filing_reader")
    humans = [m.text for m in first["messages"] if m.type == "human"]
    assert humans == ["Read the MSFT FY2025 10-K"]


def test_lead_sees_only_the_subagents_final_replies(settings, quote_index, tmp_path):
    state, _, _, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    lead_text = " ".join(str(m.content) for m in state["messages"])
    assert "Apple's revenue was $416.2 billion [E002]" in lead_text or "Apple's revenue was $416.2 billion [E001]" in lead_text
    assert "SELECT fiscal_year" not in lead_text and '"rows"' not in lead_text


def test_evidence_records_name_the_agent_and_the_task_call(settings, quote_index, tmp_path):
    run_scripted(settings, quote_index, tmp_path, happy_path)
    records = {r["tool"]: r for r in ev.load(tmp_path / "evidence.jsonl")}
    assert (records["run_sql"]["agent"], records["run_sql"]["task"]) == ("financial_analyst", "l1")
    assert (records["verify_quote"]["agent"], records["verify_quote"]["task"]) == ("filing_reader", "l2")


def test_usage_is_split_by_agent_and_by_task_call(settings, quote_index, tmp_path):
    state, run, _, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    usage = run.usage.to_dict()
    assert {name: counter["model_calls"] for name, counter in usage["by_agent"].items()} == {
        LEAD: 7, "financial_analyst": 3, "filing_reader": 2, "fact_checker": 2}
    assert usage["total"]["model_calls"] == 14 and usage["total"]["prompt_tokens"] == 14_000
    assert usage["total"]["cache_hit_tokens"] == 8_400 and usage["total"]["cache_miss_tokens"] == 5_600
    assert usage["total"]["cost_cny"] > 0
    tasks = {task["task"]: task for task in usage["tasks"]}
    assert tasks["l1"]["agent"] == "financial_analyst" and tasks["l1"]["model_calls"] == 3
    assert tasks["l1"]["tool_calls"] == {"run_sql": 1, "write_file": 2} and tasks["l1"]["status"] == "ok"
    assert tasks["l2"]["description"] == "Read the MSFT FY2025 10-K" and tasks["l6"]["agent"] == "fact_checker"
    assert state["todos"][0]["content"] == "delegate" and run.todo_history == [state["todos"]]
    assert not run.incomplete


def test_report_of_the_scripted_run_passes_the_deterministic_checks(settings, quote_index, tmp_path):
    _, _, _, scope = run_scripted(settings, quote_index, tmp_path, happy_path)
    summary = checks.check_run(tmp_path, settings, scope)["summary"]
    assert summary["figures"] == 2 and summary["figures_direct"] == 2
    assert summary["quotes"] == 1 and summary["quotes_verbatim_on_page"] == 1 and summary["quotes_with_verified_evidence"] == 1
    assert summary["sql_rerun_mismatches"] == 0 and summary["evidence_ids_unknown"] == 0


def test_the_evidence_log_cannot_be_read_and_get_evidence_gives_a_compact_view(settings, quote_index, tmp_path):
    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    assert "permission denied" in tool_reply(state["messages"], "l8")           # the lead
    checker = next(entry for entry in reversed(model.calls) if entry["who"] == "fact_checker")
    replies = {m.tool_call_id: str(m.content) for m in checker["messages"] if isinstance(m, ToolMessage)}
    assert "permission denied" in replies["c3"]                                  # a subagent
    views = json.loads(replies["c2"])
    assert [view["id"] for view in views] == ["E001", "E002", "E999"] and views[2]["error"] == "no such evidence id"
    by_tool = {view["tool"]: view for view in views[:2]}
    assert by_tool["run_sql"]["sql"].startswith("SELECT fiscal_year") and [2025, 416.2, 6.4] in by_tool["run_sql"]["rows"]
    assert by_tool["verify_quote"]["verified"] is True and by_tool["verify_quote"]["page"] == 7


def test_check_report_gives_the_agents_the_deterministic_checks_and_is_recorded(settings, quote_index, tmp_path):
    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    lint = json.loads(tool_reply(state["messages"], "l7"))
    assert lint["checked"] == {"figures": 2, "figures_supported": 2, "quotations": 1, "quotations_verbatim_on_page": 1,
                               "evidence_ids_cited": 2}
    assert lint["result"] == "11 PROBLEMS"                      # the scripted draft has figures and quotations right,
    assert {problem["problem"] for problem in lint["problems"]} == {          # but neither all headings nor the tables
        "required heading is missing", "a table of the fixed layout is missing or has another shape"}
    assert sum(problem["problem"].startswith("a table") for problem in lint["problems"]) == 5
    assert [(entry["agent"], entry["trigger"], entry["problems"]) for entry in run.lint_history] == [
        (LEAD, "write_file", 11), (LEAD, "check_report", 11), (LEAD, "revise_report", 11), ("fact_checker", "check_report", 11)]


def test_the_check_result_comes_back_with_the_write_of_the_draft(settings, quote_index, tmp_path):
    state, _, _, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    written = tool_reply(state["messages"], "l3")
    assert "check_report: {" in written and json.loads(written[written.index("{"):])["result"] == "11 PROBLEMS"
    assert "check_report" not in tool_reply(state["messages"], "l4")          # a refused write is not checked


def test_revise_report_applies_all_corrections_in_one_call_and_reports_the_rest(settings, quote_index, tmp_path):
    state, run, _, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    reply = json.loads(tool_reply(state["messages"], "l9"))
    assert reply["applied"] == 1 and [s["edit"] for s in reply["skipped"]] == [2, 3]
    assert "not in the report" in reply["skipped"][0]["reason"] and "occurs" in reply["skipped"][1]["reason"]
    assert reply["check_report"]["checked"]["figures"] == 2
    assert "## Summary\n- Revised once." in (tmp_path / "report.md").read_text()
    assert run.to_dict()["check_report_calls"] == run.lint_history


# ---- budgets ---------------------------------------------------------------------

def looping_analyst(who, messages, tools):
    """The analyst never stops calling SQL; the lead delegates once and then answers."""
    step = ai_count(messages)
    if who == LEAD:
        if step == 0:
            return AIMessage("", tool_calls=[call("task", {"description": "Company task: AAPL", "subagent_type": "financial_analyst"}, "l1")])
        return AIMessage("Closing note.")
    if any(m.type == "human" and str(m.content).startswith("STOP.") for m in messages):
        return AIMessage("Partial result: one query ran.")
    return AIMessage("", tool_calls=[call("run_sql", {"sql": f"SELECT {step}"}, f"a{step}")])


def test_model_call_cap_forces_a_subagent_to_wrap_up_without_tools(settings, quote_index, tmp_path):
    limits = RunLimits(model_calls={LEAD: 10, "financial_analyst": 4})
    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, looping_analyst, limits=limits)
    analyst_calls = [entry for entry in model.calls if entry["who"] == "financial_analyst"]
    assert len(analyst_calls) == 4
    assert [entry["tool_choice"] for entry in analyst_calls] == [None, None, None, "none"]
    assert str(analyst_calls[-1]["messages"][-1].content).startswith("STOP. The budget for this task is used up")
    assert "Partial result: one query ran." in tool_reply(state["messages"], "l1")
    assert [(f["agent"], f["task"]) for f in run.forced] == [("financial_analyst", "l1")]
    assert not run.incomplete                                   # only the lead being cut short marks the report


def test_token_cap_makes_the_lead_finish_and_marks_the_run_incomplete(settings, quote_index, tmp_path):
    limits = RunLimits(max_tokens=3_000)                         # the scripted model reports 1,100 tokens per call
    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, looping_analyst, limits=limits)
    assert run.incomplete and any(f["agent"] == LEAD and "token limit" in f["reason"] for f in run.forced)
    lead_calls = [entry for entry in model.calls if entry["who"] == LEAD]
    assert lead_calls[-1]["tool_choice"] == "none"
    assert "complete report in Markdown" in str(lead_calls[-1]["messages"][-1].content)
    assert run.usage.total_tokens() < 3_000 + 3 * 1_100          # bounded overshoot: one wrap-up call per agent


def test_task_calls_beyond_the_cap_are_refused(settings, quote_index, tmp_path):
    def many_tasks(who, messages, tools):
        step = ai_count(messages)
        if who == LEAD:
            if step == 0:
                return AIMessage("", tool_calls=[call("task", {"description": f"Company task {i}", "subagent_type": "financial_analyst"}, f"l{i}")
                                                 for i in range(3)])
            return AIMessage("Closing note.")
        return AIMessage("done")
    state, run, _, _ = run_scripted(settings, quote_index, tmp_path, many_tasks, limits=RunLimits(max_task_calls=2))
    replies = [str(m.content) for m in state["messages"] if isinstance(m, ToolMessage)]
    assert sum("was not started" in reply for reply in replies) == 1 and sum(reply == "done" for reply in replies) == 2
    assert len(run.refused_tasks) == 1 and run.incomplete


def test_a_crashing_subagent_becomes_a_message_and_the_run_goes_on(settings, quote_index, tmp_path):
    def crashing(who, messages, tools):
        if who == LEAD:
            if ai_count(messages) == 0:
                return AIMessage("", tool_calls=[call("task", {"description": "Company task: AAPL", "subagent_type": "financial_analyst"}, "l1")])
            return AIMessage("Closing note.")
        raise TimeoutError("the model did not answer")
    state, run, _, _ = run_scripted(settings, quote_index, tmp_path, crashing)
    assert "The subagent call failed (TimeoutError" in tool_reply(state["messages"], "l1")
    assert run.failed_tasks[0]["subagent"] == "financial_analyst" and run.incomplete
    assert state["messages"][-1].content == "Closing note."


def told(messages, words: str) -> bool:
    """True when the request ends with a message from the harness that contains `words`."""
    return isinstance(messages[-1], HumanMessage) and words in str(messages[-1].content)


def cut_off(text: str = "Now I will write the draft.") -> AIMessage:
    return AIMessage(text, response_metadata={"finish_reason": "length"},
                     usage_metadata={"input_tokens": 1000, "output_tokens": 40192, "total_tokens": 41192,
                                     "output_token_details": {"reasoning": 27191}})


def test_a_reply_cut_off_at_the_output_limit_is_asked_for_again_and_not_kept(settings, quote_index, tmp_path):
    def responder(who, messages, tools):                      # the lead's draft call is cut off once
        if who == LEAD and ai_count(messages) == 2 and not told(messages, "cut off by the output limit"):
            return cut_off()
        return happy_path(who, messages, tools)

    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, responder)
    assert (tmp_path / "report.md").exists() and not run.incomplete
    assert [(entry["agent"], entry["why"], entry["completion"], entry["reasoning"]) for entry in run.sent_back] == [
        (LEAD, "cut off at the output limit", 40192, 27191)]
    again = next(entry for entry in model.calls if entry["who"] == LEAD and told(entry["messages"], "cut off"))
    assert "27,191 of them reasoning" in str(again["messages"][-1].content)
    assert not any("Now I will write the draft." in str(m.content) for m in again["messages"])      # the cut reply is dropped
    assert not any("Now I will write the draft." in str(m.content) for m in state["messages"])
    assert run.usage.to_dict()["by_agent"][LEAD]["model_calls"] == 8            # seven turns and the one asked again


def test_the_lead_cannot_stop_before_the_report_file_exists(settings, quote_index, tmp_path):
    def responder(who, messages, tools):                      # says it will write, and stops
        if who == LEAD and ai_count(messages) == 2 and not told(messages, "has not been written"):
            return AIMessage("All results are in. Now I will write the draft to /report.md.")
        return happy_path(who, messages, tools)

    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, responder)
    assert (tmp_path / "report.md").exists()
    assert [(entry["agent"], entry["why"]) for entry in run.sent_back] == [(LEAD, "no report written")]
    again = next(entry for entry in model.calls if entry["who"] == LEAD and told(entry["messages"], "has not been written"))
    assert str(again["messages"][-1].content).startswith("/report.md has not been written")


def test_a_lead_that_never_writes_is_sent_back_twice_and_then_the_run_ends(settings, quote_index, tmp_path):
    def responder(who, messages, tools):
        if who == LEAD and ai_count(messages) == 2:
            return AIMessage("I will write it later.")
        return happy_path(who, messages, tools)

    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, responder)
    assert not (tmp_path / "report.md").exists() and len(run.sent_back) == 2
    assert state["messages"][-1].content == "I will write it later."
    assert sum(entry["who"] == LEAD for entry in model.calls) == 5              # two turns, the third asked three times


def test_a_subagents_cut_off_reply_is_asked_for_again_and_a_finished_one_is_left_alone(settings, quote_index, tmp_path):
    def responder(who, messages, tools):
        if who == "financial_analyst" and ai_count(messages) == 2 and not told(messages, "cut off by the output limit"):
            return cut_off("Apple's revenue was")
        return happy_path(who, messages, tools)

    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, responder)
    assert [(entry["agent"], entry["task"], entry["why"]) for entry in run.sent_back] == [
        ("financial_analyst", "l1", "cut off at the output limit")]
    assert "Apple's revenue was $416.2 billion" in tool_reply(state["messages"], "l1")
    assert not any(entry["who"] in ("filing_reader", "fact_checker") and told(entry["messages"], "cut off")
                   for entry in model.calls)


def test_a_forced_wrap_up_is_never_sent_back(settings, quote_index, tmp_path):
    limits = RunLimits(max_tokens=3_000)
    state, run, model, _ = run_scripted(settings, quote_index, tmp_path, looping_analyst, limits=limits)
    assert run.forced and run.sent_back == []                 # the lead ends without a file, and that is the wrap-up


def test_a_run_can_go_on_from_the_state_in_which_another_run_ended(settings, quote_index, tmp_path):
    import shutil

    from app.deep import report

    def stops_before_writing(who, messages, tools):
        if who == LEAD and ai_count(messages) == 2:
            return AIMessage("I will write it later.")
        return happy_path(who, messages, tools)

    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    state, _, _, scope = run_scripted(settings, quote_index, first, stops_before_writing)
    (first / "transcripts").mkdir()
    report.save_lead_state(first, state)
    messages, todos = report.load_lead_state(first)
    assert len(messages) == len(state["messages"]) - 1 and messages[-1].type == "tool"      # without the reply that ended it
    assert [m.type for m in messages] == [m.type for m in state["messages"][:-1]] and todos == state["todos"]

    shutil.copytree(first / "notes", second / "notes")
    shutil.copy2(first / "evidence.jsonl", second / "evidence.jsonl")
    run, log = RunState(RunUsage("deepseek-flash"), RunLimits()), ev.EvidenceLog(second / "evidence.jsonl")
    model = ScriptedChatModel(responder=happy_path, calls=[])
    agent = build_agent(settings, scope, run, log, quote_index, second, model=model)
    agent.invoke({"messages": messages, "todos": todos}, config={"recursion_limit": 200})
    assert (second / "report.md").exists() and "$416.2 billion [E00" in (second / "report.md").read_text()
    assert {entry["who"] for entry in model.calls} == {LEAD, "fact_checker"}            # nothing is queried or read again
    assert checks.check_report((second / "report.md").read_text(), ev.load(second / "evidence.jsonl"), quote_index,
                               settings.db_path, scope)["summary"]["figures_unsupported"] == 0


def test_a_state_that_ends_in_an_unanswered_tool_call_cannot_be_continued(tmp_path):
    from langchain_core.messages import messages_to_dict

    from app.deep import report

    (tmp_path / "transcripts").mkdir()
    unanswered = [HumanMessage("task"), AIMessage("", tool_calls=[call("task", {"description": "x", "subagent_type": "y"}, "t0")])]
    (tmp_path / "transcripts" / report.STATE_FILE).write_text(json.dumps({"messages": messages_to_dict(unanswered)}))
    with pytest.raises(ValueError, match="did not end in a state to go on from"):
        report.load_lead_state(tmp_path)


def test_single_mode_gives_the_lead_the_data_tools_and_no_task_tool(settings, quote_index, tmp_path):
    def alone(who, messages, tools):
        return AIMessage("Closing note.")
    _, _, model, _ = run_scripted(settings, quote_index, tmp_path, alone, mode="single")
    assert model.calls[0]["who"] == LEAD
    assert "task" not in model.calls[0]["tools"] and "get_evidence" not in model.calls[0]["tools"]
    assert {"run_sql", "search_filings", "verify_quote", "check_report", "write_todos", "write_file"} <= set(model.calls[0]["tools"])


def test_the_command_refuses_a_company_outside_the_data_before_any_model_call(tmp_path, capsys, monkeypatch):
    from app.deep import report

    def no_agent(*args, **kwargs):
        raise AssertionError("an agent was built for a company that is not in the data")
    monkeypatch.setattr(report, "build_agent", no_agent)
    for companies in ("TSLA", "AAPL,TSLA", ""):
        assert report.main(["--companies", companies, "--data", "v1", "--runs-dir", str(tmp_path), "--no-mlflow"]) == 2
        assert "--companies must be among ['AAPL', 'GOOGL', 'MSFT'] for dataset v1" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []                                 # no run directory, so nothing was spent


FORK_MARK = "[The messages above are a prior conversation"
FORK_ROLES = (("You are the financial analyst", "financial_analyst"), ("You read ONE 10-K filing", "filing_reader"),
              ("You are the fact checker", "fact_checker"))


def fork_view(messages):
    """(role, the fork's own messages). A fork runs under the lead's system prompt; its task message says who it is."""
    last_human = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
    text = str(last_human.content) if last_human is not None else ""
    if FORK_MARK not in text:
        return LEAD, list(messages)
    own = messages[max(i for i, m in enumerate(messages) if m is last_human):]
    return next(role for start, role in FORK_ROLES if start in text), own


def test_fork_mode_hands_a_subagent_the_leads_conversation_and_puts_its_own_instructions_in_the_task(settings, quote_index, tmp_path):
    def forked(who, messages, tools):
        role, own = fork_view(messages)
        return happy_path(role, own, tools)
    _, run, model, _ = run_scripted(settings, quote_index, tmp_path, forked, mode="fork")
    assert (tmp_path / "report.md").exists() and not run.forced and not run.failed_tasks

    lead_prompt = model.calls[0]["messages"][0].text
    assert {c["who"] for c in model.calls} == {LEAD}                      # every request carries the lead's system prompt
    assert all(c["messages"][0].text == lead_prompt for c in model.calls)

    forks = [(fork_view(c["messages"]), c) for c in model.calls if fork_view(c["messages"])[0] != LEAD]
    (role, own), first = next(item for item in forks if item[0][0] == "filing_reader")
    task = str(own[0].content)
    assert task.startswith(FORK_MARK) and "You read ONE 10-K filing" in task and task.endswith("Read the MSFT FY2025 10-K")
    inherited = first["messages"][:len(first["messages"]) - len(own)]
    assert str(inherited[1].content) == str(model.calls[0]["messages"][1].content)      # the request the lead was given
    assert not any(isinstance(m, AIMessage) and any(t["name"] == "task" for t in m.tool_calls) for m in inherited)

    (_, checker_own), checker = next(item for item in forks if item[0][0] == "fact_checker")
    seen_by_checker = checker["messages"][:len(checker["messages"]) - len(checker_own)]
    assert len(seen_by_checker) > len(inherited)                           # the later fork inherits more of the lead's history
    assert any(isinstance(m, ToolMessage) and "Apple's revenue was $416.2 billion" in str(m.content) for m in seen_by_checker)

    assert {"search_filings", "verify_quote"} <= set(first["tools"]) and "run_sql" not in first["tools"]   # its own data tools
    by_agent = run.usage.to_dict()["by_agent"]
    assert set(by_agent) == {LEAD, "financial_analyst", "filing_reader", "fact_checker"}                  # metered by agent
    records = ev.load(tmp_path / "evidence.jsonl")
    assert {(r["agent"], r["tool"]) for r in records} == {("filing_reader", "verify_quote"), ("financial_analyst", "run_sql")}


# ---- prompts for the extended data (v2) --------------------------------------------

V2_DB = Path(__file__).resolve().parents[1] / "data" / "v2" / "financials.db"
needs_v2 = pytest.mark.skipif(not V2_DB.exists(), reason="the v2 database has not been built")


def v2_scope(companies=("AAPL", "MSFT", "GOOGL"), market=True):
    from app.config import load_settings
    from app.coverage import read_coverage

    v2 = load_settings("v2")
    return prompts.read_scope(companies, read_coverage(v2.db_path, v2.pdf_dir), "v2", "2026-12-22", v2.db_path, market=market)


@needs_v2
def test_v2_scope_knows_the_longer_history_the_segment_change_and_the_company_that_is_behind():
    scope = v2_scope()
    assert scope.has_cash_flows and scope.history and scope.long_run and scope.first_year == 2019
    assert scope.behind == [("GOOGL", 2025)] and scope.prior_basis("MSFT") == (2021, 2024) and not scope.prior_basis("AAPL")
    lines = scope.data_lines()
    assert "Alphabet (GOOGL) is one fiscal year behind" in lines and "FY2026 annual report is not in the data" in lines
    assert "on the composition before August 2024 (a separate table, not comparable)" in lines
    assert "not printed in any filing of the corpus" in lines and "balance sheets FY2019 to FY2021" in lines
    assert len(scope.filings) == 11


@needs_v2
def test_v2_prompts_ask_for_cash_flow_history_and_keep_the_two_segment_compositions_apart():
    scope = v2_scope()
    analyst, lead, checker = prompts.analyst_prompt(scope), prompts.lead_prompt(scope), prompts.checker_prompt(scope)
    for table in ("Cash flow and capital expenditure", "Segment revenue history", "Regional revenue history",
                  "Segment revenue before the August 2024 change", "Change since FY2019"):
        assert f'"{table}"' in analyst and f'"{table}"' in lead
    assert "never put figures of the two tables into one row, one trend or one growth rate" in analyst
    assert "into one trend or one growth rate" in checker
    assert "### Cash flow and capital expenditure" in lead and "Six to eight bullets" in lead
    assert "CapEx as % of revenue" in prompts.comparison_table(scope)


def test_v1_prompts_have_none_of_the_v2_tables(settings):
    scope = prompts.read_scope(("AAPL", "MSFT", "GOOGL"), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    text = prompts.lead_prompt(scope) + prompts.analyst_prompt(scope) + prompts.checker_prompt(scope)
    for phrase in ("Cash flow and capital expenditure", "Segment revenue history", "Change since", "August 2024",
                   "fiscal year behind", "XBRL"):
        assert phrase not in text
    assert not scope.history and not scope.long_run and scope.behind == []


def prompt_hash(scope, mode="isolated"):
    from app.deep import report
    return report.code_version(scope, mode)["prompt_sha256"]


def test_the_prompts_of_the_configurations_already_measured_have_not_changed(settings):
    """The runs in eval/ are repetitions of these prompts: a change here would make new runs another configuration."""
    v1 = prompts.read_scope(("AAPL", "MSFT", "GOOGL"), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    assert v1.market is None
    assert (prompt_hash(v1), prompt_hash(v1, "fork"), prompt_hash(v1, "single")) == (
        "01c82f268a0a2e73", "01c82f268a0a2e73", "839ac50fe0d103f6")
    if V2_DB.exists():
        earlier = v2_scope(market=False)                    # v2 as it was before the share prices were added
        assert (prompt_hash(earlier), prompt_hash(earlier, "single")) == ("6745ef67376928dc", "c609a96f9dc3469c")
        assert prompt_hash(v2_scope()) != prompt_hash(earlier)


@needs_v2
def test_v2_prompts_ask_for_the_share_price_tables_as_description_only():
    scope = v2_scope()
    assert scope.market.cutoff == "2026-12-21" and scope.market.partial_year == 2026
    lead, analyst, checker = prompts.lead_prompt(scope), prompts.analyst_prompt(scope), prompts.checker_prompt(scope)
    lines = scope.data_lines()
    assert "from 2018-12-31 to 2026-12-21, the price cutoff" in lines and "not checked against a second" in lines
    assert "cannot explain or predict anything" in lines
    assert f'"{prompts.MARKET_TASK}" once' in lead and "one financial_analyst call for the market task" in lead
    assert "no share price after 2026-12-21 and no valuation measure" in lead and "no share prices." not in lead
    section = lead[lead.index("## Share prices and earnings releases"):lead.index("## Risks and limitations")]
    assert "give no reason for a move, tie no move to a result a company reported, and state no expectation" in section
    assert lead.index("## Cross-company comparison") < lead.index("## Share prices and earnings releases")
    assert "Give the price cutoff (2026-12-21)" in lead
    for text in (analyst, prompts.single_prompt(scope)):
        assert "| Ticker | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to 2026-12-21 | Evidence |" in text
        assert "| Ticker | Releases | Days up | Days down | Mean absolute move (%) | Largest rise (%) | Largest fall (%) | " \
               "Mean absolute move on all trading days (%) | Evidence |" in text
        assert "in this order: AAPL, MSFT, GOOGL, SPY, QQQ" in text and "is_regular_release = 1" in text
    assert "give no reason for a move" in analyst and "/notes/market.md" in analyst
    assert "the section on share prices only describes" in checker
    assert "share-price tables (market task)" in prompts.subagent_descriptions(scope)["financial_analyst"]

    one = v2_scope(("MSFT",))                                # one company: its row and the two index funds
    assert "in this order: MSFT, SPY, QQQ" in prompts.analyst_prompt(one) and "Cross-company comparison" not in prompts.lead_prompt(one)


@needs_v2
def test_without_prices_the_v2_prompts_say_nothing_about_them(settings):
    earlier = v2_scope(market=False)
    v1 = prompts.read_scope(("AAPL", "MSFT", "GOOGL"), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    for scope in (earlier, v1):
        text = (prompts.lead_prompt(scope) + prompts.analyst_prompt(scope) + prompts.checker_prompt(scope)
                + prompts.single_prompt(scope))
        for phrase in ("Market task", "Annual total return", "earnings releases", "price cutoff", "SPY"):
            assert phrase not in text, phrase
        assert "no share prices" in prompts.lead_prompt(scope)
        assert prompts.subagent_descriptions(scope) == prompts.SUBAGENT_DESCRIPTIONS


@needs_v2
def test_a_one_company_v2_report_has_no_comparison_and_no_other_company():
    scope = v2_scope(("MSFT",))
    lead = prompts.lead_prompt(scope)
    assert "Cross-company comparison" not in lead and "Alphabet" not in lead and "Apple" not in lead
    assert scope.behind == [] and "Segment revenue before the August 2024 change" in lead
