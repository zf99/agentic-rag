"""Ablation (a): the single-loop question-answering agent writes the same report.

The agent of the take-home (app/agent.py) gets the report request as its
question: the same sections and the same fixed tables the Deep Agent is asked
for. Its system prompt, its two tools and its loop are unchanged. Two settings:

- as built: 8 model calls that may use tools, 4,096 output tokens, 120 s;
- raised limits (--max-steps, --max-output-tokens, --time-budget), to see what
  the loop does when the budgets are not what stops it. The output limit is a
  module constant of app/agent.py; this script overrides it for its own
  process and changes no file.

The agent has no evidence ids and no verify_quote, so the checks that need
them are replaced by what can be asked of any report: is each figure found in
some tool result of the run, is each quotation verbatim on the page it cites,
are the fixed tables right (app/deep/truth.py), does it agree with the gold
facts (app/deep/facts.py).

    python scripts/ablation_single_loop.py --run-id abl-v1-oldloop
    python scripts/ablation_single_loop.py --run-id abl-v1-oldloop-raised --max-steps 24 --max-output-tokens 32000 --time-budget 900
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import agent, budget  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.deep import checks, prompts  # noqa: E402
from app.deep.quotes import QuoteIndex  # noqa: E402
from app.llm import ChatLLM  # noqa: E402
from app.tools import pdf_tool  # noqa: E402


def request_text(scope: prompts.Scope) -> str:
    names = ", ".join(scope.company_label(c) for c in scope.companies)
    comparison = "\n\n" + prompts.comparison_table(scope) if scope.multi else ""
    return f"""Write an equity research report on {names} from your two tools only. Today is {scope.as_of}. Give no buy, sell or hold view, no price target and no forecast.

Compute every figure with SQL, rounded in the SQL: {prompts.ROUNDING}. Quote the filings verbatim and cite each quotation as (TICKER FYyyyy 10-K, p. N). The report is your answer: write all of it, with these headings and tables.

{prompts.definitions(scope)}

{prompts.company_tables(scope)}{comparison}

Report format (lines in angle brackets and the instructions under each heading are for you; "the analyst" and "the filing readers" are you; there are no evidence ids, so cite the database table or the filing page instead):

