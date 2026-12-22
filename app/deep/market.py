"""Share prices and earnings-release days: what the data holds, and the two market tables recomputed.

The extended database (v2) holds daily closes of the three companies and of two
index funds, and the dates of the companies' quarterly earnings releases
(scripts/build_market_v2.py; sources and checks in docs/phase3_prices_notes.md).
A report describes them in two tables of a fixed layout.

This module serves two readers:
- the prompts, which need to know what is in scope (`read_market`): the price
  cutoff, the calendar years that have a return, the tickers;
- the independent check (app/deep/truth.py), which needs the expected content of
  both tables. It is computed here from the raw rows in plain Python: not from
  the views the agents query, and with the reaction day worked out again from
  the time EDGAR accepted the filing.

Everything here is description. A move after an earnings release is one trading
day out of about four a year for a company: it establishes no cause and
supports no forecast.
"""
from __future__ import annotations

import sqlite3
from bisect import bisect_left, bisect_right
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

BENCHMARKS = ("SPY", "QQQ")
BENCHMARK_NAMES = {"SPY": "S&P 500", "QQQ": "Nasdaq-100"}
OBJECTS = ("prices_daily", "earnings_events", "market_meta", "earnings_reactions", "annual_returns")
RETURNS_TABLE = "Annual total return"
MOVES_TABLE = "One-day moves after quarterly earnings releases"
MOVE_COLUMNS = ("Releases", "Days up", "Days down", "Mean absolute move (%)", "Largest rise (%)", "Largest fall (%)",
                "Mean absolute move on all trading days (%)")
MARKET_CLOSE = time(16, 0)                      # US Eastern; a filing accepted from here on moves the next day's close


@dataclass(frozen=True)
class Market:
    """The share-price data of one database, as the prompts describe it."""

    first_date: str                             # first trading day in the price data
    cutoff: str                                 # last trading day in the price data
    years: tuple[int, ...]                      # calendar years that have a return; the last may be partial
    partial_year: int | None                    # the year the data stop in, when they stop before its last trading day
    source: str
    tickers: tuple[str, ...]                    # every ticker in prices_daily
    releases_from: int                          # first calendar year of the earnings releases

    def year_label(self, year: int) -> str:
        """Column header of a year in the returns table."""
        return f"{year} to {self.cutoff}" if year == self.partial_year else str(year)

    def tickers_for(self, companies: tuple[str, ...]) -> tuple[str, ...]:
        """Rows of the returns table: the companies in scope, then the index funds."""
        return tuple(ticker for ticker in (*companies, *BENCHMARKS) if ticker in self.tickers)


def _connect(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)


def has_market(db_path: Path) -> bool:
    with closing(_connect(db_path)) as connection:
        names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}
    return set(OBJECTS) <= names


def _last_weekday_of(year: int) -> str:
    day = date(year, 12, 31)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day.isoformat()


def read_market(db_path: Path) -> Market | None:
    """What the database holds on share prices, or None when it holds none (the take-home data)."""
    if not has_market(db_path):
        return None
    with closing(_connect(db_path)) as connection:
        first, cutoff = connection.execute("SELECT MIN(date), MAX(date) FROM prices_daily").fetchone()
        tickers = tuple(row[0] for row in connection.execute("SELECT DISTINCT ticker FROM prices_daily ORDER BY 1"))
        source = (connection.execute("SELECT value FROM market_meta WHERE key = 'price_source'").fetchone() or ("",))[0]
        releases_from = connection.execute(
            "SELECT MIN(CAST(substr(filed_date, 1, 4) AS INTEGER)) FROM earnings_events WHERE is_regular_release = 1").fetchone()[0]
    first_year = int(first[:4]) + 1                              # a return needs the last close of the year before
    last_year = int(cutoff[:4])
    partial = last_year if cutoff < _last_weekday_of(last_year) else None
    return Market(first_date=first, cutoff=cutoff, years=tuple(range(first_year, last_year + 1)), partial_year=partial,
                  source=source, tickers=tickers, releases_from=releases_from)


# ---- the two tables, from the raw rows ----------------------------------------------------

def _prices(db_path: Path) -> dict[str, list[tuple[str, float]]]:
    """{ticker: [(date, adj_close), ...] in date order}."""
    series: dict[str, list[tuple[str, float]]] = {}
    with closing(_connect(db_path)) as connection:
        for ticker, day, adjusted in connection.execute("SELECT ticker, date, adj_close FROM prices_daily ORDER BY ticker, date"):
            series.setdefault(ticker, []).append((day, adjusted))
    return series


def annual_returns(db_path: Path) -> dict[tuple[str, int], float]:
    """Total return in percent per (ticker, calendar year): last adjusted close of the year over that of the year before."""
    out: dict[tuple[str, int], float] = {}
    for ticker, rows in _prices(db_path).items():
        last_of_year: dict[int, float] = {}
        for day, adjusted in rows:                               # rows are in date order: the last one of a year wins
            last_of_year[int(day[:4])] = adjusted
        for year, value in last_of_year.items():
            if year - 1 in last_of_year:
                out[ticker, year] = 100.0 * (value / last_of_year[year - 1] - 1.0)
    return out


def reaction_day(accepted_at_et: str, trading_days: list[str]) -> str | None:
    """The first trading day whose close can reflect a filing accepted at this US Eastern time.

    At or after the 16:00 close: the next trading day. Earlier on a trading
    day: that day. On a day without trading: the next trading day. None when
    that day is after the last day of the price data.
    """
    accepted = datetime.fromisoformat(accepted_at_et)
    day = accepted.date().isoformat()
    after_close = accepted.time() >= MARKET_CLOSE
    position = bisect_right(trading_days, day) if after_close else bisect_left(trading_days, day)
    return trading_days[position] if position < len(trading_days) else None


def release_moves(db_path: Path, companies: tuple[str, ...]) -> dict[str, dict[str, float | int]]:
    """Per company, the cells of the table of one-day moves after its regular quarterly releases."""
    series = _prices(db_path)
    trading_days = [day for day, _ in series.get("SPY", [])]
    with closing(_connect(db_path)) as connection:
        events = connection.execute(
            "SELECT company_ticker, accepted_at_et FROM earnings_events WHERE is_regular_release = 1").fetchall()
    out: dict[str, dict[str, float | int]] = {}
    for company in companies:
        rows = series.get(company)
        if not rows:
            continue
        position = {day: index for index, (day, _) in enumerate(rows)}
        daily = [100.0 * (rows[index][1] / rows[index - 1][1] - 1.0) for index in range(1, len(rows))]
        moves = []
        for ticker, accepted in events:
            day = reaction_day(accepted, trading_days) if ticker == company else None
            if day is not None and position.get(day, 0) > 0:
                index = position[day]
                moves.append(100.0 * (rows[index][1] / rows[index - 1][1] - 1.0))
        if not moves:
            continue
        out[company] = dict(zip(MOVE_COLUMNS, (
            len(moves), sum(move > 0 for move in moves), sum(move < 0 for move in moves),
            sum(abs(move) for move in moves) / len(moves), max(moves), min(moves),
            sum(abs(move) for move in daily) / len(daily))))
    return out
