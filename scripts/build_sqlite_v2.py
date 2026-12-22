"""Build data/v2/financials.db from the tracked XBRL extracts and the curated data.

No network access: the inputs are data/v2/xbrl_extract/*.json (see
xbrl_extract.py), scripts/curated_v2.py and the 10-K PDFs in data/v2/pdfs, which
are read page by page to check the numbers.

Compared with v1 (scripts/build_sqlite.py, data/financials.db):

- same tables and columns for companies, income_statements and balance_sheets,
  FY2019 to the latest fiscal year on file, selected by the same rule (per field
  and period: the first concept of the list that has a 10-K fact, then the
  latest filed);
- segment_revenue and geographic_revenue gain source_file and source_page;
- new: cash_flows, the free_cash_flow view, segment_revenue_prior_basis and
  three provenance tables:
    data_sources      per table, company and field: the XBRL tag, the filing's
                      line label and what the column means for that company
    value_provenance  per value: where it comes from (a fact, a formula over
                      facts, a filing page) and whether a filing page confirms it
    verified_values   per value and filing page: the figure as printed there and
                      whether it equals the database value

The build fails when a filing prints a figure that differs from the database
and the difference is not listed in curated_v2.KNOWN_DIFFERENCES.

    python scripts/build_sqlite_v2.py
"""
from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

import curated_v2 as curated
import filing_pages
from build_sqlite import (
    BALANCE_CONCEPTS,
    COMPANIES,
    INCOME_CONCEPTS,
    extract_annual_income,
    extract_balance_sheet,
    get_concept_values,
    is_annual_period,
)
from xbrl_extract import load_extract

PROJECT_ROOT = Path(__file__).resolve().parent.parent
V1_DB_PATH = PROJECT_ROOT / "data" / "financials.db"
MILLION = 1_000_000
PER_SHARE_FIELDS = ("eps_basic", "eps_diluted")

INCOME_COLUMNS = ("revenue", "cost_of_revenue", "gross_profit", "research_and_development",
                  "total_operating_expenses", "operating_income", "net_income", "eps_basic", "eps_diluted")
BALANCE_COLUMNS = ("total_assets", "total_liabilities", "stockholders_equity", "cash_and_equivalents",
                   "total_debt", "short_term_debt", "accounts_receivable", "total_current_assets",
                   "total_current_liabilities")
STATEMENT_TABLES = {
    "income_statements": INCOME_COLUMNS,
    "balance_sheets": BALANCE_COLUMNS,
    "cash_flows": curated.CASH_FLOW_FIELDS,
}
REVENUE_TABLE_ROWS = {
    "segment_revenue": curated.SEGMENT_REVENUE,
    "geographic_revenue": curated.GEOGRAPHIC_REVENUE,
    "segment_revenue_prior_basis": curated.SEGMENT_REVENUE_PRIOR_BASIS,
}

