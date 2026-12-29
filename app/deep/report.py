"""Write an equity research report with the Deep Agent.

Usage, from the project root:
    python -m app.deep.report --companies AAPL,MSFT,GOOGL --data v1
    python -m app.deep.report --data v2 --mode fork          # ablation: forked subagents
    python -m app.deep.report --data v1 --mode single        # ablation: no subagents

Everything a run produces is in runs/<run_id>/:
    report.md        the report (marked INCOMPLETE at the top when a budget ran out)
    evidence.jsonl   every SQL query, filing search and quotation check, numbered E001...
    notes/           the subagents' working notes
    todos.json       the lead's todo list, final and every earlier version
    usage.json       tokens, time and cost per agent and per subagent call
    transcripts/     the lead's and each subagent call's conversation, compact
    checks.json      deterministic checks of the report (app/deep/checks.py)
    run.json         configuration, limits, balance before and after, how to open the trace

Tracing goes to a local MLflow store (mlflow.db in the project root), never to
LangSmith. Open it with:  mlflow ui --backend-store-uri sqlite:///mlflow.db

The run stops cleanly when DeepSeek reports an insufficient balance, and it
finishes with what it has when the token or time budget is used up.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")     # the run makes no calls except DeepSeek and OpenAI
os.environ.setdefault("DO_NOT_TRACK", "true")

from langchain_core.messages import HumanMessage, messages_from_dict, messages_to_dict  # noqa: E402

from app import budget  # noqa: E402
from app.agent import coverage_of  # noqa: E402
from app.config import DATASETS, PROJECT_ROOT, load_settings  # noqa: E402
from app.deep import prompts  # noqa: E402
from app.deep.agent import MODES, build_agent  # noqa: E402
from app.deep.evidence import EVIDENCE_FILE, EvidenceLog  # noqa: E402
from app.deep.limits import LEAD, RunLimits, RunState, compact_message  # noqa: E402
from app.deep.quotes import QuoteIndex  # noqa: E402
from app.deep.usage import RunUsage  # noqa: E402
from app.tools import pdf_tool  # noqa: E402

log = logging.getLogger("app.deep.report")
RUNS_DIR = PROJECT_ROOT / "runs"
MLFLOW_DB = PROJECT_ROOT / "mlflow.db"
EXPERIMENT = "deep_agent_reports"
INCOMPLETE_BANNER = "> **INCOMPLETE REPORT.** {reason} What follows was written from the evidence gathered up to that point.\n\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--companies", default="AAPL,MSFT,GOOGL", help="comma-separated tickers")
    parser.add_argument("--data", choices=sorted(DATASETS), default="v1")
    parser.add_argument("--mode", choices=MODES, default="isolated",
                        help="isolated: subagents with their own context (default); fork: subagents inherit the "
                             "lead's conversation; single: no subagents")
    parser.add_argument("--reasoning-effort", default="high", choices=("none", "low", "high", "max"))
    parser.add_argument("--run-id", help="directory name under runs/ (default: timestamp, dataset and mode)")
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    parser.add_argument("--max-tokens", type=int, default=RunLimits().max_tokens)
    parser.add_argument("--max-minutes", type=float, default=RunLimits().max_seconds / 60)
    parser.add_argument("--max-task-calls", type=int, default=RunLimits().max_task_calls)
    parser.add_argument("--request", default="", help="an additional request, passed to the lead with the task")
    parser.add_argument("--continue-from", type=Path, metavar="RUN_DIR",
                        help="start the lead from the state in which another run of the same scope ended: its "
                             "subagents' replies, notes and evidence log are reused and only what was left to do "
                             "is paid for. For a run that stopped before its report was written.")
    parser.add_argument("--no-prices", action="store_true",
                        help="leave share prices and earnings-release days out of the report even when the dataset "
                             "has them (the configuration of the v2 reports written before the prices were added)")
    parser.add_argument("--no-mlflow", action="store_true", help="do not trace this run")
    parser.add_argument("--no-checks", action="store_true", help="skip the deterministic report checks")
    return parser.parse_args(argv)


def start_mlflow(run_id: str):
    """Local tracing: a SQLite store in the project root and LangChain autologging."""
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{MLFLOW_DB}")
    mlflow.set_experiment(EXPERIMENT)
    mlflow.langchain.autolog()
    return mlflow, mlflow.start_run(run_name=run_id)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


STATE_FILE = "lead_state.json"


def save_lead_state(run_dir: Path, result: dict[str, Any], source: str = "the final state of the run") -> None:
    """The lead's conversation in full, so that another run can go on from it (--continue-from)."""
    messages = result.get("messages") or []
    if messages:
        write_json(run_dir / "transcripts" / STATE_FILE, {
            "source": source, "todos": result.get("todos") or [], "messages": messages_to_dict(messages)})


