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


def test_literals_comments_and_numeric_tokens_are_preserved():
    result = sql_tool.run_sql(
        "-- DELETE is just a comment\n"
        "SELECT 'semi; DROP TABLE companies' AS note, 2025 AS year, "
        "1.25e2 AS amount, CASE WHEN 1 THEN 2 ELSE 3 END AS choice; -- done",
        DB,
    )
    assert result.ok
    assert result.rows == [["semi; DROP TABLE companies", 2025, 125.0, 2]]


def test_authorizer_blocks_writes_if_validator_is_bypassed(tmp_path, monkeypatch):
    import sqlite3

    db = tmp_path / "guard.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE evidence (value INTEGER)")
        conn.execute("INSERT INTO evidence VALUES (7)")
    monkeypatch.setattr(sql_tool, "validate_sql", lambda sql: sql)
    for statement in (
        "DELETE FROM evidence",
        "PRAGMA user_version = 123",
        "ATTACH DATABASE ':memory:' AS extra",
        "SELECT load_extension('missing_extension')",
    ):
        result = sql_tool.execute_sql(statement, db)
        assert not result.ok, statement
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT value FROM evidence").fetchall() == [(7,)]
        assert conn.execute("PRAGMA user_version").fetchone() == (0,)


def test_expensive_recursive_query_times_out():
    result = sql_tool.execute_sql(
        "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) "
        "SELECT SUM(x) FROM n",
        DB,
        timeout_seconds=0.01,
    )
    assert not result.ok
    assert "time limit" in result.error


def test_missing_database_is_not_created(tmp_path):
    missing = tmp_path / "missing.db"
    result = sql_tool.execute_sql("SELECT 1", missing)
    assert not result.ok
    assert not missing.exists()


def test_exact_row_limit_is_not_truncated():
    result = sql_tool.execute_sql("SELECT ticker FROM companies", DB, max_rows=3)
    assert result.ok
    assert len(result.rows) == 3
    assert not result.truncated


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT count(*) FROM companies",
        "WITH a AS (SELECT ticker FROM companies) SELECT count(*) FROM a",
        "SELECT 1 FROM income_statements LIMIT 1",
    ],
)
def test_table_only_reads_are_allowed(sql):
    # SQLite reports these as SQLITE_READ with an empty column name and no
    # database name; a read-only policy must still allow them.
    result = sql_tool.run_sql(sql, DB)
    assert result.ok, result.error


def test_the_schema_text_explains_share_prices_only_where_the_database_has_them():
    """The v1 text must not change (the take-home's prompt); v2 gains the units and the cutoff of the price tables."""
    from app.coverage import read_coverage

    v2_db = Path(__file__).resolve().parents[1] / "data" / "v2" / "financials.db"
    assert "prices_daily" not in sql_tool.build_schema_doc() and "Share prices" not in sql_tool.build_schema_doc()
    if not v2_db.exists():
        pytest.skip("the v2 database has not been built")
    doc = sql_tool.build_schema_doc(v2_db, read_coverage(v2_db, v2_db.parent / "pdfs"))
    assert "CREATE TABLE prices_daily" in doc and "CREATE VIEW earnings_reactions" in doc
    assert "prices are USD per share and returns are" in doc and "is by CALENDAR year, not fiscal year" in doc
    assert "use is_regular_release = 1" in doc

    result = sql_tool.execute_sql(
        "SELECT ticker, ROUND(total_return_pct, 1) FROM annual_returns WHERE year = 2025 ORDER BY ticker", db_path=v2_db)
    assert result.ok and [row[0] for row in result.rows] == ["AAPL", "GOOGL", "MSFT", "QQQ", "SPY"]
    daily = sql_tool.execute_sql("SELECT * FROM prices_daily", db_path=v2_db)
    assert daily.ok and daily.truncated and len(daily.rows) == sql_tool.MAX_ROWS       # ten thousand rows never reach a model
