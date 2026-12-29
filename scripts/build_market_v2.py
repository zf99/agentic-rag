"""Build the market data of the v2 data set into a SQLite database.

    python scripts/build_market_v2.py                               # a new file, data/v2/market.db
    python scripts/build_market_v2.py --db <path> --into-existing   # add the objects to a database that exists

No network access. The inputs are the tracked snapshots in data/v2/prices:

    <TICKER>.csv, manifest.json   daily prices (scripts/download_prices.py)
    earnings_8k.json              Item 2.02 8-K filings (scripts/download_earnings_dates.py)

Objects, and nothing else, that this script creates and owns:

    prices_daily        table  one row per ticker and trading day: close, adj_close
    earnings_events     table  one row per Item 2.02 8-K, with the day the share price can react
    market_meta         table  price cutoff date, sources, download times, definitions
    earnings_reactions  view   one-day total returns of the stock, SPY and QQQ on each reaction day
    annual_returns      view   total return per ticker and calendar year

Every CREATE statement carries a comment inside it. The agent's SQL tool shows
the stored DDL to the model, so those comments are the documentation the model
reads; SQLite does not keep a comment placed before CREATE.

Without --into-existing the target must be absent or hold only these objects;
it is rebuilt and moved into place. With --into-existing the target must exist:
in one transaction the five objects are dropped if present and created again,
and no other table, view or row is touched. Running it twice gives the same
content. The v1 database data/financials.db is refused in both modes.

The reaction day is derived here, not in the download script, because it
depends on the trading calendar: the dates of SPY in the price files.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sqlite3
from bisect import bisect_left, bisect_right
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PRICES_DIR = PROJECT_ROOT / "data" / "v2" / "prices"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "v2" / "market.db"
V1_DB_PATH = PROJECT_ROOT / "data" / "financials.db"

EASTERN = ZoneInfo("America/New_York")
MARKET_OPEN = time(9, 30)
MARKET_CLOSE = time(16, 0)
CALENDAR_TICKER = "SPY"                  # its dates are the trading calendar
BENCHMARKS = ("SPY", "QQQ")
CSV_COLUMNS = ("date", "close", "adj_close")

# Dropped in this order (views first) and created in the order of SCHEMA.
OWN_OBJECTS = ("earnings_reactions", "annual_returns", "prices_daily", "earnings_events", "market_meta")

SCHEMA = (
    """
CREATE TABLE prices_daily (
    /* Daily closing prices in USD from Yahoo Finance: AAPL, MSFT, GOOGL and the funds SPY (S&P 500) and
       QQQ (Nasdaq-100), one row per ticker and trading day, the same days for all. close is restated for share
       splits only (a price level). adj_close is also adjusted for dividends: adj_close(b) / adj_close(a) - 1 is
       the total return from day a to day b. The data end at the price cutoff date (market_meta). */
    ticker TEXT NOT NULL,
    date TEXT NOT NULL,
    close REAL NOT NULL,
    adj_close REAL NOT NULL,
    PRIMARY KEY (ticker, date)
)""",
    """
CREATE TABLE earnings_events (
    /* One row per 8-K with Item 2.02 (results of operations) filed by AAPL, MSFT or GOOGL since 2019, from SEC
       EDGAR. accepted_at_et: when EDGAR accepted the filing, US Eastern time. timing: after_close (16:00 or
       later), before_open (before 09:30) or intraday. reaction_date: the first trading day whose close-to-close
       return can reflect the filing, which is the next trading day for after_close and the same day otherwise;
       NULL when it is after the price cutoff. fiscal_year, fiscal_quarter: the quarter reported, set only when
       is_regular_release = 1 (the quarterly earnings release; 0 is another Item 2.02 filing). */
    company_ticker TEXT NOT NULL,
    accession TEXT PRIMARY KEY,
    filed_date TEXT NOT NULL,
    accepted_at_et TEXT NOT NULL,
    timing TEXT NOT NULL CHECK (timing IN ('after_close', 'before_open', 'intraday')),
    reaction_date TEXT,
    fiscal_year INTEGER,
    fiscal_quarter INTEGER,
    is_regular_release INTEGER NOT NULL,
    source_url TEXT NOT NULL
)""",
    """
