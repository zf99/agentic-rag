"""Expected content of the report's fixed tables, recomputed from the database.

The agents compute every figure with SQL they write themselves, and the checks
that run inside the loop (app/deep/checks.py) establish only that a figure is
in the SQL result it cites. Whether that SQL computed the right thing is
established here, by code the agents never see: every cell of the fixed tables
is computed from the raw columns in plain Python, without the agents' queries
and without a model, and compared with the cell in the report.

A cell is correct when the number shown is a correct rounding of the exact
value at the precision shown (416.2 and 416.16 are both right for
416,161,000,000 / 1e9). A cell the database has no value for must say so
("n/a"). A table of the fixed layout that the report lacks counts all its
cells as missing.

    python -m app.deep.truth runs/<run_id>            # writes runs/<run_id>/truth.json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.deep import market as market_data
from app.deep.prompts import COMPANY_NAMES, Scope

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
NOT_AVAILABLE = re.compile(r"^\s*(?:n/?a|n\.a\.|—|–|-|not (?:reported|available|applicable|disclosed)|null|none)?\s*$", re.I)
CELL_NUMBER = re.compile(r"(?P<open>\()?\s*(?P<sign>[-−–])?\s*\$?\s*(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)")
MAX_LISTED = 60


# ---- the database, read without the agents' SQL ---------------------------------------

@dataclass
class Data:
    income: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    balance: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    cash: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    segments: dict[tuple[str, int], dict[str, float]] = field(default_factory=dict)
    regions: dict[tuple[str, int], dict[str, float]] = field(default_factory=dict)
    prior: dict[tuple[str, int], dict[str, float]] = field(default_factory=dict)

    def years(self, company: str) -> list[int]:
        return sorted(year for ticker, year in self.income if ticker == company)

    def breakdown_years(self, source: dict[tuple[str, int], dict[str, float]], company: str) -> list[int]:
        return sorted(year for ticker, year in source if ticker == company)


def load(db_path: Path) -> Data:
    data = Data()
    with closing(sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

        def statements(table: str) -> dict[tuple[str, int], dict[str, Any]]:
            rows = connection.execute(f"SELECT * FROM {table} WHERE period_type = 'FY'")
            return {(row["company_ticker"], row["fiscal_year"]): dict(row) for row in rows}

        def breakdown(table: str, name: str) -> dict[tuple[str, int], dict[str, float]]:
            out: dict[tuple[str, int], dict[str, float]] = {}
            for row in connection.execute(f"SELECT company_ticker, fiscal_year, {name}, revenue FROM {table} "
                                          f"WHERE period_type = 'FY' ORDER BY id"):
                out.setdefault((row[0], row[1]), {})[row[2]] = row[3]
            return out

        data.income, data.balance = statements("income_statements"), statements("balance_sheets")
        data.cash = statements("cash_flows") if "cash_flows" in tables else {}
        data.segments = breakdown("segment_revenue", "segment_name")
        data.regions = breakdown("geographic_revenue", "region")
        data.prior = breakdown("segment_revenue_prior_basis", "segment_name") if "segment_revenue_prior_basis" in tables else {}
    return data


# ---- expected cells ---------------------------------------------------------------------

@dataclass(frozen=True)
class Cell:
    table: str                       # e.g. "Revenue and growth"
    company: str                     # ticker, or "" for a cross-company table
    row: str                         # normalised row key: "fy2025", a segment name, a metric name
    column: str                      # normalised column key
    accepted: tuple[Any, ...]        # exact values that are right: floats, None (no value), ints or text
    kind: str = "number"             # number | year | text | free (any content is accepted)
    row_label: str = ""              # the row and the column as the prompts name them
    column_label: str = ""


def norm(text: str) -> str:
    text = re.sub(r"\*+|`", "", str(text)).lower().replace("’", "'")
    text = re.sub(r"\(reconciliation item\)|reconciliation item|\(not a (?:business )?segment\)", "", text)
    return re.sub(r"\s+", " ", re.sub(r"[^\w%&'()./+ -]", " ", text)).strip(" :,-")


def _div(a: Any, b: Any, scale: float = 1.0) -> float | None:
    return None if a is None or b in (None, 0) else scale * a / b


def _bn(value: Any) -> float | None:
    return None if value is None else value / 1e9


def _growth(now: Any, before: Any) -> float | None:
    return None if now is None or before in (None, 0) else 100.0 * (now - before) / before


def _gross_margin(row: dict[str, Any]) -> tuple[Any, ...]:
    if row.get("gross_profit") is not None:
        return (_div(row["gross_profit"], row["revenue"], 100.0),)
    derived = None if row.get("cost_of_revenue") is None else _div(row["revenue"] - row["cost_of_revenue"], row["revenue"], 100.0)
    return (None, derived) if derived is not None else (None,)       # "n/a" and the derived margin are both right


def company_cells(scope: Scope, data: Data, company: str) -> list[Cell]:
    cells: list[Cell] = []
    years = data.years(company)

    def add(table: str, row: str, column: str, *accepted: Any, kind: str = "number") -> None:
        cells.append(Cell(table, company, norm(row), norm(column), tuple(accepted), kind, row, column))

    for position, year in enumerate(years):
        income, before = data.income[company, year], data.income.get((company, years[position - 1])) if position else None
        row = f"FY{year}"
        add("Revenue and growth", row, "Revenue (USD bn)", _bn(income["revenue"]))
        add("Revenue and growth", row, "Revenue growth (%)", _growth(income["revenue"], before and before["revenue"]))
        add("Revenue and growth", row, "Operating income (USD bn)", _bn(income["operating_income"]))
        add("Revenue and growth", row, "Net income (USD bn)", _bn(income["net_income"]))
        add("Revenue and growth", row, "Net income growth (%)", _growth(income["net_income"], before and before["net_income"]))
        add("Revenue and growth", row, "Diluted EPS (USD)", income["eps_diluted"])
        add("Profitability", row, "Gross margin (%)", *_gross_margin(income))
        add("Profitability", row, "Operating margin (%)", _div(income["operating_income"], income["revenue"], 100.0))
        add("Profitability", row, "Net margin (%)", _div(income["net_income"], income["revenue"], 100.0))
        add("Profitability", row, "R&D as % of revenue", _div(income["research_and_development"], income["revenue"], 100.0))
        sheet = data.balance.get((company, year))
        if sheet:
            add("Balance sheet", row, "Cash and equivalents (USD bn)", _bn(sheet["cash_and_equivalents"]))
            add("Balance sheet", row, "Total assets (USD bn)", _bn(sheet["total_assets"]))
            add("Balance sheet", row, "Total liabilities (USD bn)", _bn(sheet["total_liabilities"]))
            add("Balance sheet", row, "Stockholders' equity (USD bn)", _bn(sheet["stockholders_equity"]))
            add("Balance sheet", row, "Total debt (USD bn)", _bn(sheet["total_debt"]))
            add("Balance sheet", row, "Current ratio", _div(sheet["total_current_assets"], sheet["total_current_liabilities"]))
            add("Balance sheet", row, "Debt to equity", _div(sheet["total_debt"], sheet["stockholders_equity"]))
        flows = data.cash.get((company, year))
        if flows:
            free = None if flows["operating_cash_flow"] is None or flows["capital_expenditures"] is None else \
                flows["operating_cash_flow"] - flows["capital_expenditures"]
            table = "Cash flow and capital expenditure"
            add(table, row, "Operating cash flow (USD bn)", _bn(flows["operating_cash_flow"]))
            add(table, row, "Capital expenditures (USD bn)", _bn(flows["capital_expenditures"]))
            add(table, row, "Free cash flow (USD bn)", _bn(free))
            add(table, row, "CapEx as % of revenue", _div(flows["capital_expenditures"], income["revenue"], 100.0))
            add(table, row, "FCF margin (%)", _div(free, income["revenue"], 100.0))
            add(table, row, "Share repurchases (USD bn)", _bn(flows["share_repurchases"]))
            add(table, row, "Dividends paid (USD bn)", _bn(flows["dividends_paid"]))

    for table, source, history in (("Revenue by segment", data.segments, "Segment revenue history"),
                                   ("Revenue by region", data.regions, "Regional revenue history")):
        breakdown_years = data.breakdown_years(source, company)
        if len(breakdown_years) >= 2:
            previous, latest = breakdown_years[-2], breakdown_years[-1]
            total = data.income[company, latest]["revenue"]
            for name, value in source[company, latest].items():
                before = source[company, previous].get(name)
                reconciling = "hedging" in name.lower()
                add(table, name, f"FY{previous} (USD bn)", _bn(before))
                add(table, name, f"FY{latest} (USD bn)", _bn(value))
                add(table, name, "Growth (%)", _growth(value, before), kind="free" if reconciling else "number")
                add(table, name, f"Share of FY{latest} revenue (%)", _div(value, total, 100.0),
                    kind="free" if reconciling else "number")
        if scope.history:
            for year in breakdown_years:
                for name, value in source[company, year].items():
                    add(history, name, f"FY{year}", _bn(value))
    for year in data.breakdown_years(data.prior, company):
        for name, value in data.prior[company, year].items():
            add("Segment revenue before the August 2024 change", name, f"FY{year}", _bn(value))
    return cells


def comparison_cells(scope: Scope, data: Data) -> list[Cell]:
    cells: list[Cell] = []

    def add(table: str, row: str, company: str, *accepted: Any, kind: str = "number") -> None:
        cells.append(Cell(table, "", norm(row), norm(company), tuple(accepted), kind, row, company))

    first_year = scope.first_year
    for company in scope.companies:
        years = data.years(company)
        latest, previous = years[-1], years[-2]
        income, before, sheet = data.income[company, latest], data.income[company, previous], data.balance[company, latest]
        table = "Cross-company comparison"
        add(table, "Latest fiscal year", company, latest, kind="year")
        end = str(income["period_end"])                    # the date itself, or (reports before the format was fixed) its month
        add(table, "Fiscal year end", company, end, MONTHS[int(end[5:7]) - 1], kind="text")
        add(table, "Revenue (USD bn)", company, _bn(income["revenue"]))
        add(table, "Revenue growth (%)", company, _growth(income["revenue"], before["revenue"]))
        add(table, "Revenue increase (USD bn)", company, _bn(income["revenue"] - before["revenue"]))
        add(table, "Net income (USD bn)", company, _bn(income["net_income"]))
        add(table, "Gross margin (%)", company, *_gross_margin(income))
        add(table, "Operating margin (%)", company, _div(income["operating_income"], income["revenue"], 100.0))
        add(table, "Net margin (%)", company, _div(income["net_income"], income["revenue"], 100.0))
        add(table, "R&D as % of revenue", company, _div(income["research_and_development"], income["revenue"], 100.0))
        add(table, "Current ratio", company, _div(sheet["total_current_assets"], sheet["total_current_liabilities"]))
        add(table, "Debt to equity", company, _div(sheet["total_debt"], sheet["stockholders_equity"]))
        flows = data.cash.get((company, latest))
        free = flows and flows["operating_cash_flow"] - flows["capital_expenditures"]
        if flows:
            add(table, "Capital expenditures (USD bn)", company, _bn(flows["capital_expenditures"]))
            add(table, "CapEx as % of revenue", company, _div(flows["capital_expenditures"], income["revenue"], 100.0))
            add(table, "Free cash flow (USD bn)", company, _bn(free))
            add(table, "FCF margin (%)", company, _div(free, income["revenue"], 100.0))
        if scope.long_run and (company, first_year) in data.income:
            table, start = f"Change since FY{first_year}", data.income[company, first_year]
            add(table, f"Revenue, FY{first_year} (USD bn)", company, _bn(start["revenue"]))
            add(table, "Revenue, latest fiscal year (USD bn)", company, _bn(income["revenue"]))
            add(table, "Revenue multiple (x)", company, _div(income["revenue"], start["revenue"]))
            add(table, "Net income multiple (x)", company, _div(income["net_income"], start["net_income"]))
            first_flows = data.cash.get((company, first_year))
            if flows and first_flows:
                first_free = first_flows["operating_cash_flow"] - first_flows["capital_expenditures"]
                add(table, f"Capital expenditures, FY{first_year} (USD bn)", company, _bn(first_flows["capital_expenditures"]))
                add(table, "Capital expenditures, latest fiscal year (USD bn)", company, _bn(flows["capital_expenditures"]))
                add(table, "CapEx multiple (x)", company, _div(flows["capital_expenditures"], first_flows["capital_expenditures"]))
                add(table, f"CapEx as % of revenue, FY{first_year}", company,
                    _div(first_flows["capital_expenditures"], start["revenue"], 100.0))
                add(table, "CapEx as % of revenue, latest fiscal year", company,
                    _div(flows["capital_expenditures"], income["revenue"], 100.0))
                add(table, f"Free cash flow, FY{first_year} (USD bn)", company, _bn(first_free))
                add(table, "Free cash flow, latest fiscal year (USD bn)", company, _bn(free))
    return cells


MARKET_TABLES = (market_data.RETURNS_TABLE, market_data.MOVES_TABLE)


def market_cells(scope: Scope, db_path: Path) -> list[Cell]:
    """The two share-price tables, computed from the price rows and the release times (app/deep/market.py)."""
    market, cells = scope.market, []
    returns = market_data.annual_returns(db_path)
    for ticker in market.tickers_for(scope.companies):
        for year in market.years:
            label = market.year_label(year)
            cells.append(Cell(market_data.RETURNS_TABLE, "", norm(ticker), norm(label), (returns.get((ticker, year)),),
                              "number", ticker, label))
    for ticker, row in market_data.release_moves(db_path, scope.companies).items():
        for column, value in row.items():
            cells.append(Cell(market_data.MOVES_TABLE, "", norm(ticker), norm(column), (value,), "number", ticker, column))
    return cells


def expected_cells(scope: Scope, db_path: Path) -> list[Cell]:
    data = load(db_path)
    cells = [cell for company in scope.companies for cell in company_cells(scope, data, company)]
    cells += comparison_cells(scope, data) if scope.multi else []
    return cells + (market_cells(scope, db_path) if scope.market else [])


# ---- the report's tables ----------------------------------------------------------------

def parse_number(cell: str) -> tuple[float, int] | None:
    """(value, decimals shown) of the first number in a table cell, or None when the cell has none."""
    text = re.sub(r"\*+|`|\[[^\]]*\]", "", str(cell)).strip()
    if NOT_AVAILABLE.match(text):
        return None
    match = CELL_NUMBER.search(text)
    if not match:
        return None
    digits = match.group("num").replace(",", "")
    value = float(digits)
    negative = bool(match.group("sign")) or (bool(match.group("open")) and text[match.end():].lstrip().startswith(")"))
    return (-value if negative else value), (len(digits.split(".")[1]) if "." in digits else 0)


def _year_key(text: str) -> str | None:
    match = re.search(r"(?:FY\s?)?((?:19|20)\d\d)", str(text), re.I)
    return f"fy{match.group(1)}" if match else None


def classify(table: dict[str, Any], caption: str, scope: Scope) -> tuple[str, str] | None:
    """(table name, company ticker or "") of a table of the fixed layout, else None."""
    header = [norm(cell) for cell in table["header"]]
    first, rest = (header[0] if header else ""), " | ".join(header[1:])
    company = next((ticker for ticker in scope.companies if f"({ticker})" in table["section"]), "")
    if scope.market and first in ("ticker", "company") and not company:
        if "releases" in rest:
            return market_data.MOVES_TABLE, ""
        return (market_data.RETURNS_TABLE, "") if re.search(r"\b20\d\d\b", rest) else None
    if first == "metric":
        rows = " | ".join(norm(row[0]) for row in table["rows"] if row)
        if "multiple (x)" in rows or "change since" in norm(caption):
            return f"Change since FY{scope.first_year}", ""
        return ("Cross-company comparison", "") if "revenue growth (%)" in rows and "net margin (%)" in rows else None
    if not company:
        return None
    if first == "fiscal year":
        for marker, name in (("operating cash flow", "Cash flow and capital expenditure"), ("total assets", "Balance sheet"),
                             ("gross margin", "Profitability"), ("revenue (usd bn)", "Revenue and growth")):
            if marker in rest:
                return name, company
        return None
    if first in ("segment", "region"):
        latest_against_previous = "share of" in rest
        if first == "region":
            return ("Revenue by region" if latest_against_previous else "Regional revenue history"), company
        if latest_against_previous:
            return "Revenue by segment", company
        prior = "before" in norm(caption) or "prior" in norm(caption) or "earlier composition" in norm(caption)
        return ("Segment revenue before the August 2024 change" if prior else "Segment revenue history"), company
    return None


def report_tables(report: str, scope: Scope) -> dict[tuple[str, str], list[dict[str, dict[str, str]]]]:
    """{(table name, company): [ {row key: {column key: cell text}} , ...]} for the tables of the fixed layout."""
    from app.deep import checks                                   # late: checks imports the prompts as well

    lines = report.splitlines()
    found: dict[tuple[str, str], list[dict[str, dict[str, str]]]] = {}
    for table in checks.tables(report):
        caption = next((lines[i] for i in range(table["line"] - 2, max(-1, table["line"] - 6), -1) if lines[i].strip()), "")
        kind = classify(table, caption, scope)
        if not kind:
            continue
        header = table["header"]
        by_row: dict[str, dict[str, str]] = {}
        for row in table["rows"]:
            if not row:
                continue
            first = norm(header[0])
            key = (_year_key(row[0]) if first == "fiscal year" else None) or norm(row[0])
            if kind[0] in MARKET_TABLES:
                key = _ticker_key(row[0], scope) or key
            by_row[key] = {norm(name): cell for name, cell in zip(header[1:], row[1:])}
        found.setdefault(kind, []).append(by_row)
    return found


def _ticker_key(text: str, scope: Scope) -> str | None:
    """The row of a share-price table: "AAPL", "Apple (AAPL)" and "Apple" are all the row of AAPL."""
    plain = re.sub(r"\*+|`", "", str(text))
    tickers = scope.market.tickers if scope.market else ()
    found = next((ticker for ticker in tickers if re.search(rf"\b{re.escape(ticker)}\b", plain)), None)
    if found is None:
        names = {**COMPANY_NAMES, **market_data.BENCHMARK_NAMES}
        found = next((ticker for ticker in tickers if names.get(ticker, "\0").lower() in plain.lower()), None)
    return norm(found) if found else None


def _lookup(rows: dict[str, dict[str, str]], cell: Cell) -> str | None:
    row = rows.get(cell.row)
    if row is None:                                              # "iPhone" in the database, "iPhone (products)" in the report
        row = next((value for key, value in rows.items() if key.startswith(cell.row) or cell.row.startswith(key)), None)
    if row is None:
        return None
    if cell.column in row:
        return row[cell.column]
    close = [key for key in row if key.startswith(cell.column) or cell.column.startswith(key)]
    plain = [key for key in close if "growth" not in key and "share" not in key and "change" not in key]
    return row[(plain or close)[0]] if close else None                # "fy2024 (usd bn)" before "fy2024 growth (%)"


def judge_cell(cell: Cell, shown: str) -> bool:
    if cell.kind == "free":
        return True
    if cell.kind == "text":
        return any(str(accepted).lower() in shown.lower() for accepted in cell.accepted)
    parsed = parse_number(shown)
    if cell.kind == "year":
        return parsed is not None and int(parsed[0]) in cell.accepted
    if parsed is None:
        return None in cell.accepted
    value, decimals = parsed
    tolerance = 0.5 * 10 ** (-decimals) + 1e-6
    return any(accepted is not None and abs(value - accepted) <= tolerance for accepted in cell.accepted)


def compare(report: str, scope: Scope, db_path: Path) -> dict[str, Any]:
    cells, tables = expected_cells(scope, db_path), report_tables(report, scope)
    per_table: dict[str, dict[str, int]] = {}
    wrong: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for cell in cells:
        label = f"{cell.company}: {cell.table}" if cell.company else cell.table
        count = per_table.setdefault(label, {"expected": 0, "correct": 0, "wrong": 0, "missing": 0})
        count["expected"] += 1
        candidates = tables.get((cell.table, cell.company), [])
        shown = next((text for text in (_lookup(rows, cell) for rows in candidates) if text is not None), None)
        if shown is None:
            count["missing"] += 1
            missing.append({"table": label, "row": cell.row, "column": cell.column,
                            "reason": "table not in the report" if not candidates else "row or column not in the table"})
        elif judge_cell(cell, shown):
            count["correct"] += 1
        else:
            count["wrong"] += 1
            wrong.append({"table": label, "row": cell.row, "column": cell.column, "shown": shown,
                          "expected": [None if a is None else (round(a, 4) if isinstance(a, float) else a)
                                       for a in cell.accepted]})
    total = {key: sum(count[key] for count in per_table.values()) for key in ("expected", "correct", "wrong", "missing")}
    present = total["correct"] + total["wrong"]
    return {
        "summary": {**total, "present": present,
                    "correct_pct_of_present": round(100.0 * total["correct"] / present, 2) if present else None,
                    "correct_pct_of_expected": round(100.0 * total["correct"] / total["expected"], 2) if total["expected"] else None,
                    "tables_expected": len(per_table),
                    "tables_missing": sum(1 for count in per_table.values() if count["missing"] == count["expected"])},
        "per_table": per_table,
        "wrong": wrong[:MAX_LISTED], "wrong_not_shown": max(0, len(wrong) - MAX_LISTED),
        "missing": missing[:MAX_LISTED], "missing_not_shown": max(0, len(missing) - MAX_LISTED),
    }


FIRST_COLUMN = {"Revenue by segment": "Segment", "Segment revenue history": "Segment", "Revenue by region": "Region",
                "Regional revenue history": "Region", "Segment revenue before the August 2024 change": "Segment"}


def layout_problems(report: str, scope: Scope, db_path: Path) -> list[dict[str, Any]]:
    """Tables of the fixed layout that the report lacks or shows in another shape.

    This is the part of this module the agents do get to see (it is in the
    check that runs after every write of the draft): which tables, rows and
    columns must exist. It names cells and never says what a cell must contain.
    """
    tables = report_tables(report, scope)
    grouped: dict[tuple[str, str], list[Cell]] = {}
    for cell in expected_cells(scope, db_path):
        grouped.setdefault((cell.table, cell.company), []).append(cell)
    problems = []
    for (table, company), cells in grouped.items():
        candidates = tables.get((table, company), [])
        absent = [cell for cell in cells if all(_lookup(rows, cell) is None for rows in candidates)]
        if not absent:
            continue
        rows, columns = list(dict.fromkeys(c.row_label for c in cells)), list(dict.fromkeys(c.column_label for c in cells))
        where = f"{company}: {table}" if company else table
        if company:
            first = FIRST_COLUMN.get(table, "Fiscal year")
            shape = f"| {first} | " + " | ".join(columns) + " | Evidence |" + (
                "" if first == "Fiscal year" else "  (rows: " + "; ".join(rows) + ")")
        elif table in MARKET_TABLES:
            shape = "| Ticker | " + " | ".join(columns) + " | Evidence |  (rows: " + "; ".join(rows) + ")"
        else:
            shape = "| Metric | " + " | ".join(scope.companies) + " | Evidence |  (one row per metric: " + "; ".join(rows) + ")"
        if len(absent) == len(cells):
            problems.append({"problem": "a table of the fixed layout is missing or has another shape", "table": where,
                             "expected": shape})
        else:
            lacking = list(dict.fromkeys(f"{c.row_label} / {c.column_label}" for c in absent))
            problems.append({"problem": "a table of the fixed layout lacks rows or columns", "table": where,
                             "missing_cells": len(absent), "missing": lacking[:8], "expected": shape})
    return problems


def shown_cells(report: str, scope: Scope) -> dict[str, str]:
    """Every cell of the fixed-layout tables as {"<company>|<table>|<row>|<column>": text}: for comparing runs.

    Used when the database is not at hand; `fixed_cells` is the same for the cells the layout prescribes."""
    out: dict[str, str] = {}
    for (table, company), versions in report_tables(report, scope).items():
        for rows in versions[:1]:
            for row, columns in rows.items():
                for column, text in columns.items():
                    if column != "evidence":
                        out[f"{company}|{table}|{row}|{column}"] = _display(text)
    return out


def _display(text: str) -> str:
    parsed = parse_number(text)
    return f"{parsed[0]:.{parsed[1]}f}" if parsed else re.sub(r"\*+|\[[^\]]*\]", "", text).strip().lower()


def fixed_cells(report: str, scope: Scope, db_path: Path) -> dict[str, str | None]:
    """What the report shows in each cell the fixed layout prescribes (None: not shown), for comparing runs."""
    tables = report_tables(report, scope)
    out: dict[str, str | None] = {}
    for cell in expected_cells(scope, db_path):
        shown = next((text for text in (_lookup(rows, cell) for rows in tables.get((cell.table, cell.company), []))
                      if text is not None), None)
        out[f"{cell.company or 'all'} | {cell.table} | {cell.row_label} | {cell.column_label}"] = (
            None if shown is None else _display(shown))
    return out


def check_run(run_dir: Path) -> dict[str, Any]:
    from app.deep import prompts

    scope, settings, _ = prompts.scope_of_run(run_dir)
    result = compare((run_dir / "report.md").read_text(encoding="utf-8"), scope, settings.db_path)
    (run_dir / "truth.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare a report's fixed tables with values recomputed from the database.")
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args(argv)
    result = check_run(args.run_dir)
    print(json.dumps({"summary": result["summary"], "per_table": result["per_table"], "wrong": result["wrong"][:20],
                      "missing": result["missing"][:12]}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
