"""Read-only SQL tool over data/financials.db.

The agent (app/agent.py) asks the model to write SQL; this module is the safety
boundary and the evidence producer. Nothing in here calls the LLM.

Spec: tests/test_sql_tool.py. Manual check:
    python -m app.tools.sql_tool "SELECT * FROM companies"
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import DEFAULT_DB_PATH
from app.coverage import V1, Coverage

MAX_ROWS = 50
TIMEOUT_SECONDS = 5.0


@dataclass
class SQLResult:
    """What the tool returns to the agent and what the API exposes as evidence."""

    sql: str
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    truncated: bool = False
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class SQLValidationError(ValueError):
    """Raised when a statement is not a single read-only SELECT."""


def build_schema_doc(db_path: Path = DEFAULT_DB_PATH, coverage: Coverage = V1) -> str:
    """Read the real DDL (tables, then views) and append dataset semantics and example queries.

    Notes that describe a table or view apply only when the database has it, so
    the same function documents the take-home database and the extended one.
    """
    with closing(sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        definitions = conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type IN ('table', 'view') "
            "AND name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()
    names = {name for name, _ in definitions}
    ddl = "\n".join(re.sub(r"\s+", " ", sql).strip() + ";" for _, sql in definitions)
    notes = DATA_NOTES.format(sql_years=coverage.sql_years_phrase(), filing_years=coverage.filing_years_label())
    extra = "".join(note for name, note in EXTRA_NOTES if name in names)
    return ddl + "\n\n" + notes + extra + "\n\nExamples:\n" + EXAMPLE_QUERIES


DATA_NOTES = """Dataset notes:
- Financial rows are annual (period_type = 'FY'). Amounts are raw USD, not millions.
- Compare fiscal_year across companies, not identical period_end dates: AAPL ends
  in September, MSFT in June, GOOGL in December. Select each company's latest FY.
- DB covers FY{sql_years}; the supplied 10-Ks are {filing_years}, whose tables
  also show earlier years as comparatives.
- GOOGL has 'Hedging gains (losses)' in BOTH segment_revenue and
  geographic_revenue. It is a reconciliation item, not a business segment.
  Include it to reconcile each dimension to consolidated revenue; never add
  segment totals to geographic totals.
- Geography differs: MSFT has United States/Other countries; GOOGL has United
  States; AAPL has Americas, which cannot establish United States revenue.
- Use 1.0 or 100.0 for division and NULLIF(denominator, 0). Preserve missing data
  as NULL. Rank unrounded values; round only for display.
- Compute LAG before filtering to the latest year. For segment changes, use the
  same years as consolidated revenue and check that contributions reconcile.
