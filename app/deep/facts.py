"""The gold question sets as a checklist for a report.

`questions/report_fact_checks.json` lists facts that the take-home's gold
answers state and that a report on the three companies states too: Apple's
FY2025 revenue, the United States share of Microsoft's revenue, which company
grew fastest, and so on. A report must agree with every one that applies to
its dataset and its companies. No model is involved:

- a "cell" fact is compared with one cell of a fixed-layout table;
- a "leader" fact with the company that has the highest value in a row of the
  cross-company table; the sentences that name a leader are listed with
  whether they name the expected company, for a reader or a judge to review;
- a "quotation" fact needs a quotation cited to the named filing.

    python -m app.deep.facts runs/<run_id>          # writes runs/<run_id>/facts.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT
from app.deep import truth
from app.deep.prompts import COMPANY_NAMES, Scope

FACTS_FILE = PROJECT_ROOT / "questions" / "report_fact_checks.json"
PROSE_SECTIONS = ("Summary", "Cross-company comparison")


def _decimals(value: float) -> int:
    text = repr(float(value))
    return len(text.split(".")[1].rstrip("0")) if "." in text else 0


def agrees(shown: str, expected: float, exact: float | None = None) -> bool | None:
    """Does a table cell state the gold value? None when the cell has no number."""
    parsed = truth.parse_number(shown)
    if parsed is None:
        return None
    value, shown_decimals = parsed
    if exact is not None and abs(value - exact) <= 0.5 * 10 ** (-shown_decimals) + 1e-6:
        return True
    coarser = min(shown_decimals, _decimals(expected))
    return abs(value - expected) <= 0.5 * 10 ** (-coarser) + 1e-6


def _find(tables: dict, locator: dict[str, str]) -> str | None:
    cell = truth.Cell(locator["table"], locator["company"], truth.norm(locator["row"]), truth.norm(locator["column"]), ())
    for rows in tables.get((locator["table"], locator["company"]), []):
        shown = truth._lookup(rows, cell)
        if shown is not None:
            return shown
    return None


def _section(report: str, name: str) -> str:
    lines, inside, out = report.splitlines(), False, []
    for line in lines:
        if line.startswith("## "):
            inside = line[3:].strip().lower().startswith(name.lower())
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def leader_sentences(report: str, pattern: str, company: str) -> list[dict[str, Any]]:
    """Sentences of the summary and the comparison that name a leader, and whether they name `company`."""
    names = {ticker: (COMPANY_NAMES.get(ticker, ticker).lower(), ticker.lower()) for ticker in COMPANY_NAMES}
    found = []
    for section in PROSE_SECTIONS:
        for line in _section(report, section).splitlines():
            if line.lstrip().startswith("|"):
                continue
            for sentence in re.split(r"(?<=[.;])\s+", line):
                if re.search(pattern, sentence, re.I):
                    lowered = sentence.lower()
                    found.append({"section": section, "sentence": sentence.strip()[:300],
                                  "names_expected_company": any(name in lowered for name in names[company]),
                                  "names": [t for t, forms in names.items() if any(form in lowered for form in forms)]})
    return found


def check_fact(fact: dict[str, Any], report: str, scope: Scope, tables: dict) -> dict[str, Any]:
    out = {"id": fact["id"], "from": fact["from"], "kind": fact["kind"], "statement": fact["statement"]}
    where = fact["where"].get(scope.dataset)
    if where is None:
        return {**out, "status": "not applicable", "why": f"the fact is not shown in a {scope.dataset} report"}
    if fact["kind"] == "cell":
        if any(locator["company"] not in scope.companies for locator in where):
            return {**out, "status": "not applicable", "why": "company not in this report"}
        for locator in where:
            shown = _find(tables, locator)
            if shown is not None:
                verdict = agrees(shown, fact["expected"], fact.get("exact"))
                return {**out, "status": "agrees" if verdict else "contradicts", "shown": shown, "expected": fact["expected"],
                        "where": f'{locator["company"]}: {locator["table"]} / {locator["row"]} / {locator["column"]}'}
        return {**out, "status": "not stated", "expected": fact["expected"]}
    if fact["kind"] == "leader":
        if not scope.multi or fact["expected_company"] not in scope.companies:
            return {**out, "status": "not applicable", "why": "needs the cross-company comparison"}
        values = {}
        for company in scope.companies:
            shown = _find(tables, {"table": "Cross-company comparison", "company": "", "row": fact["row"], "column": company})
            parsed = truth.parse_number(shown) if shown is not None else None
            if parsed:
                values[company] = parsed[0]
        sentences = leader_sentences(report, fact["prose"], fact["expected_company"])
        out.update(sentences=sentences, expected=f'{fact["expected_company"]} {fact["expected"]}')
        if len(values) < len(scope.companies):
            return {**out, "status": "not stated", "why": f'row "{fact["row"]}" is not complete in the comparison table'}
        leader = max(values, key=values.get)
        right = leader == fact["expected_company"] and agrees(str(values[leader]), fact["expected"]) is True
        return {**out, "status": "agrees" if right else "contradicts", "shown": f"{leader} {values[leader]}",
                "sentences_naming_another_company_only": sum(1 for s in sentences if not s["names_expected_company"])}
    if fact["kind"] == "quotation":
        if fact["company"] not in scope.companies:
            return {**out, "status": "not applicable", "why": "company not in this report"}
        pattern = rf'\(\s*{fact["company"]}\s+FY\s?{fact["fiscal_year"]}\s+10-K'
        count = len(re.findall(pattern, report))
        return {**out, "status": "agrees" if count else "not stated", "shown": f"{count} citation(s) of this filing"}
    raise ValueError(f"unknown kind of fact: {fact['kind']}")


def check_facts(report: str, scope: Scope, facts_file: Path = FACTS_FILE) -> dict[str, Any]:
    facts = json.loads(Path(facts_file).read_text(encoding="utf-8"))["facts"]
    tables = truth.report_tables(report, scope)
    results = [check_fact(fact, report, scope, tables) for fact in facts]
    count = {status: sum(1 for r in results if r["status"] == status)
             for status in ("agrees", "contradicts", "not stated", "not applicable")}
    applicable = len(results) - count["not applicable"]
    return {"summary": {"facts": len(results), "applicable": applicable, **count,
                        "agrees_pct_of_applicable": round(100.0 * count["agrees"] / applicable, 1) if applicable else None},
            "facts": results}


def check_run(run_dir: Path) -> dict[str, Any]:
    from app.agent import coverage_of
    from app.config import load_settings
    from app.deep import prompts

    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    settings = load_settings(run["dataset"])
    scope = prompts.read_scope(tuple(run["companies"]), coverage_of(settings), run["dataset"],
                               str(run.get("started_at", ""))[:10], settings.db_path)
    result = check_facts((run_dir / "report.md").read_text(encoding="utf-8"), scope)
    (run_dir / "facts.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a report against the facts of the gold question sets.")
    parser.add_argument("run_dir", type=Path)
    result = check_run(parser.parse_args(argv).run_dir)
    print(json.dumps(result["summary"]))
    for fact in result["facts"]:
        if fact["status"] in ("contradicts", "not stated"):
            print(json.dumps(fact, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