CREATE TABLE market_meta (
    /* Key and value text about the market data: price_cutoff_date (the last trading day in prices_daily),
       sources, download times in UTC, definitions, the reaction-day rule. */
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
)""",
    """
CREATE VIEW earnings_reactions AS
/* One row per earnings_events row whose reaction_date is in prices_daily. stock_return_pct, spy_return_pct and
   qqq_return_pct are close-to-close total returns on the reaction day in percent (adj_close on reaction_date /
   adj_close on previous_trading_date - 1); excess_vs_spy_pp is the stock's return minus SPY's in percentage
   points. Not rounded. A small sample, about four days per company and year: the figures describe what happened
   on those days. They do not establish that the release caused the move, and they support no forecast. */
WITH daily AS (
    SELECT ticker,
           date,
           LAG(date) OVER (PARTITION BY ticker ORDER BY date) AS previous_date,
           (adj_close / LAG(adj_close) OVER (PARTITION BY ticker ORDER BY date) - 1.0) * 100.0 AS return_pct
    FROM prices_daily
)
SELECT e.company_ticker,
       e.accession,
       e.fiscal_year,
       e.fiscal_quarter,
       e.is_regular_release,
       e.timing,
       e.reaction_date,
       stock.previous_date AS previous_trading_date,
       stock.return_pct AS stock_return_pct,
       spy.return_pct AS spy_return_pct,
       qqq.return_pct AS qqq_return_pct,
       stock.return_pct - spy.return_pct AS excess_vs_spy_pp
FROM earnings_events e
JOIN daily stock ON stock.ticker = e.company_ticker AND stock.date = e.reaction_date
JOIN daily spy ON spy.ticker = 'SPY' AND spy.date = e.reaction_date
JOIN daily qqq ON qqq.ticker = 'QQQ' AND qqq.date = e.reaction_date
WHERE stock.return_pct IS NOT NULL""",
    """
CREATE VIEW annual_returns AS
/* Total return in percent per ticker and calendar year (not fiscal year), from adj_close: from start_date, the
   last trading day of the previous year, to end_date, the last trading day of the year in the data.
   is_partial = 1: the data stop before the year's end and the figure is the return up to the price cutoff.
   Not rounded. */
WITH year_end AS (
    SELECT ticker,
           CAST(substr(date, 1, 4) AS INTEGER) AS year,
           MAX(date) AS end_date
    FROM prices_daily
    GROUP BY ticker, substr(date, 1, 4)
)
SELECT y.ticker,
       y.year,
       p.end_date AS start_date,
       y.end_date,
       (year_close.adj_close / year_open.adj_close - 1.0) * 100.0 AS total_return_pct,
       CASE WHEN y.end_date < date(y.year || '-12-31',
                                   CASE strftime('%w', y.year || '-12-31')
                                        WHEN '0' THEN '-2 days' WHEN '6' THEN '-1 days' ELSE '+0 days' END)
            THEN 1 ELSE 0 END AS is_partial
