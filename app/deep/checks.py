"""Deterministic checks of a finished report. No model is involved.

    python -m app.deep.checks runs/<run_id>            # writes runs/<run_id>/checks.json

What is checked
1. Figures. Every figure in the report (outside quotations) must be supported
   by the evidence it cites. A figure in a table row belongs to the ids in
   that row; a figure in a sentence belongs to the next id after it on the
   line (or the one before, when none follows). It is `direct` when the cited
   SQL results contain a value that rounds to the figure as displayed
   (also after scaling raw USD to millions or billions, or a fraction to a
   percentage), `derived` when two values of one cited result give it by a
   difference, a ratio, a share, a growth rate or a sum, and otherwise
   `unsupported`. The two values must stand in the same row or in the same
   column of the result: revenue and last year's revenue, or one margin in
   two years. Any two values of a wide result would produce almost any
   number by chance. A figure with no id is `uncited`; one citing an id that
   is not in the log is `unknown_id`.
2. Quotations. Every double-quoted passage of five or more words must be
   verbatim on the page the report cites (app/deep/quotes.py).
3. Evidence. Every cited SQL statement is run again and must return the rows
   stored in the log.
4. Structure. The headings of the report format are present for every
   company, and no sentence gives a rating, a price target or a forecast
   (phrases are listed for a human; the disclaimer itself is ignored).

Also returns the report's tables in a structured form, which the fact checks
and the stability comparison (scripts/report_eval.py) use.

`lint()` is the same set of checks in the compact form the agents get from
the `check_report` tool while they are still writing (app/deep/tools.py).
"""
from __future__ import annotations

import json
import re
import sys
from itertools import combinations
from pathlib import Path
from typing import Any

from app.config import Settings
from app.deep import evidence as ev
from app.deep import truth
from app.deep.prompts import Scope
from app.deep.quotes import MIN_WORDS, QuoteIndex, page_set, split_quote
from app.tools import pdf_tool, sql_tool

ID_GROUP = re.compile(r"\[\s*E\d{3,}(?:\s*(?:,|;|and)?\s*E\d{3,})*\s*\](?:\s*,?\s*\[\s*E\d{3,}(?:\s*(?:,|;|and)?\s*E\d{3,})*\s*\])*")
NUMBER = re.compile(
    r"(?<![\w.])(?P<neg>[-−–]\s?)?(?P<cur>\$)?\s?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?P<pct>\s?%)?(?:\s?(?P<unit>trillion|billion|million|bn|mn|percentage\s+points?|pp|x)\b)?", re.I)
QUOTE = re.compile(r'"([^"\n]{12,}?)"|“([^”\n]{12,}?)”')
CITATION = re.compile(r"\(\s*(AAPL|MSFT|GOOGL)\s+FY\s?(20\d\d)\s+10-K\s*,\s*(?:Item\s+\w+\s*,\s*)?(pp?\.\s*\d[\d\s,–-]*)\)")
MASKS = [                                    # text that looks numeric but is not a figure to check
    re.compile(r'"[^"\n]*"|“[^”\n]*”'),                                   # quotations: checked as text
    re.compile(r"\([^()\n]*10-K[^()\n]*\)"),                              # filing citations
    ID_GROUP,
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),                                 # dates
    re.compile(r"\bFY\s?\d{4}(?:\s?[–-]\s?(?:FY\s?)?\d{2,4})?\b", re.I),  # fiscal years and ranges
    re.compile(r"\b(?:19|20)\d\d\b"),                                     # calendar years
    re.compile(r"\b10-K\b|\bItems?\s+\d+[A-C]?\b|\bpp?\.\s*\d+(?:\s?[–-]\s?\d+)?", re.I),
    re.compile(r"\b(?:Microsoft|Office|Dynamics|M)\s?365\b|\bWindows\s\d+\b|\biPhone\s\d+\b|\bQ[1-4]\b", re.I),
    re.compile(r"^\s*(?:[-*]\s+)?\d+[.)]\s"),                             # list numbering
    re.compile(r"\b100\s?[x×*]\s?(?=\()"),                                 # "100 x (a / b - 1)": the factor of a formula
]
SCALES = (("as is", 1.0), ("in billions", 1e-9), ("in millions", 1e-6), ("in thousands", 1e-3), ("as a percentage", 100.0))
SMALL_BARE_INTEGER = 100                     # "3 segments", "8 searches": not financial figures
MAX_DERIVATION_VALUES = 120
MAX_DERIVATION_PAIRS = 20_000
ADVICE = re.compile(r"\b(buy|sell|hold|outperform|underperform|overweight|underweight|price target|undervalued|"
                    r"overvalued|we recommend|recommendation|we expect|is expected to reach|will reach|forecast)\b", re.I)
