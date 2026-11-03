"""Spec for app/tools/sql_tool.py. Run: pytest tests/test_sql_tool.py"""
from pathlib import Path

import pytest

from app.tools import sql_tool
from app.tools.sql_tool import SQLValidationError

DB = Path(__file__).resolve().parents[1] / "data" / "financials.db"
TABLES = ["companies", "income_statements", "balance_sheets", "segment_revenue", "geographic_revenue"]


@pytest.mark.parametrize(
    "bad",
    [
        "DROP TABLE companies",
        "INSERT INTO companies VALUES ('X', 'x', '0', NULL, NULL, NULL)",
        "SELECT 1; SELECT 2",
        "PRAGMA table_info(companies)",
        "ATTACH DATABASE '/tmp/x.db' AS x",
        "WITH w AS (SELECT 1) DELETE FROM companies",
    ],
)
def test_rejects_anything_but_one_select(bad):
    with pytest.raises(SQLValidationError):
        sql_tool.validate_sql(bad)


def test_accepts_cte_select():
    cleaned = sql_tool.validate_sql("WITH a AS (SELECT 1 AS x) SELECT x FROM a;")
    assert cleaned.lower().lstrip().startswith("with")


def test_connection_is_read_only_even_if_validation_slips():
    result = sql_tool.execute_sql("CREATE TABLE should_not_exist (x)", DB)
    assert not result.ok


def test_truncation_is_flagged():
    result = sql_tool.execute_sql("SELECT * FROM segment_revenue", DB, max_rows=10)
    assert result.ok
    assert len(result.rows) == 10
    assert result.truncated


def test_bad_sql_returns_error_instead_of_raising():
    result = sql_tool.execute_sql("SELECT nope FROM nowhere", DB)
    assert result.error and "nowhere" in result.error


def test_q001_apple_fy2025_revenue():
    result = sql_tool.run_sql(
        "SELECT revenue FROM income_statements "
        "WHERE company_ticker = 'AAPL' AND fiscal_year = 2025 AND period_type = 'FY'",
        DB,
    )
    assert result.ok
    assert result.columns == ["revenue"]
    assert result.rows[0][0] == 416_161_000_000


def test_schema_doc_covers_every_table_and_the_hedging_caveat():
    doc = sql_tool.build_schema_doc(DB)
    for table in TABLES:
        assert table in doc
    assert "Hedging" in doc


def test_format_result_shows_columns_and_values():
    result = sql_tool.run_sql("SELECT ticker, name FROM companies ORDER BY ticker", DB)
    text = sql_tool.format_result(result)
    assert "ticker" in text and "AAPL" in text


def test_tool_spec_has_a_real_description():
    spec = sql_tool.sql_tool_spec(schema_doc="SCHEMA GOES HERE")
    assert spec["function"]["name"] == "run_sql"
    assert "SCHEMA GOES HERE" in spec["function"]["description"]
    assert "TODO" not in spec["function"]["description"]