{prompts.report_format(scope)}
"""


def to_records(result: agent.AgentResult) -> list[dict]:
    """The run's tool results in the shape of the Deep Agent's evidence log, numbered in the order kept."""
    records = []
    for entry in result.evidence["sql"]:
        records.append({"tool": "run_sql", "args": {"sql": entry.get("sql")},
                        "result": {k: entry.get(k) for k in ("columns", "rows", "truncated", "error")}})
    for entry in result.evidence["filings"]:
        records.append({"tool": "search_filings", "args": {"query": entry.get("query")},
                        "result": {k: entry.get(k) for k in ("filters", "hits", "error")}})
    for number, record in enumerate(records, 1):
        record.update(id=f"E{number:03d}", agent="single_loop", ok=not record["result"].get("error"))
    return records


def check(report: str, records: list[dict], index: QuoteIndex, scope: prompts.Scope) -> dict:
    """Checks that do not need evidence ids: every figure against all tool results of the run."""
    found = total = 0
    for line in report.splitlines():
        if line.lstrip().startswith(("#", ">", "```")):
            continue
        for figure in checks.figures(line):
            total += 1
            found += bool(checks.supported_by(figure, records))
    quotes = checks.check_quotes(report, index, {})
    structure = checks.check_structure(report, scope)
    return {"summary": {
        "figures": total, "figures_direct": found, "figures_derived": 0, "figures_unsupported": total - found,
        "figures_note": "found in any tool result of the run; this agent cites no evidence ids",
        "quotes": len(quotes), "quotes_verbatim_on_page": sum(q["status"] == "verbatim_on_page" for q in quotes),
        "quotes_other_page": sum(q["status"] == "other_page" for q in quotes),
        "quotes_not_verbatim": sum(q["status"] == "not_verbatim" for q in quotes),
        "quotes_uncited": sum(q["status"] == "uncited" for q in quotes), "quotes_with_verified_evidence": 0,
        "missing_sections": len(structure["missing_sections"]), "advice_phrases": len(structure["advice_phrases"]),
        "evidence_records": len(records)},
        "missing_sections": structure["missing_sections"], "quotes": quotes}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--companies", default="AAPL,MSFT,GOOGL")
    parser.add_argument("--data", default="v1")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--max-steps", type=int, default=agent.MAX_STEPS)
    parser.add_argument("--max-output-tokens", type=int, default=agent.MAX_TOKENS)
    parser.add_argument("--time-budget", type=float, default=agent.TIME_BUDGET_SECONDS)
    args = parser.parse_args()

    settings = load_settings(args.data)
    coverage = agent.coverage_of(settings)
    companies = tuple(c.strip().upper() for c in args.companies.split(",") if c.strip())
    started_at = datetime.now()
    # Without share prices: the request below asks for the tables of the reports this ablation is compared with.
    scope = prompts.read_scope(companies, coverage, args.data, f"{started_at:%Y-%m-%d}", settings.db_path, market=False)
    run_dir = ROOT / "runs" / args.run_id
    if run_dir.exists():
        print(f"{run_dir} exists; choose another --run-id")
        return 2
    balance = budget.require_balance(settings.deepseek_api_key)      # raises when the account cannot pay
    peak = budget.is_peak()
    print(f"run {args.run_id}: single loop, max_steps {args.max_steps}, output limit {args.max_output_tokens}, "
          f"time budget {args.time_budget:.0f} s; {balance.line()}; peak hours now: {peak}")

    agent.MAX_TOKENS = args.max_output_tokens                  # this process only; the adapter reads it per call
    timeout = 300.0 if args.max_output_tokens > 4096 else agent.REQUEST_TIMEOUT_SECONDS    # a long answer takes minutes
    client = ChatLLM(settings).client.with_options(max_retries=0, timeout=timeout)
    chat = agent.openai_compat_chat_fn(client.chat.completions.create, model=settings.chat_model,
                                       reasoning_effort=agent.REASONING_EFFORT,
                                       cost_fn=budget.deepseek_cost_fn(settings.chat_model))
    question = request_text(scope)
    started = time.monotonic()
    result = agent.run_agent(question, chat_fn=chat, executors=agent.default_executors(settings),
                             tools=agent.build_tools(settings.db_path, coverage), max_steps=args.max_steps,
                             time_budget=args.time_budget, system_prompt=agent.build_system_prompt(coverage))
    elapsed = time.monotonic() - started

    run_dir.mkdir(parents=True)
    report = result.answer.strip() + "\n"
    incomplete = result.stop_reason != "answer" or result.truncated or not result.ok
    if incomplete:
        why = "; ".join(filter(None, [f"the loop stopped by {result.stop_reason}" if result.stop_reason != "answer" else "",
                                     "the answer was cut off at the output limit" if result.truncated else "", result.error or ""]))
        report = f"> **INCOMPLETE REPORT.** {why}.\n\n" + report
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    records = to_records(result)
    with (run_dir / "evidence.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    usage = result.usage
    total = {"model_calls": usage.calls, "prompt_tokens": usage.prompt_tokens, "cache_hit_tokens": usage.cached_tokens,
             "cache_miss_tokens": usage.cache_miss_tokens, "completion_tokens": usage.completion_tokens,
             "reasoning_tokens": usage.reasoning_tokens, "total_tokens": usage.prompt_tokens + usage.completion_tokens,
             "cost_cny": round(usage.cost_cny, 6), "tool_calls": len(records)}
    write = lambda name, payload: (run_dir / name).write_text(json.dumps(payload, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")  # noqa: E731
    write("usage.json", {"total": total, "by_agent": {"single_loop": total}})
    write("steps.json", [{k: (v if k != "reasoning" else str(v)[:400]) for k, v in step.items()} for step in result.steps])
    quote_index = QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)
    checked = check(report, records, quote_index, scope)
    write("checks.json", checked)
    budget.log_deepseek_run("report", args.run_id, model=settings.chat_model, usage={
        "calls": usage.calls, "prompt_tokens": usage.prompt_tokens, "cached_tokens": usage.cached_tokens,
        "cache_miss_tokens": usage.cache_miss_tokens, "completion_tokens": usage.completion_tokens,
        "reasoning_tokens": usage.reasoning_tokens, "cost_cny": usage.cost_cny,
    }, extra={"dataset": args.data, "mode": "old-loop", "elapsed_seconds": round(elapsed, 1), "incomplete": incomplete,
              "evidence_records": len(records)})
    write("run.json", {
        "run_id": args.run_id, "started_at": started_at.isoformat(timespec="seconds"), "elapsed_seconds": round(elapsed, 1),
        "dataset": args.data, "companies": companies, "mode": "old-loop", "model": settings.chat_model,
        "limits": {"max_steps": args.max_steps, "max_output_tokens": args.max_output_tokens, "time_budget_seconds": args.time_budget},
        "stop_reason": result.stop_reason, "truncated": result.truncated, "error": result.error,
        "incomplete": incomplete, "model_calls": usage.calls, "peak_hours_at_start": peak,
        "by_agent": {"single_loop": {"model_calls": usage.calls, "total_tokens": total["total_tokens"], "cost_cny": total["cost_cny"]}},
        "cost_cny": total["cost_cny"], "total_tokens": total["total_tokens"], "evidence_records": len(records),
        "checks": {"summary": checked["summary"]}})
    print(json.dumps({"stop_reason": result.stop_reason, "truncated": result.truncated, "model_calls": usage.calls,
                      "tokens": total["total_tokens"], "cost_cny": total["cost_cny"], "seconds": round(elapsed, 1),
                      "report_chars": len(report), "checks": checked["summary"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