DISCLAIMER = re.compile(r"\bno (?:rating|price target|forecast|buy)|not investment advice|does not (?:give|provide|constitute)", re.I)
COMPANY_SECTIONS = ("Growth and mix", "Profitability", "Balance sheet", "Management on AI and investment",
                    "Year-over-year changes")
TOP_SECTIONS = ("Summary", "Cross-company comparison", "Risks and limitations", "Data cutoff and sources")
PRICES_SECTION = "Share prices and earnings releases"          # only when the data in scope has share prices


# ---- parsing ---------------------------------------------------------------------

def mask(line: str) -> str:
    """The line with everything that is not a figure blanked out, positions kept."""
    for pattern in MASKS:
        line = pattern.sub(lambda m: " " * len(m.group(0)), line)
    return line


def id_groups(line: str) -> list[tuple[int, list[str]]]:
    return [(m.start(), ev.cited_ids(m.group(0))) for m in ID_GROUP.finditer(line)]


def figures(line: str) -> list[dict[str, Any]]:
    """Figures on one line: value as displayed, decimals shown, and the ids it belongs to."""
    groups = id_groups(line)
    is_row = line.lstrip().startswith("|")
    row_ids = [identifier for _, ids in groups for identifier in ids]
    found = []
    for match in NUMBER.finditer(mask(line)):
        text = match.group("num")
        value = float(text.replace(",", ""))
        decimals = len(text.split(".")[1]) if "." in text else 0
        marked = bool(match.group("cur") or match.group("pct") or match.group("unit"))
        if not marked and decimals == 0 and value < SMALL_BARE_INTEGER:
            continue
        if is_row:
            cited = row_ids
        else:
            after = [ids for start, ids in groups if start >= match.end()]
            before = [ids for start, ids in groups if start < match.start()]
            cited = after[0] if after else (before[-1] if before else [])
        found.append({"text": match.group(0).strip(), "value": value, "decimals": decimals,
                      "percent": bool(match.group("pct")), "unit": (match.group("unit") or "").lower(),
                      "cited": list(dict.fromkeys(cited))})
    return found


