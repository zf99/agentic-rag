"""The Deep Agent's wiring, budgets and metering, with a scripted model (offline).

No DeepSeek call is made: `ScriptedChatModel` plays the lead and the three
subagents. The data tools are the real ones on the v1 data; search_filings is
not called (it would embed the query).
"""
import json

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
    assert lint["result"] == "6 PROBLEMS"                       # the scripted draft has figures and quotations right,
    assert {problem["problem"] for problem in lint["problems"]} == {"required heading is missing"}   # but not all headings
    assert [(entry["agent"], entry["trigger"], entry["problems"]) for entry in run.lint_history] == [
        (LEAD, "write_file", 6), (LEAD, "check_report", 6), (LEAD, "revise_report", 6), ("fact_checker", "check_report", 6)]


def test_the_check_result_comes_back_with_the_write_of_the_draft(settings, quote_index, tmp_path):
    state, _, _, _ = run_scripted(settings, quote_index, tmp_path, happy_path)
    written = tool_reply(state["messages"], "l3")
    assert "check_report: {" in written and json.loads(written[written.index("{"):])["result"] == "6 PROBLEMS"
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


def test_single_mode_gives_the_lead_the_data_tools_and_no_task_tool(settings, quote_index, tmp_path):
    def alone(who, messages, tools):
        return AIMessage("Closing note.")
    _, _, model, _ = run_scripted(settings, quote_index, tmp_path, alone, mode="single")
    assert model.calls[0]["who"] == LEAD
    assert "task" not in model.calls[0]["tools"] and "get_evidence" not in model.calls[0]["tools"]
    assert {"run_sql", "search_filings", "verify_quote", "check_report", "write_todos", "write_file"} <= set(model.calls[0]["tools"])