"""

# (table or view name, note): appended to the dataset notes when the database has that object.
# The take-home database (v1) has none of them, so its schema description is unchanged.
EXTRA_NOTES: tuple[tuple[str, str], ...] = (
    ("cash_flows",
     "- cash_flows: capital_expenditures, share_repurchases and dividends_paid are cash\n"
     "  paid, stored as positive numbers. depreciation_amortization is a different\n"
     "  statement line per company (GOOGL: depreciation of property and equipment only)\n"
     "  and MSFT's changes presentation between FY2023 and FY2024: do not compare it\n"
     "  across companies or across that break. NULL for MSFT and GOOGL in FY2019-FY2020.\n"),
    ("free_cash_flow",
     "- free_cash_flow (view) = operating_cash_flow - capital_expenditures.\n"),
    ("segment_revenue_prior_basis",
     "- MSFT redefined its segments in August 2024. segment_revenue has the current\n"
     "  composition (MSFT rows start at FY2023); segment_revenue_prior_basis has the\n"
     "  earlier one (FY2021-FY2024). Same segment names, different contents: never join,\n"
     "  UNION or compare the two in one trend or one growth rate.\n"),
    ("prices_daily",
     "- Share prices (prices_daily, annual_returns, earnings_events, earnings_reactions,\n"
     "  market_meta) are not raw USD amounts: prices are USD per share and returns are\n"
     "  percent. close is the price level (split-adjusted); adj_close also has dividends\n"
     "  reinvested, so use it for returns and never quote it as a price. annual_returns\n"
     "  is by CALENDAR year, not fiscal year; is_partial = 1 marks the year the data end\n"
     "  in. The data end at the price cutoff (market_meta key 'price_cutoff_date'): no\n"
     "  later price exists. earnings_reactions: use is_regular_release = 1 for the\n"
     "  quarterly releases; about four days a year per company, which describe what\n"
     "  happened and do not explain or predict it. Daily tables are long: aggregate, or\n"
     "  filter by ticker and date.\n"),
    ("data_sources",
     "- data_sources.note says what a column means for each company. GOOGL\n"
     "  total_operating_expenses is total costs and expenses INCLUDING cost of revenue\n"
     "  (AAPL and MSFT exclude it). GOOGL total_debt is the face value of its notes;\n"
     "  AAPL and MSFT are carrying values. GOOGL gross_profit is NULL: use\n"
     "  revenue - cost_of_revenue. EPS is on the current share basis; GOOGL FY2019 is NULL.\n"),
    ("value_provenance",
     "- Income statement and cash flow values of FY2019-FY2020 and balance sheet values\n"
     "  of FY2019-FY2021 come from XBRL data only; no supplied 10-K prints them\n"
     "  (value_provenance.pdf_check = 'xbrl-only'). A NULL has its reason in\n"
     "  value_provenance.note.\n"),
    ("verified_values",
     "- verified_values gives the 10-K file and page that print a statement value\n"
     "  (source_file, source_page).\n"),
)

EXAMPLE_QUERIES = """-- US revenue percentage
SELECT 100.0*g.revenue/NULLIF(i.revenue,0) AS us_pct
FROM income_statements i JOIN geographic_revenue g
ON g.company_ticker=i.company_ticker AND g.period_end=i.period_end
AND g.period_type=i.period_type
WHERE i.company_ticker='MSFT' AND i.fiscal_year=2025
AND i.period_type='FY' AND g.region='United States';
-- Latest revenue growth ranking
WITH a AS (
 SELECT company_ticker, fiscal_year, revenue,
 LAG(revenue) OVER (PARTITION BY company_ticker ORDER BY fiscal_year) AS prev,
 ROW_NUMBER() OVER (PARTITION BY company_ticker ORDER BY fiscal_year DESC) AS rn
 FROM income_statements WHERE period_type='FY'
)
SELECT company_ticker, fiscal_year, 100.0*(revenue-prev)/NULLIF(prev,0) AS growth_pct
FROM a WHERE rn=1 ORDER BY growth_pct DESC;
"""

# Tokenize before applying policy so comments, quoted identifiers and string
# literals (including escaped quotes and embedded semicolons) are not keywords.
_TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<line>--[^\n]*(?:\n|$))|"
    r"(?P<block>/\*[\s\S]*?\*/)|"
    r"(?P<quoted>'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^\]]*\])|"
    r"(?P<word>[A-Za-z_][A-Za-z_0-9]*)|(?P<semi>;)|(?P<other>.)"
)
_FORBIDDEN = set("""INSERT UPDATE DELETE REPLACE CREATE DROP ALTER ATTACH DETACH
PRAGMA VACUUM REINDEX ANALYZE BEGIN COMMIT ROLLBACK SAVEPOINT RELEASE""".split())


def validate_sql(sql: str) -> str:
    """Allow one SELECT/WITH statement, ignoring quoted text and comments.

    This is a conservative lexical policy, not a SQL parser. SQLite checks syntax
    and an execution authorizer independently permits only read operations.
    """
    if not isinstance(sql, str) or not sql.strip():
        raise SQLValidationError("SQL must be a non-empty string")
    if "\x00" in sql:
        raise SQLValidationError("NUL bytes are not allowed")
    tokens = []
    token_ends = []
    for match in _TOKEN.finditer(sql):
        kind, value = match.lastgroup, match.group()
        if kind in {"space", "line", "block"}:
            continue
        if kind == "other" and value in {"'", '\"', '`', '['}:
            raise SQLValidationError("Unterminated quoted text")
        tokens.append((kind, value))
        token_ends.append(match.end())
    if tokens and tokens[-1][0] == "semi":
        tokens.pop()
        token_ends.pop()
    if not tokens or any(kind == "semi" for kind, _ in tokens):
        raise SQLValidationError("Exactly one statement is required")
    if tokens[0][0] != "word" or tokens[0][1].upper() not in {"SELECT", "WITH"}:
        raise SQLValidationError("Only SELECT or WITH queries are allowed")
    for kind, value in tokens:
        if kind == "word" and value.upper() in _FORBIDDEN:
            raise SQLValidationError(f"Forbidden SQL keyword: {value.upper()}")
    # Preserve original operators, numeric literals, and whitespace exactly.
    return sql[:token_ends[-1]].strip()


def _read_only_authorizer(action, arg1, arg2, database, source):
    if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        if database == "main":
            return sqlite3.SQLITE_OK
        # Table-only reads such as COUNT(*) and SELECT 1 FROM a table can
        # report an empty column name and no database name. Optimized CTEs
        # can produce the same callback, even for tables in main.
        if database is None and arg1 and arg2 == "":
            return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        if (arg2 or arg1 or "").lower() not in {"load_extension", "readfile", "writefile"}:
            return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute_sql(
    sql: str,
    db_path: Path = DEFAULT_DB_PATH,
    max_rows: int = MAX_ROWS,
    timeout_seconds: float = TIMEOUT_SECONDS,
) -> SQLResult:
    """Execute a validated query with read-only enforcement and a time budget.

    SQLite's busy timeout bounds lock waits; a progress handler bounds VM work
    during both execution and fetching. No user-defined functions are installed.
    """
    result = SQLResult(sql=sql)
    try:
        cleaned = validate_sql(sql)
        if isinstance(max_rows, bool) or not isinstance(max_rows, int) or max_rows < 1:
            raise ValueError("max_rows must be a positive integer")
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and positive")
        deadline = time.monotonic() + timeout_seconds
        with closing(sqlite3.connect(
            Path(db_path).resolve().as_uri() + "?mode=ro", uri=True,
            timeout=timeout_seconds,
        )) as conn:
            conn.execute("PRAGMA query_only = ON")
            conn.set_authorizer(_read_only_authorizer)
            conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 100)
            cursor = conn.execute(cleaned)
            rows = cursor.fetchmany(max_rows + 1)
            if time.monotonic() >= deadline:
                raise TimeoutError("Query exceeded its time limit")
            result.columns = [column[0] for column in cursor.description]
            result.rows = [list(row) for row in rows[:max_rows]]
            result.truncated = len(rows) > max_rows
    except (sqlite3.Error, ValueError, TypeError, OSError, OverflowError) as exc:
        if isinstance(exc, sqlite3.OperationalError) and "interrupted" in str(exc).lower():
            result.error = f"Query exceeded its time limit ({timeout_seconds}s)"
        else:
            result.error = str(exc)
    return result


def format_result(result: SQLResult) -> str:
    """Serialize evidence as JSON, preserving column order and raw values."""
    return json.dumps({
        "sql": result.sql,
        "columns": result.columns,
        "rows": result.rows,
        "truncated": result.truncated,
        "error": result.error,
        "units": "Monetary amounts are raw USD unless the query explicitly rescales them.",
    }, ensure_ascii=False, default=lambda value: (
        {"encoding": "hex", "value": value.hex()} if isinstance(value, bytes) else str(value)
    ))


def sql_tool_spec(schema_doc: str) -> dict[str, Any]:
    """Describe the SQL tool and embed current schema and dataset semantics."""
    return {
        "type": "function",
        "function": {
            "name": "run_sql",
            "description": (
                "Query structured financial data using one read-only SQLite SELECT "
                "or WITH query. Use SQL for numeric lookups, ratios, growth rates, "
                "rankings, and segment/geographic comparisons. Use PDF search for "
                "narrative explanations, risks, strategy, and reporting definitions; "
                "combine both tools when needed. For most recent fiscal years, find "
                "each company's latest annual records using fiscal_year. Do all "
                "arithmetic in SQL and include company, years, source values and "
                "clear units in the output. Inspect errors and retry a corrected "
                "query; truncated results are incomplete evidence.\n\n" + schema_doc
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "One read-only SQLite SELECT statement.",
                    },
                    "purpose": {
                        "type": "string",
                        "description": "One sentence on what the query is for; shown as evidence.",
                    },
                },
                "required": ["sql"],
                "additionalProperties": False,
            },
        },
    }


def run_sql(sql: str, db_path: Path = DEFAULT_DB_PATH) -> SQLResult:
    """Entry point used by the agent: validate, execute, return evidence."""
    try:
        cleaned = validate_sql(sql)
    except SQLValidationError as exc:
        return SQLResult(sql=sql, error=f"rejected: {exc}")
    return execute_sql(cleaned, db_path)


if __name__ == "__main__":
    import sys

    statement = " ".join(sys.argv[1:]) or "SELECT * FROM companies"
    print(format_result(run_sql(statement)))