SCHEMA = """
CREATE TABLE companies (
    ticker TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    cik TEXT NOT NULL,
    sic TEXT,
    sector TEXT,
    fiscal_year_end TEXT
);

CREATE TABLE income_statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    revenue BIGINT,
    cost_of_revenue BIGINT,
    gross_profit BIGINT,
    research_and_development BIGINT,
    total_operating_expenses BIGINT,
    operating_income BIGINT,
    net_income BIGINT,
    eps_basic REAL,
    eps_diluted REAL,
    UNIQUE(company_ticker, period_end, period_type)
);

CREATE TABLE balance_sheets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    total_assets BIGINT,
    total_liabilities BIGINT,
    stockholders_equity BIGINT,
    cash_and_equivalents BIGINT,
    total_debt BIGINT,
    short_term_debt BIGINT,
    accounts_receivable BIGINT,
    total_current_assets BIGINT,
    total_current_liabilities BIGINT,
    UNIQUE(company_ticker, period_end, period_type)
);

CREATE TABLE cash_flows (
    /* Raw USD. Cash paid is stored as a positive number: capital_expenditures, share_repurchases, dividends_paid. */
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    operating_cash_flow BIGINT,
    capital_expenditures BIGINT,
    depreciation_amortization BIGINT,
    share_repurchases BIGINT,
    dividends_paid BIGINT,
    UNIQUE(company_ticker, period_end, period_type)
);

CREATE VIEW free_cash_flow AS
/* operating cash flow minus capital expenditures, raw USD */
SELECT company_ticker,
       fiscal_year,
       period_end,
       operating_cash_flow,
       capital_expenditures,
       operating_cash_flow - capital_expenditures AS free_cash_flow
FROM cash_flows;

CREATE TABLE segment_revenue (
    /* MSFT rows are on the current segment composition only, FY2023 on; its earlier years are in segment_revenue_prior_basis. */
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    segment_name TEXT NOT NULL,
    revenue BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_page INTEGER NOT NULL,
    UNIQUE(company_ticker, period_end, period_type, segment_name)
);

CREATE TABLE geographic_revenue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    region TEXT NOT NULL,
    revenue BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_page INTEGER NOT NULL,
    UNIQUE(company_ticker, period_end, period_type, region)
);

CREATE TABLE segment_revenue_prior_basis (
    /* Microsoft's segments as reported before its August 2024 change (FY2021-FY2024). A different composition from segment_revenue: never put the two in one trend. */
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    segment_name TEXT NOT NULL,
    revenue BIGINT NOT NULL,
    source_file TEXT NOT NULL,
    source_page INTEGER NOT NULL,
    basis_note TEXT NOT NULL,
    UNIQUE(company_ticker, period_end, period_type, segment_name)
);

CREATE TABLE data_sources (
    /* Per table, company and field: the XBRL tag, the line label in the 10-K, and what the column means for that company. */
    table_name TEXT NOT NULL,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    field TEXT NOT NULL,
    xbrl_tag TEXT,
    filing_label TEXT,
    note TEXT,
    PRIMARY KEY (table_name, company_ticker, field)
);

CREATE TABLE value_provenance (
    /* One row per value of income_statements, balance_sheets and cash_flows.
       origin: xbrl | xbrl-derived | filing | filing-statement | none (the value is NULL).
       pdf_check: verified (a 10-K page of the corpus prints the value) | xbrl-only (no 10-K of the corpus prints that year) | not-applicable (NULL value). */
    table_name TEXT NOT NULL,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    field TEXT NOT NULL,
    value NUMERIC,
    origin TEXT NOT NULL,
    xbrl_tag TEXT,
    accession TEXT,
    filed TEXT,
    pdf_check TEXT NOT NULL,
    note TEXT,
    PRIMARY KEY (table_name, company_ticker, fiscal_year, field)
);

CREATE TABLE verified_values (
    /* One row per value and 10-K page that prints it. For the revenue tables, field is the segment or region name.
       matches = 0: that filing prints a different figure (see note). */
    table_name TEXT NOT NULL,
    company_ticker TEXT NOT NULL REFERENCES companies(ticker),
    fiscal_year INTEGER NOT NULL,
    field TEXT NOT NULL,
    value NUMERIC,
    source_file TEXT NOT NULL,
    source_page INTEGER NOT NULL,
    printed_label TEXT NOT NULL,
    printed_value TEXT NOT NULL,
    matches INTEGER NOT NULL,
    note TEXT,
    PRIMARY KEY (table_name, company_ticker, fiscal_year, field, source_file, source_page, printed_label)
);
"""


# ---- selection from the XBRL extracts ---------------------------------------------

def select_facts(usgaap: dict, concepts: list[str], years: set[int], *, duration: bool) -> dict[str, dict]:
    """period_end -> the chosen fact, by the rule of build_sqlite.py.

    Among 10-K facts for the period, the concept listed first wins, then the
    latest filing date. Flows need a 350-380 day period; balances need fp == "FY".
    """
    chosen: dict[str, dict] = {}
    for fact in get_concept_values(usgaap, concepts):
        if duration:
            if "start" not in fact or not is_annual_period(fact.get("start"), fact.get("end")):
                continue
        elif fact.get("fp") != "FY":
            continue
        period_end = fact.get("end")
        if fact.get("val") is None or not period_end or int(period_end[:4]) not in years:
            continue
        current = chosen.get(period_end)
        filed = fact.get("filed", "")
        if (
            current is None
            or fact["_priority"] < current["_priority"]
            or (fact["_priority"] == current["_priority"] and filed > current["filed"])
        ):
            chosen[period_end] = fact
    return chosen


def other_filed_values(usgaap: dict, fact: dict) -> list[tuple[object, str]]:
    """(value, filing date) pairs that other 10-K filings reported for the same concept and period."""
    seen: dict[object, str] = {}
    for other in get_concept_values(usgaap, [fact["_concept"]]):
        if other.get("end") != fact.get("end") or other.get("start") != fact.get("start"):
            continue
        if other.get("val") is None or other["val"] == fact["val"]:
            continue
        filed = other.get("filed", "")
        if other["val"] not in seen or filed < seen[other["val"]]:
            seen[other["val"]] = filed
    return sorted(seen.items(), key=lambda item: item[1])


def show(value, field: str) -> str:
    """A database value as the filings print it: millions with separators, or a per-share figure."""
    if value is None:
        return "NULL"
    if field in PER_SHARE_FIELDS:
        return f"{value:.2f}"
    return filing_pages.format_millions(int(value))


def fact_cell(usgaap: dict, fact: dict, field: str) -> dict:
    note = None
    others = other_filed_values(usgaap, fact)
    if others:
        listed = ", ".join(f"{show(value, field)} (10-K filed {filed})" for value, filed in others)
        note = f"Latest filed value. Reported differently before: {listed}."
    return {
        "value": fact["val"],
        "origin": "xbrl",
        "xbrl_tag": fact["_concept"],
        "accession": fact.get("accn"),
        "filed": fact.get("filed"),
        "note": note,
    }


def empty_cell(note: str | None = None) -> dict:
    return {"value": None, "origin": "none", "xbrl_tag": None, "accession": None, "filed": None, "note": note}


