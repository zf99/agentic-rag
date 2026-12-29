"""Build the comparison table of evaluation rounds from their result files.

Usage, from the project root:
    python scripts/compare_evals.py                      # prints the Markdown
    python scripts/compare_evals.py --out eval/phase1_deepseek_vs_fireworks.md
    python scripts/compare_evals.py --rounds phase4 --out eval/phase4_regression_table.md

Reads only files under eval/; calls no model. Costs of DeepSeek rounds are the
per-call costs recorded at the time (list price, peak or off-peak). The
Fireworks rounds recorded tokens only, so their cost is tokens times the list
price of 2026-11-09 without any cache discount.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "eval"
FIREWORKS_USD_PER_M = {"accounts/fireworks/models/qwen3p8-max": (2.00, 6.00)}      # input, output

# (label, dev results, extra results, rejudged dev, rejudged extra)
ROUNDS = [
    ("Fireworks qwen3p8-max (baseline)", "dev_results.json", "extra_results.json",
     "dev_rejudged_gpt-6-luna.json", "extra_rejudged_gpt-6-luna.json"),
    ("DeepSeek deepseek-flash, thinking off", "dev_deepseek_results.json", "extra_deepseek_results.json", None, None),
    ("DeepSeek deepseek-flash, thinking high", "dev_deepseek_think_high_results.json",
     "extra_deepseek_think_high_results.json", None, None),
    ("DeepSeek deepseek-v4-pro, thinking off", "dev_deepseek_v4pro_results.json", None, None, None),
]


# The regression at the end: the same configuration as the third round above, run again after the Deep Agent was added.
PHASE4_ROUNDS = [
    ROUNDS[0],
    ("Phase 1: deepseek-flash, thinking high", "dev_deepseek_think_high_results.json",
     "extra_deepseek_think_high_results.json", None, None),
    ("Phase 4: the same configuration, run again", "dev_phase4_results.json", "extra_phase4_results.json", None, None),
]
ROUND_SETS = {"phase1": ROUNDS, "phase4": PHASE4_ROUNDS}


def load(name: str | None) -> dict | None:
    path = EVAL / name if name else None
    return json.loads(path.read_text()) if path and path.exists() else None


def cost(report: dict) -> str:
    summary, config = report["summary"], report.get("config", {})
    runs = summary["questions"] * summary["runs_per_question"]
    if summary.get("total_cost_cny"):
        return f"CNY {summary['total_cost_cny'] / runs:.4f}"
    price = FIREWORKS_USD_PER_M.get(config.get("chat_model"))
    if not price:
        return "n/a"
    prompt = sum(x["prompt_tokens"] for r in report["questions"] for x in r["runs"])
    completion = sum(x["completion_tokens"] for r in report["questions"] for x in r["runs"])
    return f"USD {(prompt * price[0] + completion * price[1]) / 1e6 / runs:.4f}"


def row(label: str, which: str, report: dict | None, rejudged: dict | None) -> str:
    if report is None:
        return f"| {label} | {which} | not run | | | | | | |"
    s, config = report["summary"], report.get("config", {})
    judge = (config.get("judge_model") or "").split("/")[-1]
    same_judge = rejudged["passes_now"] if rejudged else (s["passes"] if judge == "gpt-6-luna" else "n/a")
    original = s["passes"] if judge != "gpt-6-luna" else "n/a"
    return (f"| {label} | {which} | {original} | {same_judge} | {s['routing']} | {s['retrieval']} | "
            f"{s['mean_elapsed']} | {s['mean_tokens']:,} | {cost(report)} |")


def matrix(which: str, index: int, rounds: list[tuple]) -> list[str]:
    reports = [(label, load(files[index]), load(files[index + 2])) for label, *files in rounds]
    reports = [(label, report, rejudged) for label, report, rejudged in reports if report]
    ids = [r["id"] for r in reports[0][1]["questions"]]
    lines = [f"### {which}: passes per question under gpt-6-luna", "",
             "| id | " + " | ".join(label for label, _, _ in reports) + " |",
             "|---|" + "---|" * len(reports)]
    for qid in ids:
        cells = []
        for _, report, rejudged in reports:
            source = rejudged["questions"] if rejudged else report["questions"]
            entry = next(r for r in source if r["id"] == qid)
            passes = entry["passes_now"] if rejudged else entry["passes"]
            cells.append(f"{passes}/{len(entry['runs'])}")
        lines.append(f"| {qid} | " + " | ".join(cells) + " |")
    return lines + [""]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--rounds", choices=sorted(ROUND_SETS), default="phase1")
    args = parser.parse_args()
    rounds = ROUND_SETS[args.rounds]
    lines = ["| round | set | passes, original judge | passes, judge gpt-6-luna | routing | retrieval | mean s | "
             "mean tokens per question | cost per question run |", "|---|---|---|---|---|---|---|---|---|"]
    for label, dev, extra, dev_rejudged, extra_rejudged in rounds:
        lines.append(row(label, "dev", load(dev), load(dev_rejudged)))
        if extra:
            lines.append(row(label, "extra", load(extra), load(extra_rejudged)))
    text = "\n".join(lines + [""] + matrix("dev", 0, rounds) + matrix("extra", 1, rounds))
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
