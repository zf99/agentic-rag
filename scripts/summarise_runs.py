"""Tables that compare report runs: cost and its parts, and how much each run read and used.

    python scripts/summarise_runs.py runs/final-v1-a runs/abl-v1-single ... [--out FILE.md]

Reads only the run directories (run.json, usage.json, evidence.jsonl,
checks.json, report.md and the evaluation written by evaluate_report.py).
No model, no network. Three tables:

1. cost: tokens, the share of prompt tokens that were cache hits, model
   calls, minutes, CNY, and CNY at off-peak prices for runs made in peak
   hours (every token costs twice as much then), so that runs are comparable.
   The per-role split is at the prices paid;
2. depth: data-tool calls, quotations in the report and how many filings and
   pages they come from, figures stated in sentences, report size;
3. where the money went: CNY per agent role.

A run without evidence ids (the old single loop) has no per-agent split and
no verify_quote calls; its row says so with "n/a".
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("lead", "financial_analyst", "filing_reader", "fact_checker")


def load(path: Path, default: Any = None) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def table(header: list[str], rows: list[list[Any]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + [
        "| " + " | ".join("n/a" if cell is None else str(cell) for cell in row) + " |" for row in rows]


def evaluation(run_dir: Path) -> dict[str, Any]:
    files = sorted(run_dir.glob("evaluation_r*.json"))
    return load(files[-1] if files else run_dir / "evaluation.json", {})


def facts_of(run_dir: Path) -> dict[str, Any]:
    run, usage = load(run_dir / "run.json", {}), load(run_dir / "usage.json", {})
    result = evaluation(run_dir)
    total = usage.get("total") or {}
    source = run.get("continued_from") or {}
    report = (run_dir / "report.md").read_text(encoding="utf-8") if (run_dir / "report.md").exists() else ""
    tools: Counter = Counter()
    evidence = run_dir / "evidence.jsonl"
    if evidence.exists():
        for line in evidence.read_text(encoding="utf-8").splitlines():
            tools[json.loads(line).get("tool")] += 1
    else:                                            # the old single loop: tool calls are counted in run.json
        tools.update(run.get("tool_calls") or {})
    quotes = (load(run_dir / "checks.json", {}) or {}).get("quotes") or []
    filings = {(q.get("company"), q.get("fiscal_year")) for q in quotes if q.get("company")}
    pages = {(q.get("company"), q.get("fiscal_year"), page) for q in quotes for page in (q.get("pages") or [])}
    prose = "\n".join(line for line in report.splitlines() if not line.lstrip().startswith("|"))
    if source:                                       # a continued run: add the usage of the run it went on from
        first = (load(run_dir.parent / str(source.get("run_id")) / "usage.json", {}) or {}).get("total") or {}
        total = {key: (total.get(key) or 0) + (first.get(key) or 0) for key in set(total) | set(first)
                 if isinstance(total.get(key, 0), (int, float)) and isinstance(first.get(key, 0), (int, float))}
    prompt = total.get("prompt_tokens") or ((total.get("cache_hit_tokens") or 0) + (total.get("cache_miss_tokens") or 0))
    cost = result.get("cost_cny") if result.get("cost_cny") is not None else run.get("cost_cny")
    peak = result.get("peak_hours") if result else run.get("peak_hours_at_start")
    by_agent = run.get("by_agent") or usage.get("by_agent") or {}
    if source:
        by_agent = {role: {"cost_cny": ((by_agent.get(role) or {}).get("cost_cny") or 0)
                           + (((source.get("by_agent") or {}).get(role) or {}).get("cost_cny") or 0)}
                    for role in set(by_agent) | set(source.get("by_agent") or {})}
    return {
        "run": run.get("run_id", run_dir.name) + (" †" if source else ""),
        "data": str(run.get("dataset")) + (" + prices" if run.get("share_prices") else ""), "mode": run.get("mode"),
        "tokens": result.get("tokens") or run.get("total_tokens"), "calls": result.get("model_calls") or run.get("model_calls"),
        "minutes": (result.get("elapsed_seconds") or run.get("elapsed_seconds") or 0) / 60,
        "hit_share": None if not prompt else 100.0 * (total.get("cache_hit_tokens") or 0) / prompt,
        "completion": total.get("completion_tokens"), "reasoning": total.get("reasoning_tokens"),
        "cost": cost, "peak": bool(peak), "off_peak": None if cost is None else cost / 2 if peak else cost,
        "sql": tools.get("run_sql"), "searches": tools.get("search_filings"), "verified": tools.get("verify_quote"),
        "quotes": len(quotes) or (result.get("checks") or {}).get("quotations"),
        "filings": len(filings) or None, "pages": len(pages) or None,
        "figures_in_sentences": len(re.findall(r"(?<![\w.])\d[\d,]*\.?\d*\s?(?:%|x\b|USD bn)", prose)),
        "report_kb": len(report.encode("utf-8")) / 1000,
        "tables": len(re.findall(r"(?m)^\|\s*-{3}", report)),
        "by_agent": {role: (by_agent.get(role) or {}).get("cost_cny") for role in ROLES} if any(r in by_agent for r in ROLES) else {},
        "continued": bool(source),
    }


def render(run_dirs: list[Path]) -> str:
    rows = [facts_of(run_dir) for run_dir in run_dirs]
    num = lambda value, spec: None if value is None else format(value, spec)             # noqa: E731
    out = ["### Cost", ""]
    out += table(["run", "data", "mode", "tokens", "cache hits (% of prompt)", "completion tokens", "of which reasoning",
                  "model calls", "minutes", "CNY", "CNY at off-peak prices"], [
        [f"`{r['run']}`", r["data"], r["mode"], num(r["tokens"], ","), num(r["hit_share"], ".0f"), num(r["completion"], ","),
         num(r["reasoning"], ","), r["calls"], num(r["minutes"], ".1f"),
         None if r["cost"] is None else f"{r['cost']:.2f}" + (" (peak)" if r["peak"] else ""), num(r["off_peak"], ".2f")]
        for r in rows])
    out += ["", "### Depth: what each run read and what its report uses", ""]
    out += table(["run", "SQL calls", "searches", "quotations checked by tool", "quotations in report", "filings quoted",
                  "pages quoted", "figures in sentences", "tables", "report (KB)"], [
        [f"`{r['run']}`", r["sql"], r["searches"], r["verified"], r["quotes"], r["filings"], r["pages"],
         r["figures_in_sentences"], r["tables"], f"{r['report_kb']:.1f}"] for r in rows])
    with_agents = [r for r in rows if r["by_agent"]]
    if with_agents:
        out += ["", "### Where the money went (CNY per agent role)", ""]
        out += table(["run", *ROLES, "all"], [
            [f"`{r['run']}`", *[num(r["by_agent"].get(role), ".2f") for role in ROLES],
             num(sum(v for v in r["by_agent"].values() if v), ".2f")] for r in with_agents])
    notes = []
    if any(r["continued"] for r in rows):
        notes.append("† went on from the state in which another run ended: every figure is the sum of both parts.")
    if any(r["peak"] for r in rows):
        notes.append("(peak): started in DeepSeek's peak hours, when every token costs twice the normal price. "
                     "\"CNY at off-peak prices\" halves those, so that all rows are comparable.")
    return "\n".join(out + ([""] + notes if notes else [])) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dirs", nargs="+", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    text = render(args.run_dirs)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