def assert_v1_rule(ticker: str, usgaap: dict, years: set[int], cells: dict, periods: dict[int, dict]) -> None:
    """The selection above must give what build_sqlite.py's own functions give for the same facts."""
    end_to_year = {period["end"]: year for year, period in periods.items()}
    for table, entries in (
        ("income_statements", extract_annual_income(usgaap=usgaap, target_period_end_years=years)),
        ("balance_sheets", extract_balance_sheet(usgaap=usgaap, target_period_end_years=years)),
    ):
        for entry in entries:
            year = end_to_year.get(entry["period_end"])
            if year is None:
                raise RuntimeError(f"{ticker}: {entry['field']} has a 10-K fact for {entry['period_end']}, "
                                   "which is not a fiscal year end of the income statement")
            cell = cells[(table, ticker, year, entry["field"])]
            if cell["value"] != entry["value"] or cell["xbrl_tag"] != entry["concept"]:
                raise RuntimeError(f"{ticker} {table}.{entry['field']} FY{year}: selection differs from the v1 rule")


def company_cells(ticker: str, usgaap: dict) -> tuple[dict[int, dict], dict]:
    """(fiscal periods, cells) for one company, straight from the extract by the v1 rule.

    periods: fiscal_year -> {"start", "end"}, defined by the revenue facts.
    cells:   (table, ticker, fiscal_year, field) -> cell.
    """
    years = set(range(curated.FIRST_FISCAL_YEAR, curated.LAST_FISCAL_YEAR[ticker] + 1))
    revenue = select_facts(usgaap, INCOME_CONCEPTS["revenue"], years, duration=True)
    periods = {int(end[:4]): {"start": fact["start"], "end": end} for end, fact in sorted(revenue.items())}
    if set(periods) != years:
        raise RuntimeError(f"{ticker}: revenue facts cover fiscal years {sorted(periods)}, expected {sorted(years)}")
    end_to_year = {period["end"]: year for year, period in periods.items()}

    cells: dict = {}
    concept_lists = {
        "income_statements": (INCOME_CONCEPTS, True),
        "balance_sheets": (BALANCE_CONCEPTS, False),
        "cash_flows": (curated.CASH_FLOW_CONCEPTS[ticker], True),
    }
    for table, (concepts_by_field, duration) in concept_lists.items():
        for field in STATEMENT_TABLES[table]:
            chosen = select_facts(usgaap, concepts_by_field[field], years, duration=duration)
            stray = sorted(set(chosen) - set(end_to_year))
            if stray:
                raise RuntimeError(f"{ticker} {table}.{field}: facts for {stray}, which are not fiscal year ends")
            for year, period in periods.items():
                fact = chosen.get(period["end"])
                if fact is None:
                    cells[(table, ticker, year, field)] = empty_cell()
                    continue
                if duration and fact["start"] != period["start"]:
                    raise RuntimeError(f"{ticker} {table}.{field} FY{year}: period starts {fact['start']}, "
                                       f"the income statement's starts {period['start']}")
                cells[(table, ticker, year, field)] = fact_cell(usgaap, fact, field)
    assert_v1_rule(ticker, usgaap, years, cells, periods)
    return periods, cells


# ---- documented departures from the plain rule -----------------------------------

def formula_text(terms: tuple) -> str:
    text = ""
    for index, (sign, concept) in enumerate(terms):
        text += concept if index == 0 and sign == "+" else f" {sign} {concept}"
    return text.strip()


def evaluate_formula(usgaap: dict, terms: tuple, period: dict, duration: bool) -> tuple[int, list[dict]] | None:
    """Sum of the signed terms, each the latest filed fact for the period; None if a term has no fact."""
    total, facts = 0, []
    for sign, concept in terms:
        fact = select_facts(usgaap, [concept], {int(period["end"][:4])}, duration=duration).get(period["end"])
        if fact is None:
            return None
        total += fact["val"] if sign == "+" else -fact["val"]
        facts.append(fact)
    return total, facts


def apply_derived_values(ticker: str, usgaap: dict, periods: dict, cells: dict) -> None:
    for spec in curated.DERIVED_VALUES:
        if spec["ticker"] != ticker:
            continue
        table, field = spec["table"], spec["field"]
        duration = table != "balance_sheets"
        formula = formula_text(spec["terms"])
        for year in spec["identity_years"]:
            result = evaluate_formula(usgaap, spec["terms"], periods[year], duration)
            tagged = cells[(table, ticker, year, field)]["value"]
            if result is None or result[0] != tagged:
                raise RuntimeError(f"{ticker} {table}.{field} FY{year}: {formula} gives "
                                   f"{None if result is None else result[0]}, the tagged value is {tagged}")
        for year in spec["fiscal_years"]:
            key = (table, ticker, year, field)
            replaced = cells[key]
            if replaced["xbrl_tag"] != spec["replaces"]:
                raise RuntimeError(f"{ticker} {table}.{field} FY{year}: expected the plain rule to give "
                                   f"{spec['replaces']}, it gives {replaced['xbrl_tag']}; review DERIVED_VALUES")
            result = evaluate_formula(usgaap, spec["terms"], periods[year], duration)
            if result is None:
                raise RuntimeError(f"{ticker} {table}.{field} FY{year}: a term of {formula} has no fact")
            total, facts = result
            note = spec["reason"]
            if replaced["value"] is not None:
                note += f" The plain rule would store {spec['replaces']} = {show(replaced['value'], field)}."
            cells[key] = {
                "value": total,
                "origin": "xbrl-derived",
                "xbrl_tag": formula,
                "accession": "; ".join(sorted({fact.get("accn", "") for fact in facts})),
                "filed": max(fact.get("filed", "") for fact in facts),
                "note": note,
            }