FROM year_end y
JOIN year_end p ON p.ticker = y.ticker AND p.year = y.year - 1
JOIN prices_daily year_open ON year_open.ticker = y.ticker AND year_open.date = p.end_date
JOIN prices_daily year_close ON year_close.ticker = y.ticker AND year_close.date = y.end_date""",
)

REACTION_DAY_RULE = (
    "Accepted by EDGAR at or after 16:00 US Eastern: the reaction day is the next trading day. Before 09:30: the "
    "same day. From 09:30 to before 16:00: the same day, timing 'intraday'. If the market was closed on the day of "
    "acceptance, the reaction day is the next trading day and the timing is never 'intraday'. Trading days are the "
    "dates of SPY in prices_daily. Early closes (13:00) are not modelled."
)
INTERPRETATION = (
    "Returns around earnings dates are a small sample of one-day moves. They describe what happened; they do not "
    "establish causes and support no forecast."
)


# ---- the reaction-day rule ---------------------------------------------------------

def reaction_day(accepted_at: datetime, trading_days: list[str]) -> tuple[str, str | None]:
    """(timing, reaction_date) for a filing accepted at `accepted_at`.

    accepted_at: a timezone-aware datetime; it is read in US Eastern time.
    trading_days: the trading calendar as 'YYYY-MM-DD' strings (any order).

    timing is 'after_close' at or after 16:00, 'before_open' before 09:30 and
    'intraday' in between. reaction_date is the first trading day whose
    close-to-close return can reflect the news:

    - after_close: the next trading day after the day of acceptance;
    - before_open or intraday on a trading day: that day;
    - any time on a day without trading (weekend, holiday): the next trading
      day, and a time between 09:30 and 16:00 counts as 'before_open', because
      there was no session for it to fall into.

    reaction_date is None when it would lie outside the calendar: it is not
    known yet (after the last day) or not covered (before the first).
    """
    if accepted_at.tzinfo is None:
        raise ValueError("accepted_at must carry a time zone")
    days = sorted(set(trading_days))
    local = accepted_at.astimezone(EASTERN)
    day, clock = local.date().isoformat(), local.time()
    timing = "after_close" if clock >= MARKET_CLOSE else "before_open" if clock < MARKET_OPEN else "intraday"
    if not days or not days[0] <= day <= days[-1]:
        return timing, None
    position = bisect_left(days, day)
    is_trading_day = days[position] == day
    if is_trading_day and timing != "after_close":
        return timing, day
    if not is_trading_day and timing == "intraday":
        timing = "before_open"
    following = bisect_right(days, day)
    return timing, days[following] if following < len(days) else None


# ---- inputs ------------------------------------------------------------------------

def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_price_csv(path: Path) -> list[tuple[str, float, float]]:
    with Path(path).open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = tuple(next(reader))
        if header != CSV_COLUMNS:
            raise ValueError(f"{path}: header {header}, expected {CSV_COLUMNS}")
        return [(day, float(close), float(adj_close)) for day, close, adj_close in reader]


def load_prices(prices_dir: Path) -> tuple[dict, dict[str, list[tuple[str, float, float]]]]:
    """(manifest, ticker -> rows). Every file must be the one the manifest describes."""
    manifest = json.loads((prices_dir / "manifest.json").read_text(encoding="utf-8"))
    series: dict[str, list[tuple[str, float, float]]] = {}
    problems = []
    for entry in manifest["files"]:
        path = prices_dir / Path(entry["file"]).name
        ticker = entry["ticker"]
        if sha256_of(path) != entry["sha256"]:
            problems.append(f"{path.name}: SHA-256 differs from the manifest")
            continue
        rows = read_price_csv(path)
        days = [row[0] for row in rows]
        if (len(rows), days[0], days[-1]) != (entry["rows"], entry["first_date"], entry["last_date"]):
            problems.append(f"{path.name}: rows or date range differ from the manifest")
        if days != sorted(set(days)):
            problems.append(f"{path.name}: dates are not strictly ascending")
        if any(not (close > 0 and adj_close > 0) for _day, close, adj_close in rows):
            problems.append(f"{path.name}: a price is not positive")
        series[ticker] = rows
    missing = [ticker for ticker in BENCHMARKS if ticker not in series]
    if missing:
        problems.append(f"no prices for {', '.join(missing)}")
    else:
        calendar_days = [row[0] for row in series[CALENDAR_TICKER]]
        for ticker, rows in series.items():
            if [row[0] for row in rows] != calendar_days:
                problems.append(f"{ticker}: trading dates differ from {CALENDAR_TICKER}")
        if manifest.get("price_cutoff_date") != calendar_days[-1]:
            problems.append("the manifest's price_cutoff_date is not the last date of the files")
    if problems:
        raise RuntimeError("The price files do not match their manifest; run scripts/download_prices.py again:\n  "
                           + "\n  ".join(problems))
    return manifest, series


def load_earnings(prices_dir: Path) -> dict:
    return json.loads((prices_dir / "earnings_8k.json").read_text(encoding="utf-8"))


def event_rows(earnings: dict, series: dict[str, list]) -> list[tuple]:
    """Rows of earnings_events, with timing and reaction_date from the trading calendar."""
    trading_days = [row[0] for row in series[CALENDAR_TICKER]]
    rows, problems = [], []
    for event in earnings["events"]:
        label = f"{event['ticker']} {event['accession']}"
        accepted = datetime.fromisoformat(event["accepted_at_et"])
        if accepted != datetime.fromisoformat(event["accepted_at_utc"].replace("Z", "+00:00")):
            problems.append(f"{label}: accepted_at_et and accepted_at_utc are different moments")
        if event["ticker"] not in series:
            problems.append(f"{label}: no prices for {event['ticker']}")
        regular = bool(event["is_regular_release"])
        if regular != (event["fiscal_year"] is not None and event["fiscal_quarter"] in (1, 2, 3, 4)):
            problems.append(f"{label}: a regular release needs a fiscal year and quarter, another filing has none")
        timing, reaction_date = reaction_day(accepted, trading_days)
        rows.append((event["ticker"], event["accession"], event["filed_date"], event["accepted_at_et"], timing,
                     reaction_date, event["fiscal_year"], event["fiscal_quarter"], int(regular), event["index_url"]))
    if len({row[1] for row in rows}) != len(rows):
        problems.append("an accession number appears twice")
    if problems:
        raise RuntimeError("earnings_8k.json is not usable:\n  " + "\n  ".join(problems))
    return rows


def meta_rows(manifest: dict, earnings: dict, series: dict[str, list]) -> list[tuple[str, str]]:
    """market_meta, from the files only: the same inputs always give the same rows."""
    calendar_days = [row[0] for row in series[CALENDAR_TICKER]]
    price_times = sorted(entry["downloaded_at"] for entry in manifest["files"])
    return [
        ("price_cutoff_date", calendar_days[-1]),
        ("price_first_date", calendar_days[0]),
        ("price_tickers", ", ".join(series)),
        ("price_trading_days", str(len(calendar_days))),
        ("price_source", manifest["source"]),
        ("price_source_url_pattern", manifest["url_pattern"]),
        ("price_downloaded_at_utc_first", price_times[0]),
        ("price_downloaded_at_utc_last", price_times[-1]),
        ("close_definition", manifest["columns"]["close"]),
        ("adj_close_definition", manifest["columns"]["adj_close"]),
        ("trading_calendar", f"The dates of {CALENDAR_TICKER} in prices_daily."),
        ("earnings_source", f"{earnings['source']}: form {earnings['filter']['form']} with Item "
                            f"{earnings['filter']['item']}"),
        ("earnings_source_url_pattern", earnings["url_pattern"]),
        ("earnings_downloaded_at_utc", earnings["downloaded_at"]),
        ("earnings_filed_from", earnings["filter"]["filed_from"]),
        ("earnings_filed_to", earnings["filter"]["filed_to"]),
        ("reaction_day_rule", REACTION_DAY_RULE),
        ("interpretation", INTERPRETATION),
    ]


# ---- writing -----------------------------------------------------------------------

def object_types(conn: sqlite3.Connection) -> dict[str, str]:
    """name -> 'table' or 'view' for every table and view the database holds."""
    return dict(conn.execute(
        "SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'"))


def write_objects(conn: sqlite3.Connection, price_rows: list[tuple], events: list[tuple],
                  meta: list[tuple[str, str]]) -> dict[str, int]:
    """Drop the five objects if present, create them and fill them, in one transaction. Returns row counts."""
    conn.isolation_level = None                # explicit transaction; DDL takes part in it
    conn.execute("BEGIN IMMEDIATE")
    try:
        existing = object_types(conn)
        for name in OWN_OBJECTS:
            if name in existing:
                conn.execute(f"DROP {existing[name].upper()} {name}")
        for statement in SCHEMA:
            conn.execute(statement)
        conn.executemany("INSERT INTO prices_daily VALUES (?, ?, ?, ?)", price_rows)
        conn.executemany("INSERT INTO earnings_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", events)
        conn.executemany("INSERT INTO market_meta VALUES (?, ?)", meta)
        counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in OWN_OBJECTS}
        first_day = min(row[1] for row in price_rows)       # no return on it: there is no day before
        with_return = sum(1 for event in events if event[5] is not None and event[5] > first_day)
        if counts["earnings_reactions"] != with_return:
            raise RuntimeError(f"earnings_reactions has {counts['earnings_reactions']} rows, but {with_return} "
                               "events have a reaction date with a previous trading day in the price data")
        tickers, years = conn.execute(
            "SELECT COUNT(DISTINCT ticker), COUNT(DISTINCT substr(date, 1, 4)) FROM prices_daily").fetchone()
        if counts["annual_returns"] != tickers * (years - 1):
            raise RuntimeError(f"annual_returns has {counts['annual_returns']} rows, expected {tickers * (years - 1)}")
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return counts


def build(db_path: Path = DEFAULT_DB_PATH, prices_dir: Path = DEFAULT_PRICES_DIR, into_existing: bool = False) -> dict:
    """Build the market objects into db_path; returns row counts and the price cutoff date."""
    db_path, prices_dir = Path(db_path), Path(prices_dir)
    if db_path.resolve() == V1_DB_PATH.resolve():
        raise ValueError("refusing to write to the v1 database data/financials.db")

    manifest, series = load_prices(prices_dir)
    earnings = load_earnings(prices_dir)
    price_rows = [(ticker, day, close, adj_close) for ticker, rows in series.items() for day, close, adj_close in rows]
    events = event_rows(earnings, series)
    meta = meta_rows(manifest, earnings, series)

    if into_existing:
        if not db_path.is_file():
            raise FileNotFoundError(f"{db_path} does not exist; --into-existing adds to a database that is there")
        conn = sqlite3.connect(db_path)
        try:
            counts = write_objects(conn, price_rows, events, meta)
        finally:
            conn.close()
    else:
        if db_path.exists():
            conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
            try:
                foreign = sorted(set(object_types(conn)) - set(OWN_OBJECTS))
            except sqlite3.DatabaseError as exc:
                raise ValueError(f"{db_path} exists and is not an SQLite database ({exc}); not replacing it") from exc
            finally:
                conn.close()
            if foreign:
                raise ValueError(f"{db_path} holds other tables or views ({', '.join(foreign[:5])}"
                                 f"{', ...' if len(foreign) > 5 else ''}); a rebuild would delete them. "
                                 "Use --into-existing to add the market data to it")
        db_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = db_path.with_name(db_path.name + ".building")
        if temporary.exists():
            temporary.unlink()
        try:
            conn = sqlite3.connect(temporary)
            try:
                counts = write_objects(conn, price_rows, events, meta)
            finally:
                conn.close()
            os.replace(temporary, db_path)
        finally:
            if temporary.exists():
                temporary.unlink()

    for name in sorted(counts):
        print(f"{name}: {counts[name]} rows")
    cutoff = dict(meta)["price_cutoff_date"]
    without = sum(1 for event in events if event[5] is None)
    print(f"Price cutoff {cutoff}; {len(events)} events, {without} without a reaction date in the price data.")
    print(f"Market data {'added to' if into_existing else 'written to'} {db_path}")
    return {"row_counts": counts, "price_cutoff_date": cutoff, "events_without_reaction_date": without}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build prices, earnings events and return views into SQLite")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Target database (default: data/v2/market.db)")
    parser.add_argument("--prices-dir", default=str(DEFAULT_PRICES_DIR),
                        help="Directory with the price CSV files, manifest.json and earnings_8k.json")
    parser.add_argument("--into-existing", action="store_true",
                        help="Add the objects to an existing database; only its own five objects are replaced")
    args = parser.parse_args(argv)
    build(db_path=Path(args.db), prices_dir=Path(args.prices_dir), into_existing=args.into_existing)


if __name__ == "__main__":
    main()
