"""Read-only SQL tool over data/financials.db.

The agent (app/agent.py) asks the model to write SQL; this module is the safety
boundary and the evidence producer. Nothing in here calls the LLM.

Spec: tests/test_sql_tool.py. Manual check:
    python -m app.tools.sql_tool "SELECT * FROM companies"
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import DEFAULT_DB_PATH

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


def build_schema_doc(db_path: Path = DEFAULT_DB_PATH) -> str:
    """Return the text the model sees about the database.

    TODO(Zichen): combine
      1. the CREATE TABLE statements read from sqlite_master, so the doc can
         never drift from the real schema;
      2. the data caveats learned from queries/dev_sql.sql: rows are FY only,
         compare companies on fiscal_year not period_end, GOOGL has a
         "Hedging gains (losses)" row in both segment and geographic tables,
         geography definitions differ by company (AAPL has no United States
         row), the DB has FY2023 but the PDFs do not, amounts are raw USD;
      3. two or three few-shot queries from queries/dev_sql.sql.
    Keep it under roughly 1,500 tokens; it is sent with every request.
    """
    raise NotImplementedError


def validate_sql(sql: str) -> str:
    """Return the cleaned statement or raise SQLValidationError.

    TODO(Zichen): decide and document the policy. Minimum:
      - exactly one statement (mind ';' inside string literals);
      - must start with SELECT or WITH;
      - reject ATTACH, PRAGMA and every write keyword, including after a CTE
        ("WITH x AS (...) DELETE ..." is valid SQLite).
    sqlite3's authorizer (connection.set_authorizer) is a second layer worth
    considering instead of relying on regexes alone.
    """
    raise NotImplementedError


def execute_sql(
    sql: str,
    db_path: Path = DEFAULT_DB_PATH,
    max_rows: int = MAX_ROWS,
    timeout_seconds: float = TIMEOUT_SECONDS,
) -> SQLResult:
    """Run one statement on a read-only connection.

    TODO(Zichen):
      - open with the URI form f"file:{db_path}?mode=ro" and uri=True;
      - enforce the timeout (connection.set_progress_handler, or interrupt()
        from a timer);
      - fetch max_rows + 1 to detect truncation;
      - never raise for a bad query: put the message in SQLResult.error so the
        agent can read it and retry.
    """
    raise NotImplementedError


def format_result(result: SQLResult) -> str:
    """Render a SQLResult as the string the model reads.

    TODO(Zichen): compact and unambiguous: column names, the raw-USD caveat, the
    truncation flag, the error if any. Decide between a markdown table and JSON
    rows. Think about which format the model handles best when it must do
    arithmetic itself versus when it should have written the arithmetic in SQL.
    """
    raise NotImplementedError


def sql_tool_spec(schema_doc: str) -> dict[str, Any]:
    """OpenAI-style function definition for the agent's tool list.

    TODO(Zichen): write the description. It is the most important prompt in the
    SQL path: when to use SQL versus the PDF search, how to compare "most
    recent fiscal years" across companies, and to do arithmetic in SQL rather
    than in prose. Embed schema_doc in it.
    """
    return {
        "type": "function",
        "function": {
            "name": "run_sql",
            "description": "TODO",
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