def tables(report: str) -> list[dict[str, Any]]:
    """Markdown tables with the headings they stand under."""
    out: list[dict[str, Any]] = []
    section = subsection = ""
    current: dict[str, Any] | None = None
    for number, line in enumerate(report.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("## "):
            section, subsection = stripped[3:].strip(), ""
        elif stripped.startswith("### "):
            subsection = stripped[4:].strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if current is None:
                current = {"section": section, "subsection": subsection, "line": number, "header": cells, "rows": []}
                out.append(current)
            elif not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
                current["rows"].append(cells)
        else:
            current = None
    return out


# ---- figures ---------------------------------------------------------------------

def numeric_values(record: dict[str, Any]) -> list[float]:
    values = []
    for row in (record.get("result") or {}).get("rows") or []:
        for cell in row:
            if isinstance(cell, bool):
                continue
            if isinstance(cell, (int, float)):
                values.append(float(cell))
            elif isinstance(cell, str) and re.fullmatch(r"-?\d+(?:\.\d+)?", cell.strip()):
                values.append(float(cell))
    return values


def _number(cell: Any) -> float | None:
    if isinstance(cell, bool):
        return None
    if isinstance(cell, (int, float)):
        return float(cell)
    if isinstance(cell, str) and re.fullmatch(r"-?\d+(?:\.\d+)?", cell.strip()):
        return float(cell)
    return None


def value_pairs(record: dict[str, Any]) -> list[tuple[float, float]]:
    """Pairs of values of one SQL result that share a row or a column."""
    rows = [[_number(cell) for cell in row] for row in (record.get("result") or {}).get("rows") or []]
    lines = rows + [list(column) for column in zip(*rows)] if rows and len({len(r) for r in rows}) == 1 else rows
    pairs: list[tuple[float, float]] = []
    for line in lines:
        values = [v for v in line if v is not None]
        pairs += list(combinations(values, 2))
        if len(pairs) > MAX_DERIVATION_PAIRS:
            break
    return list(dict.fromkeys(pairs))[:MAX_DERIVATION_PAIRS]


def _close(candidate: float, figure: dict[str, Any]) -> bool:
    return abs(abs(candidate) - figure["value"]) <= 0.5 * 10 ** -figure["decimals"] + 1e-9


def match_figure(figure: dict[str, Any], values: list[float],
                 pairs: list[tuple[float, float]] | None = None) -> tuple[str, str] | None:
    """('direct' | 'derived', how) when the cited values support the figure.

    `pairs` are the value pairs a derivation may use (`value_pairs`); without
    them every pair of `values` is tried, which suits a handful of values.
    """
    for label, factor in SCALES:
        for value in values:
            if _close(value * factor, figure):
                return "direct", f"{value:g} {label}"
    if pairs is None:
        pairs = list(combinations(list(dict.fromkeys(values))[:MAX_DERIVATION_VALUES], 2))
    for a, b in pairs:
        for x, y in ((a, b), (b, a)):
            candidates = [("difference", x - y), ("sum", x + y)]
            if y:
                candidates += [("ratio", x / y), ("share in percent", 100.0 * x / y), ("growth in percent", 100.0 * (x - y) / y)]
            for label, candidate in candidates:
                for scale_label, factor in SCALES[:3]:
                    if _close(candidate * factor, figure):
                        return "derived", f"{label} of {x:g} and {y:g} {scale_label}"
    return None


def check_figures(report: str, records: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for number, line in enumerate(report.splitlines(), 1):
        if line.lstrip().startswith(("#", ">", "```")):
            continue
        for figure in figures(line):
            entry = {"line": number, "figure": figure["text"], "cited": figure["cited"]}
            known = [records[i] for i in figure["cited"] if i in records]
            if not figure["cited"]:
                entry["status"] = "uncited"
            elif not known:
                entry["status"] = "unknown_id"
            else:
                found = supported_by(figure, known)
                entry["status"], entry["how"] = found if found else ("unsupported", None)
            results.append(entry)
    return results


def evidence_text(record: dict[str, Any]) -> str:
    """The filing text a non-SQL record stands for: the excerpts of a search, or a verified quotation."""
    if record["tool"] == "verify_quote":
        return str(record["args"].get("quote") or "") if (record.get("result") or {}).get("verified") else ""
    return json.dumps(record.get("result"), ensure_ascii=False)


def supported_by(figure: dict[str, Any], known: list[dict[str, Any]]) -> tuple[str, str] | None:
    """How the cited records support a figure: a SQL value, a derivation, or the filing text itself."""
    values = [v for record in known if record["tool"] == "run_sql" for v in numeric_values(record)]
    pairs = [pair for record in known if record["tool"] == "run_sql" for pair in value_pairs(record)]
    found = match_figure(figure, values, pairs) if values else None
    if found is None:
        digits = NUMBER.search(figure["text"]).group("num")
        texts = " ".join(evidence_text(record) for record in known if record["tool"] != "run_sql")
        if texts and (digits in texts or digits.replace(",", "") in texts.replace(",", "")):
            found = ("direct", "stated in the cited filing text")
    return found


# ---- quotations ------------------------------------------------------------------

def check_quotes(report: str, index: QuoteIndex, records: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for number, line in enumerate(report.splitlines(), 1):
        citations = [(m.start(), m.group(1), int(m.group(2)), page_set(m.group(3))) for m in CITATION.finditer(line)]
        for match in QUOTE.finditer(line):
            quote = match.group(1) or match.group(2)
            if not split_quote(quote):
                continue                                   # shorter than MIN_WORDS: a term, not a quotation
            entry: dict[str, Any] = {"line": number, "quote": quote[:160]}
            after = [c for c in citations if c[0] >= match.end()]
            cite = after[0] if after else (citations[-1] if citations else None)
            if cite is None:
                entry["status"] = "uncited"
                results.append(entry)
                continue
            _, company, year, pages = cite
            entry.update(company=company, fiscal_year=year, pages=sorted(pages))
            verdicts = [index.verify(company, year, page, quote) for page in sorted(pages)]
            if any(v.verified for v in verdicts):
                entry["status"] = "verbatim_on_page"
            elif verdicts and verdicts[0].status == "other_page":
                entry["status"], entry["found_on"] = "other_page", verdicts[0].pages_found
            else:
                entry["status"] = verdicts[0].status if verdicts else "uncited"
            tail = ID_GROUP.match(line, cite[0] + len(CITATION.match(line, cite[0]).group(0)) if CITATION.match(line, cite[0]) else 0)
            near = ID_GROUP.search(line, match.end())
            ids = ev.cited_ids((tail or near).group(0)) if (tail or near) else []
            entry["evidence"] = ids
            entry["evidence_verified"] = any(
                records.get(i, {}).get("tool") == "verify_quote" and records[i]["result"].get("verified") for i in ids)
            results.append(entry)
    return results


# ---- evidence and structure --------------------------------------------------------

def rerun_sql(cited: list[str], records: dict[str, dict[str, Any]], db_path: Path) -> list[dict[str, Any]]:
    mismatches = []
    for identifier in cited:
        record = records.get(identifier)
        if not record or record["tool"] != "run_sql" or not record.get("ok"):
            continue
        again = sql_tool.run_sql(record["args"]["sql"], db_path)
        stored = record["result"].get("rows")
        if again.error or json.loads(json.dumps(again.rows, default=str)) != stored:
            mismatches.append({"id": identifier, "error": again.error})
    return mismatches


def check_structure(report: str, scope: Scope) -> dict[str, Any]:
    headings = [line.strip().lstrip("#").strip().lower() for line in report.splitlines() if line.lstrip().startswith("#")]
    wanted_top = [name for name in TOP_SECTIONS if name != "Cross-company comparison" or len(scope.companies) > 1]
    if scope.market:
        wanted_top.insert(wanted_top.index("Risks and limitations"), PRICES_SECTION)
    missing = [name for name in wanted_top if not any(h.startswith(name.lower()) for h in headings)]
    lines = report.splitlines()
    for company in scope.companies:
        start = next((i for i, line in enumerate(lines) if line.startswith("## ") and f"({company})" in line), None)
        if start is None:
            missing.append(f"{company}: company section")
            continue
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        block = [line.strip().lstrip("#").strip().lower() for line in lines[start:end] if line.startswith("###")]
        wanted = COMPANY_SECTIONS + (("Cash flow and capital expenditure",) if scope.has_cash_flows else ())
        missing += [f"{company}: {name}" for name in wanted if not any(h.startswith(name.lower()) for h in block)]
    advice = []
    for number, line in enumerate(lines, 1):
        if DISCLAIMER.search(line):
            continue
        for match in ADVICE.finditer(mask(line)):
            advice.append({"line": number, "phrase": match.group(0), "context": line.strip()[:160]})
    return {"missing_sections": missing, "advice_phrases": advice}


# ---- entry points ------------------------------------------------------------------

def check_report(report: str, records: list[dict[str, Any]], index: QuoteIndex, db_path: Path, scope: Scope) -> dict[str, Any]:
    by_id = ev.by_id(records)
    figure_results = check_figures(report, by_id)
    quote_results = check_quotes(report, index, by_id)
    cited = ev.cited_ids(report)
    structure = check_structure(report, scope)
    structure["layout"] = truth.layout_problems(report, scope, db_path)
    mismatches = rerun_sql(cited, by_id, db_path)

    def count(items: list[dict[str, Any]], status: str) -> int:
        return sum(item["status"] == status for item in items)

    supported = count(figure_results, "direct") + count(figure_results, "derived")
    summary = {
        "figures": len(figure_results), "figures_direct": count(figure_results, "direct"),
        "figures_derived": count(figure_results, "derived"), "figures_unsupported": count(figure_results, "unsupported"),
        "figures_uncited": count(figure_results, "uncited"), "figures_unknown_id": count(figure_results, "unknown_id"),
        "figures_supported_pct": round(100.0 * supported / len(figure_results), 1) if figure_results else None,
        "quotes": len(quote_results), "quotes_verbatim_on_page": count(quote_results, "verbatim_on_page"),
        "quotes_other_page": count(quote_results, "other_page"), "quotes_not_verbatim": count(quote_results, "not_verbatim"),
        "quotes_uncited": count(quote_results, "uncited"),
        "quotes_with_verified_evidence": sum(bool(q.get("evidence_verified")) for q in quote_results),
        "evidence_ids_cited": len(cited), "evidence_ids_unknown": sum(i not in by_id for i in cited),
        "evidence_records": len(records), "sql_rerun_mismatches": len(mismatches),
        "missing_sections": len(structure["missing_sections"]), "advice_phrases": len(structure["advice_phrases"]),
        "layout_problems": len(structure["layout"]),
        "incomplete_banner": report.lstrip().startswith("> **INCOMPLETE REPORT.**"),
    }
    return {"summary": summary,
            "figure_problems": [f for f in figure_results if f["status"] not in ("direct",)],
            "quote_problems": [q for q in quote_results if q["status"] != "verbatim_on_page"],
            "sql_rerun_mismatches": mismatches, "structure": structure,
            "figures": figure_results, "quotes": quote_results, "tables": tables(report)}


LINT_LIMIT = 40
LINT_NOTES = {
    "unsupported": "the cited evidence neither contains this figure nor produces it from two of its values",
    "uncited": "no evidence id after this figure",
    "unknown_id": "the cited evidence id is not in the evidence log",
    "other_page": "the quotation is verbatim in the filing, but not on the cited page",
    "not_verbatim": "the quotation is not verbatim in the cited filing",
    "no_filing": "the cited filing is not in the corpus",
    "too_short": "the quotation is too short to check",
    "quote_uncited": "no (TICKER FYyyyy 10-K, p. N) citation after this quotation",
    "quote_unverified_id": "the id after this quotation is not a verify_quote call that returned verified",
}


def lint(report: str, records: list[dict[str, Any]], index: QuoteIndex, db_path: Path, scope: Scope,
         limit: int = LINT_LIMIT) -> dict[str, Any]:
    """The checks as a short list of problems, for the agent that is writing or checking the report.

    For a figure its cited evidence does not support, `also_in` names SQL
    results that do contain the value, since the common cause is a correct
    figure with the wrong id after it. Ids cited on the same line come first
    and alone when there are any, then ids cited elsewhere in the report,
    then the rest of the log: the same number often occurs somewhere else
    for a different metric.
    """
    result = check_report(report, records, index, db_path, scope)
    by_id = ev.by_id(records)
    lines = report.splitlines()
    cited = ev.cited_ids(report)
    sql_ids = [i for i in cited if by_id.get(i, {}).get("tool") == "run_sql"]          # cited results first,
    sql_ids += [r["id"] for r in records if r["tool"] == "run_sql" and r.get("ok") and r["id"] not in cited]   # then the rest
    problems: list[dict[str, Any]] = []
    for item in result["figures"]:
        if item["status"] in ("direct", "derived"):
            continue
        problem = {"line": item["line"], "problem": LINT_NOTES[item["status"]], "figure": item["figure"],
                   "cited": item["cited"], "text": _excerpt(lines[item["line"] - 1], item["figure"])}
        if item["status"] == "unsupported":
            figure = next((f for f in figures(lines[item["line"] - 1]) if f["text"] == item["figure"]), None)
            holders = [i for i in sql_ids if i not in item["cited"] and figure
                       and (match_figure(figure, numeric_values(by_id[i])) or ("", ""))[0] == "direct"]
            same_line = [i for i in holders if i in ev.cited_ids(lines[item["line"] - 1])]
            if holders:
                problem["also_in"] = (same_line or holders)[:3]
        problems.append(problem)
    for item in result["quotes"]:
        if item["status"] != "verbatim_on_page":
            kind = "quote_uncited" if item["status"] == "uncited" else item["status"]
            problem = {"line": item["line"], "problem": LINT_NOTES[kind], "quote": item["quote"][:120]}
            if item.get("found_on"):
                problem["found_on_pages"] = item["found_on"]
            problems.append(problem)
        elif not item.get("evidence_verified"):
            problems.append({"line": item["line"], "problem": LINT_NOTES["quote_unverified_id"],
                             "quote": item["quote"][:120], "cited": item.get("evidence", [])})
    problems += [{"problem": "this cited SQL no longer returns the logged rows", "id": m["id"]}
                 for m in result["sql_rerun_mismatches"]]
    problems += [{"problem": "required heading is missing", "heading": name} for name in result["structure"]["missing_sections"]]
    problems += result["structure"]["layout"]
    problems += [{"line": a["line"], "problem": "reads like a rating, a price target or a forecast",
                  "phrase": a["phrase"], "text": a["context"]} for a in result["structure"]["advice_phrases"]]
    summary = result["summary"]
    return {"result": "CLEAN" if not problems else f"{len(problems)} PROBLEMS",
            "checked": {"figures": summary["figures"], "figures_supported": summary["figures_direct"] + summary["figures_derived"],
                        "quotations": summary["quotes"], "quotations_verbatim_on_page": summary["quotes_verbatim_on_page"],
                        "evidence_ids_cited": summary["evidence_ids_cited"]},
            "problems": problems[:limit], "problems_not_shown": max(0, len(problems) - limit)}


def _excerpt(line: str, needle: str, width: int = 90) -> str:
    position = max(line.find(needle), 0)
    start, end = max(0, position - width), min(len(line), position + len(needle) + width)
    return ("..." if start else "") + line[start:end].strip() + ("..." if end < len(line) else "")


def check_run(run_dir: Path, settings: Settings, scope: Scope) -> dict[str, Any]:
    """Check runs/<run_id>/report.md against its evidence log; writes checks.json and returns it."""
    run_dir = Path(run_dir)
    report = (run_dir / "report.md").read_text(encoding="utf-8")
    records = ev.load(run_dir / ev.EVIDENCE_FILE)
    index = QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)
    result = check_report(report, records, index, settings.db_path, scope)
    (run_dir / "checks.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    from app.deep.prompts import scope_of_run

    paths = argv if argv is not None else sys.argv[1:]
    if not paths:
        print(__doc__)
        return 1
    for path in paths:
        scope, settings, _ = scope_of_run(Path(path))
        result = check_run(Path(path), settings, scope)
        print(path, json.dumps(result["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