def apply_suppressed_values(ticker: str, cells: dict) -> None:
    for spec in curated.SUPPRESSED_VALUES:
        if spec["ticker"] != ticker:
            continue
        for year in spec["fiscal_years"]:
            for field in spec["fields"]:
                key = (spec["table"], ticker, year, field)
                reported = cells[key]
                if reported["value"] is None:
                    raise RuntimeError(f"{ticker} {field} FY{year}: nothing to suppress; review SUPPRESSED_VALUES")
                cells[key] = empty_cell(
                    f"{spec['reason']} companyfacts holds {show(reported['value'], field)} "
                    f"({reported['xbrl_tag']}, 10-K filed {reported['filed']})."
                )


def apply_filing_values(ticker: str, cells: dict) -> None:
    for row_ticker, table, field, year, value, source_file, source_page, label in curated.FILING_VALUES:
        if row_ticker != ticker:
            continue
        key = (table, ticker, year, field)
        if cells[key]["value"] is not None:
            raise RuntimeError(f"{ticker} {table}.{field} FY{year}: companyfacts now has a value; review FILING_VALUES")
        cells[key] = {
            "value": value, "origin": "filing", "xbrl_tag": None, "accession": None, "filed": None,
            "note": f"Read from {source_file}, page {source_page}, line '{label}'.",
        }
    for row_ticker, table, field, years in curated.FILL_FROM_TEXT:
        if row_ticker != ticker:
            continue
        evidence = next(row for row in curated.TEXT_EVIDENCE if row[:3] == (ticker, table, field))
        _, _, _, _, value, source_file, source_page, sentence, _ = evidence
        for year in years:
            key = (table, ticker, year, field)
            if cells[key]["value"] is not None:
                raise RuntimeError(f"{ticker} {table}.{field} FY{year}: companyfacts now has a value; "
                                   "review FILL_FROM_TEXT")
            cells[key] = {
                "value": value, "origin": "filing-statement", "xbrl_tag": None, "accession": None, "filed": None,
                "note": f"No fact is tagged for this year. {source_file}, page {source_page}: \"{sentence}\"",
            }


def apply_null_reasons(ticker: str, cells: dict) -> None:
    for (table, cell_ticker, _year, field), cell in cells.items():
        if cell_ticker == ticker and cell["value"] is None and cell["note"] is None:
            cell["note"] = curated.NULL_REASONS.get((ticker, table, field))


def check_identities(ticker: str, periods: dict, cells: dict) -> None:
    """Arithmetic that must hold in the finished statements."""
    for year in periods:
        def value(table: str, field: str):
            return cells[(table, ticker, year, field)]["value"]

        for table in STATEMENT_TABLES:
            for field in STATEMENT_TABLES[table]:
                amount = value(table, field)
                if amount is not None and field not in PER_SHARE_FIELDS and amount % MILLION:
                    raise RuntimeError(f"{ticker} {table}.{field} FY{year}: {amount} is not a whole number of "
                                       "millions, which is the unit all three companies report in")
        if value("income_statements", "revenue") is None:
            raise RuntimeError(f"{ticker} FY{year}: revenue is NULL")
        gross = value("income_statements", "gross_profit")
        if gross is not None:
            if gross != value("income_statements", "revenue") - value("income_statements", "cost_of_revenue"):
                raise RuntimeError(f"{ticker} FY{year}: gross profit is not revenue minus cost of revenue")
            # Apple and Microsoft: operating expenses exclude cost of revenue, so they close the gap to operating income.
            operating_expenses = value("income_statements", "total_operating_expenses")
            if operating_expenses != gross - value("income_statements", "operating_income"):
                raise RuntimeError(f"{ticker} FY{year}: operating expenses are not gross profit minus operating income")
        else:
            # Alphabet: total costs and expenses include cost of revenues.
            costs = value("income_statements", "total_operating_expenses")
            if costs != value("income_statements", "revenue") - value("income_statements", "operating_income"):
                raise RuntimeError(f"{ticker} FY{year}: total costs and expenses are not revenue minus operating income")
        if value("balance_sheets", "total_assets") != (
            value("balance_sheets", "total_liabilities") + value("balance_sheets", "stockholders_equity")
        ):
            raise RuntimeError(f"{ticker} FY{year}: assets are not liabilities plus equity")


# ---- checking against the filings -------------------------------------------------

def same_number(printed: float, value, field: str) -> bool:
    if field in PER_SHARE_FIELDS:
        return abs(printed - value) < 0.005
    return round(printed * MILLION) == value


def column_index(ticker: str, filing_year: int, fiscal_year: int, columns: int) -> int:
    offset = filing_year - fiscal_year
    return offset if curated.NEWEST_COLUMN_FIRST[ticker] else columns - 1 - offset


