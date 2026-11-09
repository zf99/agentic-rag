"""Evaluate the agent on the public dev set with the real model and judges.

Usage, from the project root (needs FIREWORKS_API_KEY in .env):
    python scripts/eval_dev.py                         # 3 runs per question, two judges, judge sanity check
    python scripts/eval_dev.py --runs 1 --ids q_001,q_012
    python scripts/eval_dev.py --runs 1 --write-answers dev_answers.json   # the submission file, from this run
    python scripts/eval_dev.py --questions questions/extra_questions.json --name extra
    python scripts/eval_dev.py --name dev_no_reasoning --reasoning-effort none   # ablation

Writes <out>/<name>_results.json (every run, answer and score) and <out>/<name>_summary.md.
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

from app import agent  # noqa: E402
from app import eval as ev  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.llm import LLM  # noqa: E402
from app.tools import pdf_tool  # noqa: E402

KEY_FILE = ROOT / "questions" / "dev_questions_with_answers.json"
TEMPLATE_FILE = ROOT / "questions" / "dev_answers_example.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=ev.DEFAULT_RUNS)
    parser.add_argument("--questions", type=Path, default=KEY_FILE, help="question file with gold answers")
    parser.add_argument("--name", default="dev", help="prefix of the output files")
    parser.add_argument("--reasoning-effort", default=None, help="passed to the chat model; 'none' switches thinking off")
    parser.add_argument("--ids", help="comma-separated question ids (default: all)")
    parser.add_argument("--judge-model", default=ev.JUDGE_MODEL)
    parser.add_argument("--second-judge-model", default=ev.SECOND_JUDGE_MODEL, help="'none' to skip")
    parser.add_argument("--no-sanity", action="store_true", help="skip the judge check on the key itself")
    parser.add_argument("--out", type=Path, default=ROOT / "eval")
    parser.add_argument("--write-answers", type=Path, metavar="PATH",
                        help="also write the first run's answers as dev_answers.json at PATH")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    items = json.loads(args.questions.read_text())
    if args.ids:
        wanted = set(args.ids.split(","))
        items = [item for item in items if item["id"] in wanted]
    settings = load_settings()
    client = LLM(settings).client.with_options(max_retries=0, timeout=60)
    judge = ev.fireworks_judge(client.chat.completions.create, model=args.judge_model)
    second = None
    if args.second_judge_model and args.second_judge_model.lower() != "none":
        second = ev.fireworks_judge(client.chat.completions.create, model=args.second_judge_model)

    print(f"{len(items)} questions x {args.runs} runs; answering with {settings.chat_model}; judge {args.judge_model}"
          + (f"; second judge {args.second_judge_model}" if second else ""), flush=True)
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
              f"{record['prompt_tokens'] + record['completion_tokens']} tokens"
              + (f" | unsupported={record['unsupported_terms']}" if record.get("unsupported_terms") else "")
              + ("" if record["passed"] else f"\n    {record['detail'][:300]}"), flush=True)

    started = time.time()
    chunks_file = settings.index_dir / pdf_tool.CHUNKS_FILE
    known = ev.known_text(chunks_file, settings.db_path) if chunks_file.exists() else None
    report = ev.evaluate(items, lambda q: agent.answer_question(q, reasoning_effort=args.reasoning_effort), judge,
                         runs=args.runs, second_judge=second, on_progress=progress, known=known)
    report["judge_sanity"] = sanity
    report["config"] = {"chat_model": settings.chat_model, "embedding_model": settings.embedding_model,
                        "judge_model": args.judge_model, "second_judge_model": args.second_judge_model if second else None,
                        "runs": args.runs, "max_steps": agent.MAX_STEPS,
                        "reasoning_effort": args.reasoning_effort or agent.REASONING_EFFORT,
                        "questions": str(args.questions.relative_to(ROOT) if args.questions.is_relative_to(ROOT) else args.questions),
                        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S")}

    args.out.mkdir(parents=True, exist_ok=True)
    results, summary = args.out / f"{args.name}_results.json", args.out / f"{args.name}_summary.md"
    results.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    title = f"# Evaluation: {args.name} ({args.questions.name}" + (f", reasoning_effort={args.reasoning_effort}" if args.reasoning_effort else "") + ")"
    summary.write_text(ev.render_summary(report).replace("# Dev-set evaluation", title, 1), encoding="utf-8")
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
    sys.exit(main())