def load_lead_state(source: Path) -> tuple[list[Any], list[dict[str, Any]]]:
    """(messages, todos) to go on from: the conversation of `source` without the reply that ended it."""
    state = json.loads((source / "transcripts" / STATE_FILE).read_text(encoding="utf-8"))
    messages = messages_from_dict(state["messages"])
    while messages and messages[-1].type == "ai" and not messages[-1].tool_calls:
        messages.pop()
    if not messages or messages[-1].type == "ai":
        raise ValueError(f"{source} did not end in a state to go on from (a tool call without its result)")
    return messages, state.get("todos") or []


def source_run(source: Path, args: argparse.Namespace) -> dict[str, Any]:
    """run.json of the run to continue; the new run takes its scope, so the two cannot differ."""
    described = json.loads((source / "run.json").read_text(encoding="utf-8"))
    args.companies, args.data, args.mode = ",".join(described["companies"]), described["dataset"], described["mode"]
    args.request = described.get("request") or ""
    args.no_prices = not described.get("share_prices")
    return described


def finalise_report(run_dir: Path, run: RunState, final_text: str, failure: str | None) -> tuple[Path, str | None]:
    """Make sure report.md exists and is marked when the run was cut short. Returns (path, reason or None)."""
    report = run_dir / "report.md"
    reasons = [f["reason"] for f in run.forced if f["agent"] == LEAD]
    reasons += [f"{len(run.refused_tasks)} subagent call(s) were refused: {run.refused_tasks[0]['reason']}"] if run.refused_tasks else []
    reasons += [f"{len(run.failed_tasks)} subagent call(s) failed"] if run.failed_tasks else []
    if failure:
        reasons.append(failure)
    if not report.exists():
        body = final_text.strip() or "No report text was produced."
        report.write_text(body + "\n", encoding="utf-8")
        reasons.append("The run ended before the report file was written; this is the lead's last reply")
    if not reasons:
        return report, None
    reason = "; ".join(dict.fromkeys(reasons)) + "."
    text = report.read_text(encoding="utf-8")
    if not text.startswith("> **INCOMPLETE REPORT.**"):
        report.write_text(INCOMPLETE_BANNER.format(reason=reason) + text, encoding="utf-8")
    return report, reason