def find_row(pdf_dir: Path, ticker: str, filing_year: int, statement: str, label: str, spec: dict,
             columns: int) -> tuple[int, str, list[str]]:
    """(page, printed label, the row's figures) for one line of a statement in one filing."""
    source = pdf_dir / curated.filing_file(ticker, filing_year)
    candidates = []
    for page in curated.STATEMENT_PAGES[ticker][filing_year][statement]:
        for printed_label, tokens in filing_pages.page_rows(filing_pages.page_text(str(source), page)):
            if not filing_pages.label_matches(printed_label, label) or len(tokens) < columns:
                continue
            figures = tokens[-columns:] if spec.get("take") == "last" else tokens[:columns]
            if spec.get("decimal") and not all("." in token for token in figures):
                continue
            candidates.append((page, printed_label, figures))
    if not candidates:
        raise LookupError(f"{source.name}: no row '{label}' with {columns} figures on the {statement} pages")
    return candidates[spec.get("occurrence", 0)]


def evidence_row(table, ticker, fiscal_year, field, value, source_file, page, label, printed, matches, note=None):
    return {
        "table_name": table, "company_ticker": ticker, "fiscal_year": fiscal_year, "field": field, "value": value,
        "source_file": source_file, "source_page": page, "printed_label": label, "printed_value": printed,
        "matches": int(matches), "note": note,
    }


def verify_statements(pdf_dir: Path, ticker: str, periods: dict, cells: dict) -> list[dict]:
    """Compare every statement value with each filing of the corpus that prints its fiscal year."""
    evidence = []
    for table, fields in curated.STATEMENT_LINES[ticker].items():
        for field, lines in fields.items():
            for spec in lines:
                statement = spec["statement"]
                columns = curated.STATEMENT_COLUMNS[statement]
                filing_years = spec.get("filings") or sorted(curated.STATEMENT_PAGES[ticker])
                for filing_year in filing_years:
                    source_file = curated.filing_file(ticker, filing_year)
                    labels = spec.get("components") or (spec["label"],)
                    rows = [find_row(pdf_dir, ticker, filing_year, statement, label, spec, columns) for label in labels]
                    for fiscal_year in range(filing_year, filing_year - columns, -1):
                        if fiscal_year not in periods:
                            continue
                        index = column_index(ticker, filing_year, fiscal_year, columns)
                        tokens = [figures[index] for _page, _label, figures in rows]
                        printed = sum(filing_pages.parse_number(token) for token in tokens)
                        if spec.get("negate"):
                            printed = -printed
                        value = cells[(table, ticker, fiscal_year, field)]["value"]
                        if value is None:
                            raise RuntimeError(f"{source_file}, page {rows[0][0]} prints {tokens} for {table}.{field} "
                                               f"FY{fiscal_year}, which is NULL in the database")
                        evidence.append(evidence_row(
                            table, ticker, fiscal_year, field, value, source_file, rows[0][0],
                            " + ".join(label for _page, label, _figures in rows), " + ".join(tokens),
                            same_number(printed, value, field),
                            "Sum of the printed lines; the statement has no total line." if len(rows) > 1 else None,
                        ))
    return evidence


def verify_text_evidence(pdf_dir: Path, ticker: str, cells: dict) -> list[dict]:
    evidence = []
    for row_ticker, table, field, years, value, source_file, source_page, sentence, meaning in curated.TEXT_EVIDENCE:
        if row_ticker != ticker:
            continue
        text = filing_pages.normalise(filing_pages.page_text(str(pdf_dir / source_file), source_page))
        if filing_pages.normalise(sentence) not in text:
            raise RuntimeError(f"{source_file}, page {source_page} does not contain: {sentence}")
        for year in years:
            stored = cells[(table, ticker, year, field)]["value"]
            evidence.append(evidence_row(table, ticker, year, field, stored, source_file, source_page, sentence,
                                         meaning, stored == value, "Stated in a sentence, not in a table."))
    return evidence


def revenue_rows_by_year(table: str, ticker: str) -> dict[int, list[tuple]]:
    by_year: dict[int, list[tuple]] = {}
    for row in REVENUE_TABLE_ROWS[table]:
        if row[0] == ticker:
            by_year.setdefault(int(row[1][:4]), []).append(row)
    return by_year


def read_revenue_figures(pdf_dir: Path, source_file: str, page: int, name: str, table_spec: dict) -> list[str]:
    """The three fiscal-year figures a revenue table prints for one segment or region."""
    columns, step = curated.REVENUE_TABLE_COLUMNS, table_spec.get("step", 1)
    source = str(pdf_dir / source_file)
    if table_spec["layout"] == "nested":
        text = filing_pages.page_text(source, page)
        if page > 1:
            text = filing_pages.tail_lines(filing_pages.page_text(source, page - 1)) + "\n" + text
        tokens = filing_pages.nested_row(text, name, table_spec["row"])
    else:
        found = filing_pages.rows_labelled(filing_pages.page_text(source, page), name,
                                           min_values=(columns - 1) * step + 1)
        tokens = found[0] if found else []
    figures = tokens[::step][:columns]
    if len(figures) != columns:
        raise LookupError(f"{source_file}, page {page}: no row '{name}' with {columns} figures")
    return figures


