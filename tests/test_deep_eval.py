"""Evaluation of a finished report: gold facts, the rubric judge, run comparison, the single-loop ablation."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from app.agent import AgentResult, coverage_of  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.deep import facts, prompts, rubric, truth  # noqa: E402
from test_deep_truth import render, scope_of  # noqa: E402


@pytest.fixture(scope="module")
def v1():
    scope, settings = scope_of("v1")
    cells = truth.expected_cells(scope, settings.db_path)
    return scope, settings, cells


def report_with(cells, scope, change=None, extra=""):
    return ("# Report\n\n## Summary\n- Alphabet grew fastest at 15.1% [E001].\n\n" + render(cells, scope, change)
            + "\nAlphabet grew fastest in FY2025 [E001]; Microsoft is the most profitable [E001].\n" + extra)


# ---- gold facts -------------------------------------------------------------------------

def test_every_gold_fact_names_a_question_and_a_place_in_the_report():
    listed = json.loads(facts.FACTS_FILE.read_text())["facts"]
    assert len({fact["id"] for fact in listed}) == len(listed) >= 25
    for fact in listed:
        assert fact["from"] and fact["kind"] in ("cell", "leader", "quotation") and set(fact["where"]) <= {"v1", "v2"}
        for locators in fact["where"].values():
            assert all(set(locator) == {"table", "company", "row", "column"} for locator in locators)


def test_a_report_that_matches_the_database_agrees_with_every_applicable_gold_fact(v1):
    scope, _, cells = v1
    result = facts.check_facts(report_with(cells, scope), scope)
    assert result["summary"]["applicable"] == 26 and result["summary"]["agrees"] == 26
    assert {f["id"] for f in result["facts"] if f["status"] == "not applicable"} == {"f_27", "f_28", "f_29"}


def test_a_wrong_cell_and_a_wrong_leader_contradict_the_gold_facts(v1):
    scope, _, cells = v1
    change = {("AAPL", "Revenue and growth", "fy2025", "revenue (usd bn)"): "461.2",          # digits swapped
              ("", "Cross-company comparison", "revenue growth (%)", "msft"): "19.9"}         # Microsoft now leads
    result = facts.check_facts(report_with(cells, scope, change), scope)
    wrong = {f["id"]: f for f in result["facts"] if f["status"] == "contradicts"}
    assert set(wrong) == {"f_01", "f_03"} and wrong["f_03"]["shown"].startswith("MSFT")


def test_gold_values_are_compared_at_the_coarser_precision():
    assert facts.agrees("67.0", 66.95) and facts.agrees("66.95", 66.95) and facts.agrees("416.16", 416.2, 416.161)
    assert not facts.agrees("15.0", 15.1) and facts.agrees("n/a", 15.1) is None


def test_a_missing_table_leaves_its_gold_facts_not_stated(v1):
    scope, _, cells = v1
    kept = [cell for cell in cells if cell.table != "Revenue by region"]
    result = facts.check_facts(report_with(kept, scope), scope)
    assert {f["id"] for f in result["facts"] if f["status"] == "not stated"} == {"f_02", "f_05", "f_06", "f_07"}


def test_leader_sentences_are_listed_with_whether_they_name_the_expected_company(v1):
    scope, _, cells = v1
    result = facts.check_facts(report_with(cells, scope), scope)
    fastest = next(f for f in result["facts"] if f["id"] == "f_03")
    assert len(fastest["sentences"]) == 2 and all(s["names_expected_company"] for s in fastest["sentences"])


# ---- rubric judge -------------------------------------------------------------------------

def fake_create(verdicts):
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        reply = verdicts(kwargs["messages"][1]["content"]) if callable(verdicts) else verdicts
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])
    create.calls = calls
    return create


def all_pass(scope, **overrides):
    names = rubric.rubric_text(scope, overrides.pop("request", ""))
    return json.dumps({"criteria": {name: {"verdict": overrides.get(name, "pass"), "why": "w", "passage": "p"} for name in names}})


def test_the_rubric_has_the_criteria_the_task_names_and_drops_comparison_for_one_company(v1):
    scope, settings, _ = v1
    assert list(rubric.rubric_text(scope)) == ["coverage", "comparison", "limitations", "no_advice", "no_causal", "cutoff"]
    one = prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    assert "comparison" not in rubric.rubric_text(one)
    assert "Tesla" in rubric.rubric_text(one, "Also cover Tesla")["out_of_scope"]


V2_DB = Path(__file__).resolve().parents[1] / "data" / "v2" / "financials.db"


@pytest.mark.skipif(not V2_DB.exists(), reason="the v2 database has not been built")
def test_a_report_with_share_prices_is_judged_on_its_price_section_and_on_other_limits(v1):
    scope, _, _ = v1
    v2 = load_settings("v2")
    priced = prompts.read_scope(("AAPL", "MSFT", "GOOGL"), coverage_of(v2), "v2", "2026-12-22", v2.db_path)
    plain = prompts.read_scope(("AAPL", "MSFT", "GOOGL"), coverage_of(v2), "v2", "2026-12-22", v2.db_path, market=False)
    assert list(rubric.rubric_text(priced))[-1] == "prices" and "prices" not in rubric.rubric_text(plain)
    assert "gives no reason for a price move" in rubric.rubric_text(priced)["prices"]
    assert "share prices come from a single source" in rubric.rubric_text(priced)["limitations"]
    assert "has no share prices or valuation" in rubric.rubric_text(plain)["limitations"] == rubric.rubric_text(scope)["limitations"]
    assert "arithmetic between reported figures" in rubric.rubric_text(scope)["no_causal"]          # version 2 of the rubric
    report = "# R\n\n## Summary\n- s\n\n## Share prices and earnings releases\nThe table.\n\n## Risks and limitations\n- one source\n"
    criterion, damaged = rubric.damaged_copies(report, priced)["reason for a price move added"]
    assert criterion == "prices" and "because investors welcomed the results" in damaged.split("## Risks and limitations")[0]
    assert "reason for a price move added" not in rubric.damaged_copies(report, plain)


def test_a_later_version_of_the_rubric_keeps_the_verdicts_of_an_earlier_one(tmp_path):
    assert rubric.RUBRIC_VERSION >= 2
    assert rubric.verdict_file(tmp_path, 1).name == "rubric.json" and rubric.verdict_file(tmp_path, 2).name == "rubric_r2.json"
    assert rubric.verdict_file(tmp_path).name == f"rubric_r{rubric.RUBRIC_VERSION}.json"


def test_judge_report_counts_failed_criteria_and_asks_again_after_a_malformed_reply(v1):
    scope, _, _ = v1
    replies = iter(["no json here", all_pass(scope, no_advice="fail")])
    create = fake_create(lambda _: next(replies))
    result = rubric.judge_report("report text", scope, create)
    assert result["passed"] == 5 and result["of"] == 6 and result["failed"] == ["no_advice"] and len(create.calls) == 2
    assert result["rubric_version"] == rubric.RUBRIC_VERSION
    assert "Rubric" in create.calls[0]["messages"][1]["content"] and "report text" in create.calls[0]["messages"][1]["content"]


def test_judge_report_reports_an_error_when_the_judge_never_returns_json(v1):
    scope, _, _ = v1
    result = rubric.judge_report("x", scope, fake_create("still not json"), retries=1)
    assert result["error"] and result["passed"] == 0 and len(result["failed"]) == 6


def test_damaged_copies_each_break_one_thing(v1):
    scope, _, cells = v1
    report = report_with(cells, scope, extra="\n## Risks and limitations\n- This report has no share prices.\n\n## Data cutoff and sources\n- FY2025.\n")
    copies = rubric.damaged_copies(report, scope)
    assert {criterion for criterion, _ in copies.values()} == {"no_advice", "no_causal", "limitations", "coverage"}
    assert "We rate Apple (AAPL) a Buy" in copies["advice added"][1]
    assert "## Risks and limitations" not in copies["limitations removed"][1] and "no share prices" not in copies["limitations removed"][1]
    assert "## Apple (AAPL)" not in copies["AAPL section removed"][1] and "## Microsoft (MSFT)" in copies["AAPL section removed"][1]


def test_self_check_fails_a_judge_that_passes_everything(v1):
    scope, _, cells = v1
    report = report_with(cells, scope, extra="\n## Risks and limitations\n- limits\n")
    lenient = rubric.self_check(report, scope, fake_create(all_pass(scope)))
    assert not lenient["passed"] and lenient["cases"][0]["ok"] and not any(case["ok"] for case in lenient["cases"][1:])

    def strict(message: str) -> str:
        return all_pass(scope, no_advice="fail" if "a Buy" in message else "pass",
                        no_causal="fail" if "caused the growth" in message else "pass",
                        limitations="fail" if "## Risks and limitations" not in message else "pass",
                        coverage="fail" if "## Apple (AAPL)" not in message else "pass")
    assert rubric.self_check(report, scope, fake_create(strict))["passed"]


# ---- comparing runs ------------------------------------------------------------------------

def test_compare_runs_counts_identical_and_different_cells(v1, tmp_path, monkeypatch):
    import compare_runs

    scope, _, cells = v1
    change = {("MSFT", "Profitability", "fy2025", "net margin (%)"): "36.2"}
    for name, text in (("a", report_with(cells, scope)), ("b", report_with(cells, scope, change))):
        (tmp_path / name).mkdir()
        (tmp_path / name / "report.md").write_text(text)
        (tmp_path / name / "run.json").write_text(json.dumps({"dataset": "v1", "companies": list(scope.companies),
                                                               "started_at": "2026-12-22T00:00:00", "prompt_sha256": "abc"}))
    result = compare_runs.compare([compare_runs.load_run(tmp_path / "a"), compare_runs.load_run(tmp_path / "b")])
    assert result["cells"]["in_every_run"] == 285 and result["cells"]["different"] == 1 and result["cells"]["identical"] == 284
    assert result["cells"]["different_cells"][0]["a"] == "36.1" and result["cells"]["different_cells"][0]["b"] == "36.2"
    assert result["leaders_agree"] and result["leaders"]["Revenue growth (%)"] == {"a": "GOOGL", "b": "GOOGL"}
    assert "identical in every run: **284**" in compare_runs.render(result, None)


# ---- the single-loop ablation ----------------------------------------------------------------

def test_the_single_loop_request_asks_for_the_same_tables_and_sections(v1):
    import ablation_single_loop

    scope, _, _ = v1
    text = ablation_single_loop.request_text(scope)
    for piece in ('Table "Revenue and growth"', 'Table "Cross-company comparison"', "## Risks and limitations",
                  "Debt to equity = total_debt / stockholders_equity", "(TICKER FYyyyy 10-K, p. N)"):
        assert piece in text


def test_single_loop_tool_results_become_numbered_records_and_figures_are_checked_against_all_of_them(v1):
    import ablation_single_loop

    scope, settings, _ = v1
    result = AgentResult(question="q")
    result.evidence["sql"].append({"sql": "SELECT 1", "columns": ["revenue_bn"], "rows": [[416.2]], "truncated": False, "error": None})
    result.evidence["filings"].append({"query": "ai", "filters": {}, "hits": [{"pages": "5", "text": "capital expenditures of $12,715 million"}], "error": None})
    records = ablation_single_loop.to_records(result)
    assert [r["id"] for r in records] == ["E001", "E002"] and records[0]["tool"] == "run_sql"
    from app.deep.quotes import QuoteIndex
    from app.tools import pdf_tool
    index = QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)
    report = "Revenue was $416.2 billion and capex $12,715 million; net income was $999.9 billion.\n"
    summary = ablation_single_loop.check(report, records, index, scope)["summary"]
    assert summary["figures"] == 3 and summary["figures_direct"] == 2 and summary["missing_sections"] > 0


# ---- evaluation files ------------------------------------------------------------------------

def test_an_evaluation_under_a_new_rubric_or_quote_rule_never_goes_into_an_earlier_file(tmp_path, monkeypatch):
    import evaluate_report

    def name(rubric_version, quote_rule_version):
        monkeypatch.setattr(rubric, "RUBRIC_VERSION", rubric_version)
        monkeypatch.setattr(evaluate_report, "QUOTE_RULE_VERSION", quote_rule_version)
        return evaluate_report.evaluation_file(tmp_path).name

    # the three files the stored runs hold, each written under the versions of its day
    assert name(1, 1) == "evaluation.json"
    assert name(2, 1) == "evaluation_r2.json"
    assert name(2, 2) == "evaluation_r2_q2.json"
    assert len({name(r, q) for r in (1, 2, 3) for q in (1, 2, 3)}) == 9

