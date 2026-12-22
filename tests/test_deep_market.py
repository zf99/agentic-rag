"""Share prices and earnings-release days as the report uses them (app/deep/market.py).

The data and the builder have their own tests (tests/test_market_v2.py). These
check the second computation: the one the independent table check uses, which
must agree with the views the agents query without sharing their SQL.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

from app.config import load_settings
from app.deep import market, prompts

ROOT = Path(__file__).resolve().parents[1]
V2_DB = ROOT / "data" / "v2" / "financials.db"
V1_DB = ROOT / "data" / "financials.db"
needs_prices = pytest.mark.skipif(not (V2_DB.exists() and market.has_market(V2_DB)), reason="the v2 database has no share prices")
DAYS = ["2026-10-29", "2026-10-30", "2026-11-02", "2026-11-03"]            # a Thursday, a Friday, a Monday, a Tuesday


def test_the_reaction_day_follows_the_time_the_filing_was_accepted():
    assert market.reaction_day("2026-10-29T16:30:25-04:00", DAYS) == "2026-10-30"      # after the close: the next trading day
    assert market.reaction_day("2026-10-29T16:00:00-04:00", DAYS) == "2026-10-30"      # at the close counts as after
    assert market.reaction_day("2026-10-29T15:59:59-04:00", DAYS) == "2026-10-29"      # during trading: the same day
    assert market.reaction_day("2026-10-30T07:05:00-04:00", DAYS) == "2026-10-30"      # before the open: the same day
    assert market.reaction_day("2026-10-30T16:10:00-04:00", DAYS) == "2026-11-02"      # Friday after the close: Monday
    assert market.reaction_day("2026-10-31T10:00:00-04:00", DAYS) == "2026-11-02"      # a Saturday: the next trading day
    assert market.reaction_day("2026-11-03T16:05:00-05:00", DAYS) is None              # after the last day of the price data


def test_the_take_home_database_has_no_share_prices():
    assert not market.has_market(V1_DB) and market.read_market(V1_DB) is None


@needs_prices
def test_the_scope_reads_the_cutoff_the_years_and_the_partial_year():
    found = market.read_market(V2_DB)
    assert (found.first_date, found.cutoff) == ("2018-12-31", "2026-12-21")
    assert found.years == tuple(range(2019, 2027)) and found.partial_year == 2026
    assert [found.year_label(year) for year in (2025, 2026)] == ["2025", "2026 to 2026-12-21"]
    assert found.tickers_for(("MSFT",)) == ("MSFT", "SPY", "QQQ") and found.releases_from == 2019


@needs_prices
def test_the_second_computation_agrees_with_the_views_the_agents_query():
    with sqlite3.connect(V2_DB) as connection:
        view = {(ticker, year): value for ticker, year, value in connection.execute(
            "SELECT ticker, year, total_return_pct FROM annual_returns")}
        aggregates = {row[0]: row[1:] for row in connection.execute(
            "SELECT company_ticker, COUNT(*), SUM(stock_return_pct > 0), SUM(stock_return_pct < 0), "
            "AVG(ABS(stock_return_pct)), MAX(stock_return_pct), MIN(stock_return_pct) "
            "FROM earnings_reactions WHERE is_regular_release = 1 GROUP BY 1")}
        days = [day for (day,) in connection.execute("SELECT date FROM prices_daily WHERE ticker = 'SPY' ORDER BY date")]
        stored = connection.execute("SELECT accepted_at_et, reaction_date FROM earnings_events").fetchall()
    mine = market.annual_returns(V2_DB)
    assert set(mine) == set(view) and all(abs(mine[key] - view[key]) < 1e-9 for key in view)
    moves = market.release_moves(V2_DB, ("AAPL", "MSFT", "GOOGL"))
    for ticker, row in moves.items():
        assert list(row) == list(market.MOVE_COLUMNS)
        assert all(abs(a - b) < 1e-9 for a, b in zip(list(row.values())[:6], aggregates[ticker])), ticker
    assert all(market.reaction_day(accepted, days) == reaction for accepted, reaction in stored)   # worked out again, not read


@needs_prices
def test_a_run_is_checked_with_the_scope_it_was_written_under(tmp_path):
    run = {"dataset": "v2", "companies": ["AAPL", "MSFT", "GOOGL"], "started_at": "2026-12-22T02:14:00"}
    (tmp_path / "run.json").write_text(json.dumps(run))
    scope, settings, read = prompts.scope_of_run(tmp_path)
    assert scope.market is None and settings.dataset == "v2" and read == run          # a report from before the prices
    (tmp_path / "run.json").write_text(json.dumps({**run, "share_prices": {"cutoff": "2026-12-21"}}))
    assert prompts.scope_of_run(tmp_path)[0].market.cutoff == "2026-12-21"
    assert prompts.read_scope(("AAPL",), __import__("app.agent", fromlist=["coverage_of"]).coverage_of(load_settings("v1")),
                              "v1", "2026-12-22", V1_DB).market is None


@needs_prices
def test_the_price_questions_carry_the_answers_the_data_gives():
    """questions/price_questions_v2.json is written by scripts/build_price_questions.py; no answer is typed in."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_price_questions

    built = build_price_questions.build()
    assert json.loads(build_price_questions.OUT.read_text(encoding="utf-8")) == built
    by_id = {item["id"]: item for item in built}
    assert by_id["p_001"]["gold_answer_numeric"] == 205.17 and by_id["p_002"]["gold_answer_numeric"] == 58.19
    assert by_id["p_003"]["gold_answer"].startswith("Alphabet") and "30 January 2025" in by_id["p_005"]["gold_answer"]
    assert "does not establish why" in by_id["p_009"]["gold_answer"] and by_id["p_010"]["evaluation"] == "declines"
    assert set(by_id["p_010"]["sanity_answers"]) == {"pass", "fail"}