def verify_revenue_tables(pdf_dir: Path, ticker: str) -> list[dict]:
    """Compare every segment and region figure with each filing of the corpus that prints its fiscal year."""
    evidence = []
    columns = curated.REVENUE_TABLE_COLUMNS
    for table, table_spec in curated.REVENUE_TABLES[ticker].items():
        by_year = revenue_rows_by_year(table, ticker)
        for filing_year, page in sorted(table_spec["pages"].items()):
            source_file = curated.filing_file(ticker, filing_year)
            for fiscal_year in range(filing_year, filing_year - columns, -1):
                if fiscal_year not in by_year:
                    raise RuntimeError(f"{source_file} prints {table} for FY{fiscal_year}, which is not curated")
                index = column_index(ticker, filing_year, fiscal_year, columns)
                for row in by_year[fiscal_year]:
                    name, value = row[3], row[4]
                    token = read_revenue_figures(pdf_dir, source_file, page, name, table_spec)[index]
                    evidence.append(evidence_row(
                        table, ticker, fiscal_year, name, value, source_file, page, name, token,
                        round(filing_pages.parse_number(token) * MILLION) == value,
                    ))
    return evidence


def check_citations(evidence: list[dict]) -> None:
    """Every curated number must be printed on the page it cites."""
    confirmed = {(row["table_name"], row["company_ticker"], row["fiscal_year"], row["field"],
                  row["source_file"], row["source_page"]) for row in evidence if row["matches"]}
    missing = []
    for table, rows in REVENUE_TABLE_ROWS.items():
        for row in rows:
            ticker, period_end, _type, name, _value, source_file, source_page = row[:7]
            if (table, ticker, int(period_end[:4]), name, source_file, source_page) not in confirmed:
                missing.append(f"{table} {ticker} {period_end} {name}: {source_file} p{source_page}")
    for ticker, table, field, year, _value, source_file, source_page, _label in curated.FILING_VALUES:
        if (table, ticker, year, field, source_file, source_page) not in confirmed:
            missing.append(f"{table} {ticker} FY{year} {field}: {source_file} p{source_page}")
    if missing:
        raise RuntimeError("Not printed on the cited page:\n  " + "\n  ".join(missing))


def apply_known_differences(evidence: list[dict]) -> None:
    """Attach the documented reason to each differing figure; fail on undocumented or stale ones."""
    known = {
        (ticker, table, field, fiscal_year, curated.filing_file(ticker, filing_year)): (printed, explanation)
        for ticker, table, field, fiscal_year, filing_year, printed, explanation in curated.KNOWN_DIFFERENCES
    }
    unexplained, seen = [], set()
    for row in evidence:
        if row["matches"]:
            continue
        key = (row["company_ticker"], row["table_name"], row["field"], row["fiscal_year"], row["source_file"])
        if key in known and known[key][0] == row["printed_value"]:
            row["note"] = known[key][1]
            seen.add(key)
        else:
            unexplained.append(f"{row['table_name']}.{row['field']} {row['company_ticker']} FY{row['fiscal_year']}: "
                               f"database {show(row['value'], row['field'])}, {row['source_file']} "
                               f"p{row['source_page']} prints {row['printed_value']} ('{row['printed_label']}')")
    stale = sorted(str(key) for key in set(known) - seen)
    if unexplained or stale:
        raise RuntimeError(
            "The filings and the database disagree.\n"
            + ("  Not in curated_v2.KNOWN_DIFFERENCES:\n    " + "\n    ".join(unexplained) + "\n" if unexplained else "")
            + ("  Listed in KNOWN_DIFFERENCES but no longer found:\n    " + "\n    ".join(stale) if stale else "")
        )


# ---- writing the database ---------------------------------------------------------

def year_ranges(years: list[int]) -> str:
    """[2019, 2020, 2021, 2023] -> 'FY2019-FY2021, FY2023'."""
    parts, start, previous = [], None, None
    for year in sorted(years):
        if start is None:
            start = previous = year
        elif year == previous + 1:
            previous = year
        else:
            parts.append((start, previous))
            start = previous = year
    if start is not None:
        parts.append((start, previous))
    return ", ".join(f"FY{a}" if a == b else f"FY{a}-FY{b}" for a, b in parts)