def code_version(scope: prompts.Scope, mode: str) -> dict[str, Any]:
    """What produced a run: the commit, whether the tree had changes, and a hash of the prompts for this scope.

    Runs with the same prompt hash, model and mode are repetitions of one configuration.
    The caller takes it when the run starts: modules are imported then, and a file edited while the run is
    in flight is not what produced it."""
    def git(*command: str) -> str:
        try:
            return subprocess.run(["git", *command], cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    texts = ([prompts.single_prompt(scope)] if mode == "single" else
             [prompts.lead_prompt(scope), prompts.analyst_prompt(scope), prompts.reader_prompt(scope),
              prompts.checker_prompt(scope)])
    return {"git_commit": git("rev-parse", "--short", "HEAD") or None,
            "git_dirty_app": bool(git("status", "--porcelain", "--", "app")),
            "prompt_sha256": hashlib.sha256("\n\n".join(texts).encode("utf-8")).hexdigest()[:16]}


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    continued = source_run(args.continue_from, args) if args.continue_from else None
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    settings = load_settings(args.data)
    coverage = coverage_of(settings)
    companies = tuple(c.strip().upper() for c in args.companies.split(",") if c.strip())
    known = {ticker for ticker, _, _ in coverage.sql_years}
    if not companies or any(c not in known for c in companies):
        print(f"--companies must be among {sorted(known)} for dataset {args.data}; got {args.companies!r}")
        return 2
    if pdf_tool.load_index(settings.index_dir, settings.pdf_dir, model_name=settings.embedding_model) is None:
        print("The filings index is missing or does not match the PDFs and the embedding model. Build it once with: "
              + pdf_tool.build_command(settings.pdf_dir, settings.index_dir))
        return 2

    started_at = datetime.now()
    run_id = args.run_id or f"{started_at:%Y%m%d-%H%M%S}-{args.data}-{args.mode}"
    run_dir = Path(args.runs_dir) / run_id
    if run_dir.exists():
        print(f"{run_dir} exists; choose another --run-id")
        return 2
    start: dict[str, Any] | None = None
    if continued:
        try:
            messages, todos = load_lead_state(args.continue_from)
        except (OSError, ValueError, KeyError) as exc:
            print(f"cannot continue from {args.continue_from}: {exc}")
            return 2
        start = {"messages": messages, "todos": todos}
        run_dir.mkdir(parents=True)
        shutil.copytree(args.continue_from / "notes", run_dir / "notes")
        shutil.copy2(args.continue_from / EVIDENCE_FILE, run_dir / EVIDENCE_FILE)     # ids go on from the last one
    (run_dir / "notes").mkdir(parents=True, exist_ok=True)

    try:
        balance_before = budget.require_balance(settings.deepseek_api_key)
    except budget.InsufficientBalance as exc:
        print(f"STOPPED before the run: {exc}")
        return 3
    peak_at_start = budget.is_peak()
    log.info("run %s: %s on %s, mode %s, model %s (reasoning effort %s); %s; peak hours now: %s",
             run_id, ",".join(companies), args.data, args.mode, settings.chat_model, args.reasoning_effort,
             balance_before.line(), peak_at_start)

    scope = prompts.read_scope(companies, coverage, args.data, f"{started_at:%Y-%m-%d}", settings.db_path,
                               market=not args.no_prices)
    version = code_version(scope, args.mode)        # taken now: the code that is about to run, not the tree at the end (DL-32)
    limits = RunLimits(max_tokens=args.max_tokens, max_seconds=args.max_minutes * 60, max_task_calls=args.max_task_calls)
    run = RunState(RunUsage(settings.chat_model), limits)
    evidence = EvidenceLog(run_dir / EVIDENCE_FILE)
    quote_index = QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)
    agent = build_agent(settings, scope, run, evidence, quote_index, run_dir, mode=args.mode,
                        reasoning_effort=args.reasoning_effort)

    mlflow = active = trace_id = None
    if not args.no_mlflow:
        mlflow, active = start_mlflow(run_id)
        mlflow.log_params({"run_id": run_id, "dataset": args.data, "companies": ",".join(companies), "mode": args.mode,
                           "model": settings.chat_model, "reasoning_effort": args.reasoning_effort})

    result: dict[str, Any] = {}
    failure: str | None = None
    stopped_for_balance = False
    wall = time.monotonic()
    try:
        result = agent.invoke(start or {"messages": [HumanMessage(prompts.task_message(scope, args.request))]},
                              config={"recursion_limit": limits.recursion_limit, "run_name": f"report {run_id}"})
    except budget.InsufficientBalance as exc:
        failure, stopped_for_balance = f"The run stopped: {exc}", True
    except KeyboardInterrupt:
        failure = "The run was interrupted"
    except Exception as exc:  # noqa: BLE001 - whatever happened, keep what the run produced
        log.exception("the run failed")
        failure = f"The run failed with {type(exc).__name__}: {str(exc)[:300]}"
    elapsed = time.monotonic() - wall

    messages = result.get("messages") or []
    final_text = next((m.text for m in reversed(messages) if m.type == "ai" and m.text), "")
    report_path, incomplete = finalise_report(run_dir, run, final_text, failure)

    usage = run.usage.to_dict()
    write_json(run_dir / "usage.json", {"run_id": run_id, "elapsed_seconds": round(elapsed, 1), **usage,
                                         "limits": limits.to_dict(), "state": run.to_dict()})
    write_json(run_dir / "todos.json", {"final": result.get("todos") or (run.todo_history[-1] if run.todo_history else []),
                                         "history": run.todo_history})
    transcripts = run_dir / "transcripts"
    transcripts.mkdir(exist_ok=True)
    if messages:
        write_json(transcripts / "lead.json", {"agent": LEAD, "messages": [compact_message(m) for m in messages]})
        save_lead_state(run_dir, result)
    for key, transcript in run.transcripts.items():
        if key != LEAD or not messages:
            write_json(transcripts / f"{transcript['agent']}_{key[-8:]}.json", transcript)

    checks_summary = None
    if not args.no_checks:
        try:
            from app.deep import checks

            checks_summary = checks.check_run(run_dir, settings, scope)
        except Exception as exc:  # noqa: BLE001 - a broken check must not lose the run
            log.exception("report checks failed")
            checks_summary = {"error": f"{type(exc).__name__}: {exc}"}

    try:
        balance_after = budget.deepseek_balance(settings.deepseek_api_key)
    except Exception:  # noqa: BLE001
        balance_after = None
    total = usage["total"]
    budget.log_deepseek_run("report", run_id, model=settings.chat_model, usage={
        "calls": total["model_calls"], "prompt_tokens": total["prompt_tokens"], "cached_tokens": total["cache_hit_tokens"],
        "cache_miss_tokens": total["cache_miss_tokens"], "completion_tokens": total["completion_tokens"],
        "reasoning_tokens": total["reasoning_tokens"], "cost_cny": total["cost_cny"],
    }, extra={"dataset": args.data, "mode": args.mode, "elapsed_seconds": round(elapsed, 1),
              "incomplete": bool(incomplete), "evidence_records": len(evidence)})

    if mlflow is not None:
        try:
            trace_id = mlflow.get_last_active_trace_id()
            mlflow.log_metrics({"total_tokens": total["total_tokens"], "cost_cny": total["cost_cny"],
                                "elapsed_seconds": elapsed, "model_calls": total["model_calls"],
                                "evidence_records": len(evidence), "incomplete": float(bool(incomplete))})
            mlflow.log_artifact(str(report_path))
        finally:
            mlflow.end_run()

    write_json(run_dir / "run.json", {
        "run_id": run_id, "started_at": started_at.isoformat(timespec="seconds"), "elapsed_seconds": round(elapsed, 1),
        "dataset": args.data, "companies": companies, "mode": args.mode, "model": settings.chat_model,
        "request": args.request or None, **version,
        "share_prices": None if not scope.market else {"cutoff": scope.market.cutoff, "source": scope.market.source},
        "continued_from": None if not continued else {
            key: continued.get(key) for key in ("run_id", "prompt_sha256", "total_tokens", "cost_cny", "model_calls",
                                                "elapsed_seconds", "peak_hours_at_start", "by_agent")},
        "reasoning_effort": args.reasoning_effort, "incomplete": bool(incomplete), "incomplete_reason": incomplete,
        "failure": failure, "model_calls": total["model_calls"], "peak_hours_at_start": peak_at_start,
        "by_agent": {name: {key: counter[key] for key in ("model_calls", "total_tokens", "cost_cny")}
                     for name, counter in usage["by_agent"].items()},
        "check_report_calls": run.lint_history, "forced_wrap_ups": run.forced, "sent_back": run.sent_back,
        "balance_before_cny": balance_before.total, "balance_after_cny": getattr(balance_after, "total", None),
        "cost_cny": total["cost_cny"], "total_tokens": total["total_tokens"], "evidence_records": len(evidence),
        "checks": checks_summary if "error" in (checks_summary or {}) or checks_summary is None       # the detail is in
        else {"summary": checks_summary.get("summary")},                                                # checks.json
        "mlflow": None if mlflow is None else {
            "tracking_uri": f"sqlite:///{MLFLOW_DB.name}", "experiment": EXPERIMENT, "run_name": run_id,   # from the project root
            "mlflow_run_id": active.info.run_id if active else None, "trace_id": trace_id,
            "open_with": f"mlflow ui --backend-store-uri sqlite:///{MLFLOW_DB.name}  (then Experiments > {EXPERIMENT} > Traces)"},
    })

    print(f"\nreport:   {report_path}" + (f"\n          INCOMPLETE: {incomplete}" if incomplete else ""))
    print(f"evidence: {run_dir / EVIDENCE_FILE} ({len(evidence)} records)")
    print(f"usage:    {total['total_tokens']:,} tokens ({total['cache_hit_tokens']:,} cache hits, "
          f"{total['cache_miss_tokens']:,} misses, {total['completion_tokens']:,} completion) in "
          f"{total['model_calls']} model calls, {elapsed / 60:.1f} min, CNY {total['cost_cny']:.4f}")
    for name, counter in usage["by_agent"].items():
        print(f"          {name:18s} {counter['model_calls']:3d} calls {counter['total_tokens']:>9,} tokens CNY {counter['cost_cny']:.4f}")
    if continued:
        print(f"          continued from {continued['run_id']}: {continued['total_tokens']:,} tokens, "
              f"{continued['model_calls']} model calls and CNY {continued['cost_cny']:.4f} were spent there")
    if checks_summary:
        print(f"checks:   {json.dumps(checks_summary.get('summary', checks_summary), ensure_ascii=False)}")
    if balance_after is not None:
        print(f"balance:  {balance_before.total:.2f} -> {balance_after.total:.2f} {balance_after.currency} "
              f"(the endpoint lags by a few minutes)")
    if mlflow is not None:
        print(f"trace:    mlflow ui --backend-store-uri sqlite:///{MLFLOW_DB.name}   # experiment {EXPERIMENT}, run {run_id}")
    if stopped_for_balance:
        return 3
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
