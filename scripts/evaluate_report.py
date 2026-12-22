"""Evaluate report runs: deterministic checks first, the rubric judge last.

For every run directory given it collects, into runs/<run_id>/evaluation_r2_q2.json
(the name carries the version of the rubric and of the quote rule, so that the
evaluations made under earlier versions, evaluation.json and evaluation_r2.json,
are kept):

1. the checks against the run's own evidence (app/deep/checks.py): figures
   found in the SQL result they cite, quotations verbatim on the cited page;
2. the fixed tables against values recomputed from the database in plain
   Python (app/deep/truth.py), which the agents never see;
3. the facts of the gold question sets (app/deep/facts.py);
4. with --judge, the rubric judge (app/deep/rubric.py, OpenAI, on the ledger);
5. tokens, model calls, time and cost.

It prints one table row per run and, with --table, writes the table to a file.

    python scripts/evaluate_report.py runs/final-v1-a runs/final-v1-b --judge --table eval/deep_agent_runs.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datetime import datetime  # noqa: E402

from app import budget  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.deep import checks as report_checks  # noqa: E402
from app.deep import evidence, facts, rubric, truth  # noqa: E402
from app.deep.quotes import QUOTE_RULE_VERSION, QuoteIndex  # noqa: E402
from app.tools import pdf_tool  # noqa: E402

import ablation_single_loop  # noqa: E402  (the checks of a report without evidence ids)

COLUMNS = ("run", "data", "mode", "tokens", "calls", "minutes", "cost CNY", "figures in cited evidence",
           "quotations verbatim on page", "table cells right (independent)", "gold facts agree", "rubric", "complete")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def evaluate(run_dir: Path, judge: bool, rejudge: bool) -> dict:
    run, usage = load(run_dir / "run.json"), load(run_dir / "usage.json")
    scope, _ = rubric.scope_of_run(run_dir)
    settings = load_settings(run["dataset"])
    report = (run_dir / "report.md").read_text(encoding="utf-8")
    # The checks are run again with today's code, so that all runs are measured alike (checks.json keeps what
    # the checker of the day said; DL-14 changed two rules after the first trial, DL-34 the quote rule).
    records = evidence.load(run_dir / evidence.EVIDENCE_FILE)
    index = QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)
    if run.get("mode") == "old-loop":       # no evidence ids: a figure counts when any tool result of the run holds it
        checks = ablation_single_loop.check(report, records, index, scope)["summary"]
    else:
        checks = report_checks.check_report(report, records, index, settings.db_path, scope)["summary"]
    cells = truth.check_run(run_dir)["summary"]
    gold = facts.check_run(run_dir)["summary"]
    verdict = load(rubric.verdict_file(run_dir))       # the current version of the rubric; earlier verdicts are kept
    if judge and (rejudge or not verdict):
        verdict = rubric.judge_report(report, scope, rubric.openai_create(), request=run.get("request") or "")
        rubric.verdict_file(run_dir).write_text(json.dumps(verdict, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    total = usage.get("total", {})
    source = run.get("continued_from") or {}              # a run that went on from another: the report cost both parts
    peak = run.get("peak_hours_at_start")
    if peak is None and run.get("started_at"):            # runs made before the field existed
        peak = budget.is_peak(datetime.fromisoformat(run["started_at"]).astimezone())
    result = {
        "run_id": run.get("run_id", run_dir.name), "dataset": run.get("dataset"), "companies": run.get("companies"),
        "mode": run.get("mode"), "model": run.get("model"), "prompt_sha256": run.get("prompt_sha256"),
        "git_commit": run.get("git_commit"), "incomplete": bool(run.get("incomplete")),
        "continued_from": source.get("run_id"),
        "tokens": (run.get("total_tokens") or 0) + (source.get("total_tokens") or 0) or None,
        "model_calls": (run.get("model_calls") or total.get("model_calls") or 0) + (source.get("model_calls") or 0) or None,
        "cache_hit_tokens": total.get("cache_hit_tokens"), "cache_miss_tokens": total.get("cache_miss_tokens"),
        "completion_tokens": total.get("completion_tokens"),
        "elapsed_seconds": (run.get("elapsed_seconds") or 0) + (source.get("elapsed_seconds") or 0) or None,
        "cost_cny": None if run.get("cost_cny") is None else run["cost_cny"] + (source.get("cost_cny") or 0),
        "own_part": {key: run.get(key) for key in ("total_tokens", "model_calls", "elapsed_seconds", "cost_cny")} if source else None,
        "peak_hours": peak,
        "by_agent": run.get("by_agent") or {name: {key: counter.get(key) for key in ("model_calls", "total_tokens", "cost_cny")}
                                             for name, counter in (usage.get("by_agent") or {}).items()},
        "checks": {"figures": checks.get("figures"), "figures_supported": (checks.get("figures_direct", 0) or 0)
                   + (checks.get("figures_derived", 0) or 0), "quotations": checks.get("quotes"),
                   "quotations_verbatim_on_page": checks.get("quotes_verbatim_on_page"),
                   "quotations_with_verified_evidence": checks.get("quotes_with_verified_evidence"),
                   "sql_rerun_mismatches": checks.get("sql_rerun_mismatches"),
                   "missing_sections": checks.get("missing_sections"), "advice_phrases": checks.get("advice_phrases"),
                   "layout_problems": checks.get("layout_problems")},
        "truth": cells, "gold_facts": gold,
        "rubric_version": rubric.RUBRIC_VERSION, "quote_rule_version": QUOTE_RULE_VERSION,
        "share_prices": bool(scope.market),
        "rubric": {key: verdict.get(key) for key in ("passed", "of", "failed", "error")} if verdict else None,
    }
    evaluation_file(run_dir).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def evaluation_file(run_dir: Path) -> Path:
    """One file per version of the rubric and of the quote rule: a later version does not overwrite what an earlier one measured."""
    name = "evaluation" if rubric.RUBRIC_VERSION == 1 else f"evaluation_r{rubric.RUBRIC_VERSION}"
    return run_dir / (name + ("" if QUOTE_RULE_VERSION == 1 else f"_q{QUOTE_RULE_VERSION}") + ".json")


def row(result: dict) -> list[str]:
    checks, cells, gold, verdict = result["checks"], result["truth"], result["gold_facts"], result["rubric"]
    ratio = lambda a, b: "n/a" if not b else f"{a}/{b}"                               # noqa: E731
    tokens = f'{result["tokens"]:,}' if result["tokens"] else "n/a"
    minutes = f'{result["elapsed_seconds"] / 60:.1f}' if result["elapsed_seconds"] else "n/a"
    cost = "n/a" if result["cost_cny"] is None else f'{result["cost_cny"]:.2f}' + (" (peak)" if result["peak_hours"] else "")
    missing = f' ({cells["missing"]} missing)' if cells["missing"] else ""
    name = f'`{result["run_id"]}`' + (" †" if result.get("continued_from") else "")
    data = str(result["dataset"]) + (" + prices" if result.get("share_prices") else "")
    return [name, data, str(result["mode"]), tokens, str(result["model_calls"] or "n/a"),
            minutes, cost, ratio(checks["figures_supported"], checks["figures"]),
            ratio(checks["quotations_verbatim_on_page"], checks["quotations"]),
            ratio(cells["correct"], cells["expected"]) + missing,
            ratio(gold["agrees"], gold["applicable"]),
            "not judged" if not verdict else f'{verdict["passed"]}/{verdict["of"]}' + (f' (failed: {", ".join(verdict["failed"])})' if verdict["failed"] else ""),
            "no" if result["incomplete"] else "yes"]


def table(results: list[dict]) -> str:
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    lines += ["| " + " | ".join(row(result)) + " |" for result in results]
    notes = [f'† `{result["run_id"]}` went on from the state in which `{result["continued_from"]}` ended; tokens, calls, '
             f'minutes and cost are the sum of both (its own part: {result["own_part"]["total_tokens"]:,} tokens, '
             f'{result["own_part"]["model_calls"]} calls, CNY {result["own_part"]["cost_cny"]:.2f}).'
             for result in results if result.get("continued_from")]
    if any(result.get("peak_hours") for result in results):
        notes.append("(peak): started in DeepSeek's peak hours, when every token costs twice the normal price.")
    notes.append(f"Rubric version {rubric.RUBRIC_VERSION} for every row (judge `{rubric.JUDGE_MODEL}`), quote rule version "
                 f"{QUOTE_RULE_VERSION}. The deterministic columns are computed again with today's code, so all rows are "
                 "measured alike.")
    return "\n".join(lines + ([""] + notes if notes else [])) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dirs", nargs="+", type=Path)
    parser.add_argument("--judge", action="store_true", help="also run the rubric judge (OpenAI, charged to the ledger)")
    parser.add_argument("--rejudge", action="store_true", help="judge again even if a verdict of this rubric version exists")
    parser.add_argument("--table", type=Path, help="write the table to this file")
    args = parser.parse_args()
    results = [evaluate(run_dir, args.judge, args.rejudge) for run_dir in args.run_dirs]
    text = table(results)
    print(text)
    if args.table:
        args.table.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
