"""Score the stored answers of an earlier evaluation again with the current judge.

Why: the judge changed together with the answering model (the Fireworks-hosted
judges are unavailable, and a DeepSeek judge may not grade DeepSeek answers).
Comparing pass rates across that change would mix two effects. Re-scoring the
answers the old model gave, with the judge the new numbers use, removes one.

Usage, from the project root:
    python scripts/rejudge.py eval/dev_results.json --questions questions/dev_questions_with_answers.json
    python scripts/rejudge.py eval/extra_results.json --questions questions/extra_questions.json

Reads <results>.json, calls no answering model, and writes
<out>/<stem>_rejudged_<judge>.json next to it (never overwriting). Only the
judge is paid for, through the capped OpenAI ledger.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from openai import OpenAI  # noqa: E402

from app import budget  # noqa: E402
from app import eval as ev  # noqa: E402
from app.config import load_settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path, help="a *_results.json written by scripts/eval_dev.py")
    parser.add_argument("--questions", type=Path, required=True, help="the question file with gold answers")
    parser.add_argument("--judge-model", default=ev.JUDGE_MODEL)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    stored = json.loads(args.results.read_text())
    items = {item["id"]: item for item in json.loads(args.questions.read_text())}
    out = (args.out or args.results.parent) / f"{args.results.stem.removesuffix('_results')}_rejudged_{args.judge_model}.json"
    if out.exists():
        print(f"{out} exists; not overwriting")
        return 2

    settings = load_settings()
    ledger = budget.OpenAILedger()
    before = ledger.spent_usd()
    budget.openai_cost_usd(args.judge_model)
    client = OpenAI(api_key=settings.openai_api_key, max_retries=0, timeout=60)

    def charge(usage) -> None:
        cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        ledger.charge(args.judge_model, "judge", input_tokens=(usage.prompt_tokens or 0) - cached,
                      cached_input_tokens=cached, output_tokens=usage.completion_tokens or 0)

    judge = ev.chat_judge(client.chat.completions.create, model=args.judge_model, before_call=ledger.check, on_usage=charge)
    rows, changed = [], []
    for row in stored["questions"]:
        item = items[row["id"]]
        records = []
        for run in row["runs"]:
            score = ev.score_answer(item, run["answer"], judge)
            records.append({"run": run["run"], "passed_before": run["passed"], "passed_now": score.passed, "detail": score.detail})
            if score.passed != run["passed"]:
                changed.append(f"{row['id']} run {run['run']}: {run['passed']} -> {score.passed}")
        rows.append({"id": row["id"], "evaluation": row["evaluation"], "runs": records,
                     "passes_before": sum(r["passed_before"] for r in records),
                     "passes_now": sum(r["passed_now"] for r in records)})
    total = sum(len(r["runs"]) for r in rows)
    report = {
        "source": str(args.results), "judge_model": args.judge_model,
        "original_judge": (stored.get("config") or {}).get("judge_model"),
        "answering_model": (stored.get("config") or {}).get("chat_model"),
        "passes_before": f"{sum(r['passes_before'] for r in rows)}/{total}",
        "passes_now": f"{sum(r['passes_now'] for r in rows)}/{total}",
        "judged_runs": sum(len(r["runs"]) for r in rows if r["evaluation"] in ("llm_judge", "declines")),
        "changed": changed, "questions": rows, "judge_usd": round(ledger.spent_usd() - before, 6),
    }
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "questions"}, indent=1, ensure_ascii=False))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