def data_source_rows(ticker: str, periods: dict, cells: dict) -> list[tuple]:
    rows = []
    derived_reasons = {(spec["table"], spec["field"]): spec for spec in curated.DERIVED_VALUES
                       if spec["ticker"] == ticker}
    for table, fields in STATEMENT_TABLES.items():
        for field in fields:
            by_tag: dict[str, list[int]] = {}
            null_years, filing_years = [], []
            for year in sorted(periods):
                cell = cells[(table, ticker, year, field)]
                if cell["origin"] == "none":
                    null_years.append(year)
                elif cell["xbrl_tag"] is None:
                    filing_years.append(year)
                else:
                    by_tag.setdefault(cell["xbrl_tag"], []).append(year)
            if len(by_tag) == 1 and not null_years and not filing_years:
                xbrl_tag = next(iter(by_tag))
            else:
                xbrl_tag = "; ".join(f"{tag} ({year_ranges(years)})" for tag, years in by_tag.items()) or None
            labels = []
            for spec in curated.STATEMENT_LINES[ticker].get(table, {}).get(field, []):
                label = " + ".join(spec["components"]) if spec.get("components") else spec["label"]
                labels.append(label[:-1].rstrip() + " ..." if label.endswith("*") else label)
            if (ticker, table, field) in curated.TEXT_SOURCE_LABELS:
                labels.append(curated.TEXT_SOURCE_LABELS[(ticker, table, field)])
            notes = []
            if (ticker, table, field) in curated.FIELD_NOTES:
                notes.append(curated.FIELD_NOTES[(ticker, table, field)])
            if field in curated.OUTFLOW_FIELDS:
                notes.append(curated.CASH_FLOW_SIGN_NOTE)
            if (table, field) in derived_reasons:
                spec = derived_reasons[(table, field)]
                notes.append(f"{year_ranges(list(spec['fiscal_years']))} computed as "
                             f"{formula_text(spec['terms'])}. {spec['reason']}")
            if filing_years:
                notes.append(f"{year_ranges(filing_years)} read from the filings (see value_provenance).")
            if null_years:
                reason = next((cells[(table, ticker, year, field)]["note"] for year in null_years
                               if cells[(table, ticker, year, field)]["note"]), "")
                notes.append(f"NULL for {year_ranges(null_years)}. {reason}".strip())
            rows.append((table, ticker, field, xbrl_tag, " / ".join(labels) or None, " ".join(notes) or None))
    for table in REVENUE_TABLE_ROWS:
        if (ticker, table) in curated.REVENUE_TABLE_SOURCES:
            label, note = curated.REVENUE_TABLE_SOURCES[(ticker, table)]
            note += " Hand-curated: companyfacts has no segment or regional breakdown. Each row cites its page."
            rows.append((table, ticker, "revenue", None, label, note))
    return rows


def insert_statements(cursor: sqlite3.Cursor, ticker: str, periods: dict, cells: dict) -> None:
    for year, period in sorted(periods.items()):
        def values(table: str) -> list:
            return [cells[(table, ticker, year, field)]["value"] for field in STATEMENT_TABLES[table]]

        cursor.execute(
            f"INSERT INTO income_statements (company_ticker, fiscal_year, period_start, period_end, period_type, "
            f"{', '.join(INCOME_COLUMNS)}) VALUES ({', '.join('?' * (5 + len(INCOME_COLUMNS)))})",
            [ticker, year, period["start"], period["end"], "FY", *values("income_statements")],
        )
        cursor.execute(
            f"INSERT INTO balance_sheets (company_ticker, fiscal_year, period_end, period_type, "
            f"{', '.join(BALANCE_COLUMNS)}) VALUES ({', '.join('?' * (4 + len(BALANCE_COLUMNS)))})",
            [ticker, year, period["end"], "FY", *values("balance_sheets")],
        )
        cursor.execute(
            f"INSERT INTO cash_flows (company_ticker, fiscal_year, period_start, period_end, period_type, "
            f"{', '.join(curated.CASH_FLOW_FIELDS)}) VALUES ({', '.join('?' * (5 + len(curated.CASH_FLOW_FIELDS)))})",
            [ticker, year, period["start"], period["end"], "FY", *values("cash_flows")],
        )


def insert_revenue_tables(cursor: sqlite3.Cursor, periods_by_ticker: dict) -> None:
    for table, rows in REVENUE_TABLE_ROWS.items():
        for ticker, period_end, period_type, name, revenue, source_file, source_page in rows:
            year = int(period_end[:4])
            if periods_by_ticker[ticker].get(year, {}).get("end") != period_end:
                raise RuntimeError(f"{table} {ticker} {period_end}: not a fiscal year end of the income statement")
            if year < curated.FIRST_CURATED_FISCAL_YEAR:
                raise RuntimeError(f"{table} {ticker} {period_end}: no 10-K of the corpus prints this year")
            row = [ticker, year, period_end, period_type, name, revenue, source_file, source_page]
            if table == "segment_revenue_prior_basis":
                row.append(curated.MSFT_PRIOR_BASIS_NOTE)
            cursor.execute(f"INSERT INTO {table} VALUES (NULL, {', '.join('?' * len(row))})", row)


def check_revenue_sums(periods_by_ticker: dict, cells_by_ticker: dict) -> None:
    """Segments and regions must add up to consolidated revenue, to the dollar, for every year they cover."""
    for table, rows in REVENUE_TABLE_ROWS.items():
        totals: dict[tuple[str, int], int] = {}
        for ticker, period_end, _type, _name, revenue, _file, _page in rows:
            totals[(ticker, int(period_end[:4]))] = totals.get((ticker, int(period_end[:4])), 0) + revenue
        for (ticker, year), total in totals.items():
            revenue = cells_by_ticker[ticker][("income_statements", ticker, year, "revenue")]["value"]
            if total != revenue:
                raise RuntimeError(f"{table} {ticker} FY{year}: rows sum to {total}, revenue is {revenue}")


