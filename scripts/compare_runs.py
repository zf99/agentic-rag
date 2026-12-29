"""Compare repeated runs of one report configuration (stability).

Same data, same prompts, same model: the numbers must be identical, and what
differs in the conclusions is listed.

1. Table cells: every cell the fixed layout prescribes, run against run.
   Identical means the same number at the same precision. Columns a run adds
   on its own are not compared.
2. Leaders: which company each run names as largest, fastest-growing and so
   on, read from the cross-company table.
3. Quotations: how many each run uses and how many are shared.
4. Figures in sentences: the set of figures each run states outside tables.
5. With --judge: a model (OpenAI, on the ledger) reads the summaries and the
   comparison sections side by side and lists statements that contradict each
   other, as opposed to differences in what was chosen to be said.

    python scripts/compare_runs.py runs/final-v1-a runs/final-v1-b runs/final-v1-c --judge --out eval/stability_v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.deep import checks, facts, rubric, truth  # noqa: E402
from app.deep.quotes import norm as norm_quote  # noqa: E402

LEADER_ROWS = ("Revenue (USD bn)", "Revenue growth (%)", "Revenue increase (USD bn)", "Net income (USD bn)",
               "Gross margin (%)", "Operating margin (%)", "Net margin (%)", "R&D as % of revenue", "Current ratio",
               "Capital expenditures (USD bn)", "CapEx as % of revenue", "Free cash flow (USD bn)")
JUDGE_SYSTEM = """You compare versions of the same research report, written by separate runs of one system from the same data.
Return only JSON: {"contradictions": [{"topic": "...", "statements": {"<version>": "..."}}], "differences_in_emphasis": ["..."]}
A contradiction is two versions stating incompatible things about the same fact: a different number for the same metric and period, a different company named as leader on the same measure, opposite directions of the same change. A version that mentions something another leaves out, or words it differently, is a difference in emphasis: list at most eight of those, one line each."""


def load_run(run_dir: Path) -> dict:
    scope, run = rubric.scope_of_run(run_dir)
    report = (run_dir / "report.md").read_text(encoding="utf-8")
    quotes = set()
    for line in report.splitlines():
        for match in checks.QUOTE.finditer(line):
            text = match.group(1) or match.group(2)
            citation = checks.CITATION.search(line[match.end():match.end() + 80])
            if citation:
                quotes.add((citation.group(1), citation.group(2), " ".join(norm_quote(text).split())[:80]))
    prose = set()
    for line in report.splitlines():
        if not line.lstrip().startswith("|"):
            prose.update(figure["text"] for figure in checks.figures(line))
    tables = truth.report_tables(report, scope)
    leaders = {}
    for name in LEADER_ROWS:
        values = {}
        for company in scope.companies:
            shown = facts._find(tables, {"table": "Cross-company comparison", "company": "", "row": name, "column": company})
            parsed = truth.parse_number(shown) if shown is not None else None
            if parsed:
                values[company] = parsed[0]
        if len(values) == len(scope.companies):
            leaders[name] = max(values, key=values.get)
    from app.config import load_settings

    cells = {key: value for key, value in truth.fixed_cells(report, scope, load_settings(run["dataset"]).db_path).items()
             if value is not None}
    return {"name": run_dir.name, "run": run, "scope": scope, "report": report, "cells": cells,
            "quotes": quotes, "prose_figures": prose, "leaders": leaders,
            "summary": facts._section(report, "Summary"), "comparison": facts._section(report, "Cross-company comparison")}


def compare(runs: list[dict]) -> dict:
    keys = set().union(*(run["cells"] for run in runs))
    in_all = [key for key in keys if all(key in run["cells"] for run in runs)]
    differing = sorted(key for key in in_all if len({run["cells"][key] for run in runs}) > 1)
    partial = sorted(key for key in keys if key not in in_all)
    pairs = {}
    for a, b in combinations(runs, 2):
        union, shared = a["quotes"] | b["quotes"], a["quotes"] & b["quotes"]
        figures_union, figures_shared = a["prose_figures"] | b["prose_figures"], a["prose_figures"] & b["prose_figures"]
        pairs[f'{a["name"]} vs {b["name"]}'] = {
            "quotations_shared": len(shared), "quotations_union": len(union),
            "prose_figures_shared": len(figures_shared), "prose_figures_union": len(figures_union)}
    leader_rows = sorted(set().union(*(run["leaders"] for run in runs)))
    return {
        "runs": [run["name"] for run in runs],
        "prompt_sha256": sorted({str(run["run"].get("prompt_sha256")) for run in runs}),
        "cells": {"in_every_run": len(in_all), "identical": len(in_all) - len(differing), "different": len(differing),
                  "not_in_every_run": len(partial),
                  "different_cells": [{"cell": key, **{run["name"]: run["cells"][key] for run in runs}} for key in differing[:60]],
                  "partial_cells": partial[:40]},
        "leaders": {row: {run["name"]: run["leaders"].get(row) for run in runs} for row in leader_rows},
        "leaders_agree": all(len({run["leaders"].get(row) for run in runs}) == 1 for row in leader_rows),
        "quotations": {run["name"]: len(run["quotes"]) for run in runs},
        "prose_figures": {run["name"]: len(run["prose_figures"]) for run in runs},
        "pairs": pairs,
    }


def judge_conclusions(runs: list[dict]) -> dict:
    parts = []
    for run in runs:
        parts.append(f'=== Version {run["name"]} ===\n## Summary\n{run["summary"].strip()}\n\n## Cross-company comparison\n'
                     + "\n".join(line for line in run["comparison"].splitlines() if not line.lstrip().startswith("|")).strip())
    create = rubric.openai_create()
    response = create(messages=[{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": "\n\n".join(parts)}],
                      **rubric.JUDGE_OPTIONS)
    text = response.choices[0].message.content or ""
    start, end = text.find("{"), text.rfind("}")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return {"error": "the judge reply was not JSON", "reply": text[:500]}


def render(result: dict, conclusions: dict | None) -> str:
    cells, names = result["cells"], result["runs"]
    lines = [f"# Stability: {len(names)} runs of one configuration", "",
             "Runs: " + ", ".join(f"`{name}`" for name in names) + f". Prompt hash: {', '.join(result['prompt_sha256'])}.", "",
             "## Table cells", "",
             f"- cells present in every run: {cells['in_every_run']}",
             f"- identical in every run: **{cells['identical']}**",
             f"- different between runs: **{cells['different']}**",
             f"- present in some runs only: {cells['not_in_every_run']}", ""]
    if cells["different_cells"]:
        lines += ["| cell | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
        lines += [f"| {item['cell']} | " + " | ".join(str(item[name]) for name in names) + " |" for item in cells["different_cells"]]
        lines.append("")
    if cells["partial_cells"]:
        lines += ["Cells not in every run (first 40): " + "; ".join(cells["partial_cells"]), ""]
    lines += ["## Leaders in the cross-company table", "", "| measure | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    lines += [f"| {row} | " + " | ".join(str(result["leaders"][row][name]) for name in names) + " |" for row in result["leaders"]]
    lines += ["", f"Same leader on every measure in every run: **{'yes' if result['leaders_agree'] else 'no'}**.", "",
              "## What each run chose to say", "", "| run | quotations | figures in sentences |", "|---|---|---|"]
    lines += [f"| `{name}` | {result['quotations'][name]} | {result['prose_figures'][name]} |" for name in names]
    lines += ["", "| pair | quotations shared / in either | figures in sentences shared / in either |", "|---|---|---|"]
    lines += [f"| {pair} | {v['quotations_shared']}/{v['quotations_union']} | {v['prose_figures_shared']}/{v['prose_figures_union']} |"
              for pair, v in result["pairs"].items()]
    if conclusions is not None:
        lines += ["", "## Conclusions compared by the judge (`gpt-6-luna`)", ""]
        if conclusions.get("error"):
            lines.append(f"Judge error: {conclusions['error']}")
        contradictions = conclusions.get("contradictions") or []
        lines.append(f"Contradictions between runs: **{len(contradictions)}**.")
        for item in contradictions:
            lines.append(f"- {item.get('topic')}: " + "; ".join(f"{k}: {v}" for k, v in (item.get("statements") or {}).items()))
        lines += ["", "Differences in emphasis:"] + [f"- {text}" for text in conclusions.get("differences_in_emphasis") or []]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dirs", nargs="+", type=Path)
    parser.add_argument("--judge", action="store_true", help="have the judge compare the conclusions (OpenAI, on the ledger)")
    parser.add_argument("--out", type=Path, help="write <out>.json and <out>.md")
    args = parser.parse_args()
    runs = [load_run(run_dir) for run_dir in args.run_dirs]
    result = compare(runs)
    conclusions = judge_conclusions(runs) if args.judge else None
    if conclusions is not None:
        result["conclusions"] = conclusions
    text = render(result, conclusions)
    print(text)
    if args.out:
        args.out.with_suffix(".json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        args.out.with_suffix(".md").write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
