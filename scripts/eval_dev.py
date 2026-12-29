"""Evaluate the question-answering agent on a gold set with the real model and a judge.

Usage, from the project root (needs DEEPSEEK_API_KEY and OPENAI_API_KEY in .env):
    python scripts/eval_dev.py --name dev_deepseek                      # 3 runs per question, judge sanity check
    python scripts/eval_dev.py --name smoke --runs 1 --ids q_001,q_012
    python scripts/eval_dev.py --name extra_deepseek --questions questions/extra_questions.json
    python scripts/eval_dev.py --name dev_deepseek_think --reasoning-effort high   # thinking on

Writes <out>/<name>_results.json (every run, answer and score) and <out>/<name>_summary.md.
Existing result files are never overwritten: pick a new --name.

Money: answers come from DeepSeek (the balance is read before and after and
the run is appended to usage/deepseek_runs.jsonl); the judge is an OpenAI model
whose spend goes through the capped ledger in usage/openai_ledger.json.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from openai import OpenAI  # noqa: E402

from app import agent, budget  # noqa: E402
from app import eval as ev  # noqa: E402
from app.config import FIREWORKS_BASE_URL, load_settings  # noqa: E402
from app.tools import pdf_tool  # noqa: E402

KEY_FILE = ROOT / "questions" / "dev_questions_with_answers.json"
TEMPLATE_FILE = ROOT / "questions" / "dev_answers_example.json"


JUDGE_SPEND_USD = [0.0]      # this process's judge spend; the ledger also holds what concurrent runs spent


def make_judge(provider: str, model: str, settings, ledger: budget.OpenAILedger) -> ev.JudgeFn:
    """A judge on OpenAI (charged to the ledger) or on Fireworks (needs FIREWORKS_API_KEY)."""
    if provider == "fireworks":
        if not settings.fireworks_api_key:
            raise SystemExit("FIREWORKS_API_KEY is not set; use --judge-provider openai")
        client = OpenAI(api_key=settings.fireworks_api_key, base_url=FIREWORKS_BASE_URL, max_retries=0, timeout=60)
        return ev.chat_judge(client.chat.completions.create, model=model, options=ev.JUDGE_OPTIONS["fireworks"])
    budget.openai_cost_usd(model)                    # fails now for a model without a listed price
    client = OpenAI(api_key=settings.openai_api_key, max_retries=0, timeout=60)

    def charge(usage) -> None:
        cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        JUDGE_SPEND_USD[0] += ledger.charge(model, "judge", input_tokens=(usage.prompt_tokens or 0) - cached,
                                            cached_input_tokens=cached, output_tokens=usage.completion_tokens or 0)

    return ev.chat_judge(client.chat.completions.create, model=model, options=ev.JUDGE_OPTIONS["openai"],
                         before_call=ledger.check, on_usage=charge)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=ev.DEFAULT_RUNS)
    parser.add_argument("--questions", type=Path, default=KEY_FILE, help="question file with gold answers")
    parser.add_argument("--name", required=True, help="prefix of the output files; must not exist yet")
    parser.add_argument("--data", default="v1", help="dataset the agent answers from (v1 or v2)")
    parser.add_argument("--reasoning-effort", default=None,
                        help="'none' switches thinking off; low, high or max switch it on (default: agent.REASONING_EFFORT)")
    parser.add_argument("--ids", help="comma-separated question ids (default: all)")
    parser.add_argument("--judge-model", default=ev.JUDGE_MODEL)
    parser.add_argument("--judge-provider", choices=("openai", "fireworks"), default="openai")
    parser.add_argument("--second-judge-model", default=ev.SECOND_JUDGE_MODEL or "none", help="'none' to skip (the default)")
    parser.add_argument("--second-judge-provider", choices=("openai", "fireworks"), default="fireworks")
    parser.add_argument("--no-sanity", action="store_true", help="skip the judge check on the key itself")
    parser.add_argument("--out", type=Path, default=ROOT / "eval")
    parser.add_argument("--write-answers", type=Path, metavar="PATH",
                        help="also write the first run's answers as dev_answers.json at PATH")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    results, summary = args.out / f"{args.name}_results.json", args.out / f"{args.name}_summary.md"
    if results.exists() or summary.exists():
        print(f"{results} or {summary} exists; results are never overwritten, choose another --name")
        return 2

    items = json.loads(args.questions.read_text())
    if args.ids:
        wanted = set(args.ids.split(","))
        items = [item for item in items if item["id"] in wanted]
    settings = load_settings(args.data)
    effort = args.reasoning_effort or agent.REASONING_EFFORT
    ledger = budget.OpenAILedger()
    balance_before = budget.require_balance(settings.deepseek_api_key, settings.deepseek_base_url)
    openai_before = ledger.spent_usd()
    judge = make_judge(args.judge_provider, args.judge_model, settings, ledger)
    second = None
    if args.second_judge_model and args.second_judge_model.lower() != "none":
        second = make_judge(args.second_judge_provider, args.second_judge_model, settings, ledger)

    print(f"{len(items)} questions x {args.runs} runs on {settings.dataset}; answering with {settings.chat_model} "
          f"(reasoning effort {effort}); judge {args.judge_model} via {args.judge_provider}"
          + (f"; second judge {args.second_judge_model}" if second else ""), flush=True)
    print(f"DeepSeek balance before: {balance_before.line()}; OpenAI spend so far ${openai_before:.4f}", flush=True)
    sanity = None
    if not args.no_sanity:
        sanity = ev.judge_sanity(items, judge)
        print(f"judge sanity: reference passed {sanity['gold_passes']}/{sanity['judged']}, "
              f"corrupted failed {sanity['corrupted_fails']}/{sanity['judged']}"
              + (f"; failures: {sanity['failures']}" if sanity["failures"] else ""), flush=True)

    def progress(qid: str, record: dict) -> None:
        status = "pass" if record["passed"] else "FAIL"
        print(f"{qid} run {record['run']}: {status} | {record['stop_reason']} | calls={record['model_calls']} "
              f"tools={record['modalities']} routing={'ok' if record['routing_ok'] else 'MISS'} "
              f"retrieval={record['retrieval_hit']} | {record['elapsed']}s "
              f"{record['prompt_tokens'] + record['completion_tokens']} tokens CNY {record['cost_cny']:.4f}"
              + (f" | unsupported={record['unsupported_terms']}" if record.get("unsupported_terms") else "")
              + ("" if record["passed"] else f"\n    {record['detail'][:300]}"), flush=True)

    def answer(question: str) -> agent.AgentResult:
        result = agent.answer_question(question, settings=settings, reasoning_effort=effort)
        if result.error and "insufficient balance" in result.error:
            raise budget.InsufficientBalance(result.error)      # stop the whole evaluation, not one question
        return result

    started = time.time()
    chunks_file = settings.index_dir / pdf_tool.CHUNKS_FILE
    known = ev.known_text(chunks_file, settings.db_path) if chunks_file.exists() else None
    report = ev.evaluate(items, answer, judge, runs=args.runs, second_judge=second, on_progress=progress, known=known)
    report["judge_sanity"] = sanity
    s = report["summary"]
    usage = {"calls": sum(x["model_calls"] for r in report["questions"] for x in r["runs"]),
             "prompt_tokens": s["total_prompt_tokens"], "cached_tokens": s["total_cached_tokens"],
             "cache_miss_tokens": s["total_cache_miss_tokens"], "completion_tokens": s["total_completion_tokens"],
             "reasoning_tokens": s["total_reasoning_tokens"], "cost_cny": s["total_cost_cny"]}
    budget.log_deepseek_run("qa_eval", args.name, model=settings.chat_model, usage=usage,
                            extra={"questions": len(items), "runs": args.runs, "reasoning_effort": effort,
                                   "dataset": settings.dataset})
    balance_after = budget.deepseek_balance(settings.deepseek_api_key, settings.deepseek_base_url)
    report["config"] = {"chat_model": settings.chat_model, "embedding_model": settings.embedding_model,
                        "dataset": settings.dataset,
                        "judge_model": args.judge_model, "judge_provider": args.judge_provider,
                        "second_judge_model": args.second_judge_model if second else None,
                        "runs": args.runs, "max_steps": agent.MAX_STEPS, "reasoning_effort": effort,
                        "questions": str(args.questions.relative_to(ROOT) if args.questions.is_relative_to(ROOT) else args.questions),
                        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "deepseek_balance_before": balance_before.total, "deepseek_balance_after": balance_after.total,
                        "deepseek_balance_currency": balance_after.currency,
                        "openai_judge_usd": round(JUDGE_SPEND_USD[0], 6)}

    args.out.mkdir(parents=True, exist_ok=True)
    results.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    title = (f"# Evaluation: {args.name} ({args.questions.name}, {settings.chat_model}, reasoning_effort={effort}, "
             f"data {settings.dataset}, judge {args.judge_model})")
    text = ev.render_summary(report).replace("# Dev-set evaluation", title, 1)
    text += (f"DeepSeek balance {balance_before.total:.2f} -> {balance_after.total:.2f} {balance_after.currency} "
             f"(the endpoint lags by minutes and the key is shared, so this is not the cost of this run); "
             f"judge spend ${report['config']['openai_judge_usd']:.4f}.\n")
    summary.write_text(text, encoding="utf-8")
    print(f"\n{summary.read_text()}")
    print(f"wrote {results} and {summary} in {time.time() - started:.0f}s")

    if args.write_answers:
        order = list(json.loads(TEMPLATE_FILE.read_text())) if TEMPLATE_FILE.exists() else [r["id"] for r in report["questions"]]
        answers = {r["id"]: r["runs"][0]["answer"] for r in report["questions"]}
        missing = [qid for qid in order if qid not in answers]
        if missing:
            print(f"not writing {args.write_answers}: no answers for {missing} (run without --ids)")
            return 1
        args.write_answers.write_text(json.dumps({qid: answers[qid] for qid in order}, indent=2, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
        print(f"wrote {args.write_answers} from run 1")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except budget.InsufficientBalance as exc:
        print(f"STOPPED: {exc}. No further model calls; record this in docs/progress.md.")
        sys.exit(3)
    except budget.OpenAIBudgetExceeded as exc:
        print(f"STOPPED: {exc}")
        sys.exit(4)