def create_db(extract_dir: Path, pdf_dir: Path, db_path: Path) -> dict:
    """Build the v2 database at db_path; returns row counts and check statistics."""
    db_path = Path(db_path)
    if db_path.resolve() == V1_DB_PATH.resolve():
        raise ValueError("refusing to overwrite the v1 database data/financials.db")

    periods_by_ticker, cells_by_ticker, evidence, source_rows = {}, {}, [], []
    for ticker in COMPANIES:
        usgaap = load_extract(extract_dir, ticker)["concepts"]
        periods, cells = company_cells(ticker, usgaap)
        apply_derived_values(ticker, usgaap, periods, cells)
        apply_suppressed_values(ticker, cells)
        apply_filing_values(ticker, cells)
        apply_null_reasons(ticker, cells)
        check_identities(ticker, periods, cells)
        periods_by_ticker[ticker], cells_by_ticker[ticker] = periods, cells
        evidence += verify_statements(pdf_dir, ticker, periods, cells)
        evidence += verify_text_evidence(pdf_dir, ticker, cells)
        evidence += verify_revenue_tables(pdf_dir, ticker)
        source_rows += data_source_rows(ticker, periods, cells)
    check_revenue_sums(periods_by_ticker, cells_by_ticker)
    check_citations(evidence)
    apply_known_differences(evidence)

    confirmed = {(row["table_name"], row["company_ticker"], row["fiscal_year"], row["field"])
                 for row in evidence if row["matches"]}

    db_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = db_path.with_name(db_path.name + ".building")
    if temporary.exists():
        temporary.unlink()
    conn = sqlite3.connect(temporary)
    cursor = conn.cursor()
    cursor.executescript(SCHEMA)
    for ticker, info in COMPANIES.items():
        cursor.execute("INSERT INTO companies VALUES (?, ?, ?, ?, ?, ?)",
                       (ticker, info["name"], info["cik"], info["sic"], info["sector"], info["fiscal_year_end"]))
    for ticker in COMPANIES:
        insert_statements(cursor, ticker, periods_by_ticker[ticker], cells_by_ticker[ticker])
    insert_revenue_tables(cursor, periods_by_ticker)
    cursor.executemany("INSERT INTO data_sources VALUES (?, ?, ?, ?, ?, ?)", source_rows)
    check_counts = {"verified": 0, "xbrl-only": 0, "not-applicable": 0}
    for ticker in COMPANIES:
        for (table, _ticker, year, field), cell in cells_by_ticker[ticker].items():
            if cell["value"] is None:
                pdf_check = "not-applicable"
            elif (table, ticker, year, field) in confirmed:
                pdf_check = "verified"
            elif cell["origin"] in ("xbrl", "xbrl-derived"):
                pdf_check = "xbrl-only"
            else:
                raise RuntimeError(f"{table}.{field} {ticker} FY{year}: taken from a filing but no page confirms it")
            check_counts[pdf_check] += 1
            cursor.execute(
                "INSERT INTO value_provenance VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (table, ticker, year, field, cell["value"], cell["origin"], cell["xbrl_tag"], cell["accession"],
                 cell["filed"], pdf_check, cell["note"]),
            )
    cursor.executemany(
        "INSERT INTO verified_values VALUES (:table_name, :company_ticker, :fiscal_year, :field, :value, "
        ":source_file, :source_page, :printed_label, :printed_value, :matches, :note)",
        evidence,
    )
    conn.commit()

    tables = [name for (name,) in cursor.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    counts = {table: cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    conn.close()
    os.replace(temporary, db_path)

    for table, count in counts.items():
        print(f"{table}: {count} rows")
    differing = sum(1 for row in evidence if not row["matches"])
    print(f"Values checked against 10-K pages: {check_counts['verified']} verified, "
          f"{check_counts['xbrl-only']} XBRL-only (year not printed in the corpus), "
          f"{check_counts['not-applicable']} NULL")
    print(f"Page checks: {len(evidence)} ({len(evidence) - differing} equal, {differing} documented differences)")
    print(f"Database written to {db_path}")
    return {"row_counts": counts, "value_checks": check_counts, "page_checks": len(evidence),
            "documented_differences": differing}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the v2 financials.db from the XBRL extracts and curated data")
    parser.add_argument("--extract-dir", default=str(PROJECT_ROOT / "data" / "v2" / "xbrl_extract"),
                        help="Directory with <TICKER>_facts.json")
    parser.add_argument("--pdf-dir", default=str(PROJECT_ROOT / "data" / "v2" / "pdfs"),
                        help="Directory with the v2 10-K PDFs (read to check the numbers)")
    parser.add_argument("--db-path", default=str(PROJECT_ROOT / "data" / "v2" / "financials.db"),
                        help="Output SQLite database path")
    args = parser.parse_args()
    create_db(extract_dir=Path(args.extract_dir), pdf_dir=Path(args.pdf_dir), db_path=Path(args.db_path))


if __name__ == "__main__":
    main()
