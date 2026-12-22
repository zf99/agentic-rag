"""Checks on the market data of the v2 data set: data/v2/prices and scripts/build_market_v2.py.

Offline and quick: network connections are refused for this module, and the
database is built into pytest's temporary directory from the tracked snapshot
files. The two download scripts are run against stand-ins for their sources
that serve the tracked data back, so their logic is covered without a request.

What is covered:
- the price files are the ones the manifest describes (rows, dates, SHA-256,
  source, download time);
- every symbol has one row per session of the New York Stock Exchange from
  2018-12-31 to the cutoff: nothing missing, nothing twice, the same dates for
  all five, no gap longer than five calendar days, no non-positive price;
- Apple's 4-for-1 and Alphabet's 20-for-1 split are not visible as jumps, and
  adj_close is close adjusted for the dividends recorded in the manifest;
- the earnings snapshot: four releases per company and year, the two other
  Item 2.02 filings flagged, consecutive fiscal quarters, Eastern times;
- the reaction-day rule on synthetic timestamps;
- the database: objects, columns, comments, one annual return and one earnings
  reaction recomputed by hand from the CSV files, every row of both views
  recomputed in Python;
- --into-existing leaves other tables alone and can be repeated; the build is
  deterministic and refuses the v1 database, a database with other tables, and
  price files that differ from their manifest.

Figures that a later download changes (the cutoff, the row count, the number
of events) are derived from the snapshot or given as a lower bound. History
that cannot change is pinned: the first date, trading days per completed year,
the releases of 2019 to 2026.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import socket
import sqlite3
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = PROJECT_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.append(str(SCRIPTS))          # the data scripts import each other as top-level modules

import build_market_v2 as market  # noqa: E402
import download_earnings_dates as earnings_script  # noqa: E402
import download_prices as prices  # noqa: E402
import filings_v2  # noqa: E402

PRICES = PROJECT_ROOT / "data" / "v2" / "prices"
MARKET_DB = PROJECT_ROOT / "data" / "v2" / "market.db"
NOTES = PROJECT_ROOT / "docs" / "phase3_prices_notes.md"
SYMBOLS = ("AAPL", "MSFT", "GOOGL", "SPY", "QQQ")
COMPANIES = ("AAPL", "MSFT", "GOOGL")
EASTERN = ZoneInfo("America/New_York")
UTC = timezone.utc

UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
ACCESSION = re.compile(r"^\d{10}-\d{2}-\d{6}$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")

FIRST_DATE = "2018-12-31"                   # the last trading day of 2018
# Sessions of the New York Stock Exchange in each completed year.
TRADING_DAYS = {"2019": 252, "2020": 253, "2021": 252, "2022": 251, "2023": 250, "2024": 252, "2025": 250}
# Item 2.02 8-K filings that are not a quarterly release: Apple's letter to investors of
# 2019-01-02 and Alphabet's notice of 2023-04-20 about reporting changes.
OTHER_FILINGS = {("AAPL", "2019"): "0000320193-19-000002", ("GOOGL", "2023"): "0001652044-23-000034"}
FIRST_QUARTER_REPORTED = {"AAPL": (2019, 1), "MSFT": (2019, 2), "GOOGL": (2018, 4)}

TABLE_COLUMNS = {
    "prices_daily": [("ticker", "TEXT"), ("date", "TEXT"), ("close", "REAL"), ("adj_close", "REAL")],
    "earnings_events": [("company_ticker", "TEXT"), ("accession", "TEXT"), ("filed_date", "TEXT"),
                        ("accepted_at_et", "TEXT"), ("timing", "TEXT"), ("reaction_date", "TEXT"),
                        ("fiscal_year", "INTEGER"), ("fiscal_quarter", "INTEGER"),
                        ("is_regular_release", "INTEGER"), ("source_url", "TEXT")],
    "market_meta": [("key", "TEXT"), ("value", "TEXT")],
}
VIEW_COLUMNS = {
    "earnings_reactions": ["company_ticker", "accession", "fiscal_year", "fiscal_quarter", "is_regular_release",
                           "timing", "reaction_date", "previous_trading_date", "stock_return_pct",
                           "spy_return_pct", "qqq_return_pct", "excess_vs_spy_pp"],
    "annual_returns": ["ticker", "year", "start_date", "end_date", "total_return_pct", "is_partial"],
}


# ---- helpers ------------------------------------------------------------------------

@pytest.fixture(scope="module", autouse=True)
def no_network():
    """Nothing in this module may reach the network, the module's own fixtures included."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("tests/test_market_v2.py must not open a network connection")

    patch = pytest.MonkeyPatch()
    patch.setattr(socket.socket, "connect", refuse)
    patch.setattr(socket, "create_connection", refuse)
    yield
    patch.undo()


def read_only(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contents(path: Path, only: tuple[str, ...] | None = None, without: tuple[str, ...] = ()) -> dict:
    """The DDL and the rows of the tables and views of a database (all, `only` some, or all `without` some)."""
    conn = read_only(path)
    try:
        schema = [tuple(row) for row in conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name")]
        schema = [row for row in schema if (only is None or row[2] in only) and row[2] not in without]
        tables = {name: sorted((tuple(row) for row in conn.execute(f"SELECT * FROM {name}")), key=repr)
                  for kind, name, _table, _sql in schema if kind in ("table", "view")}
    finally:
        conn.close()
    return {"schema": schema, "tables": tables}


def sessions_by_rule(first: str, last: str) -> list[str]:
    """Every weekday from first to last that is not a full-day closure of the exchange."""
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    closed: dict[date, str] = {}
    for year in range(start.year, end.year + 1):
        closed.update(prices.nyse_holidays(year))
    days, day = [], start
    while day <= end:
        if day.weekday() < 5 and day not in closed and day.isoformat() not in prices.SPECIAL_CLOSURES:
            days.append(day.isoformat())
        day += timedelta(days=1)
    return days


def eastern(day: str, clock: str) -> datetime:
    return datetime.combine(date.fromisoformat(day), time.fromisoformat(clock), tzinfo=EASTERN)


@pytest.fixture(scope="module")
def manifest() -> dict:
    return json.loads((PRICES / "manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def series() -> dict[str, list[tuple[str, float, float]]]:
    return {ticker: market.read_price_csv(PRICES / f"{ticker}.csv") for ticker in SYMBOLS}


@pytest.fixture(scope="module")
def snapshot() -> dict:
    return json.loads((PRICES / "earnings_8k.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def trading_days(series) -> list[str]:
    return [row[0] for row in series["SPY"]]


@pytest.fixture(scope="module")
def built_path(tmp_path_factory) -> Path:
    """The market database, built from the tracked files into a temporary directory."""
    path = tmp_path_factory.mktemp("market") / "market.db"
    market.build(db_path=path)
    return path


@pytest.fixture(scope="module")
def built(built_path):
    conn = read_only(built_path)
    yield conn
    conn.close()


# ---- price files ---------------------------------------------------------------------

def test_manifest_describes_every_price_file(manifest):
    files = sorted(path.name for path in PRICES.iterdir() if not path.name.startswith("."))
    assert files == sorted([*(f"{ticker}.csv" for ticker in SYMBOLS), "earnings_8k.json", "manifest.json"])
    assert [entry["ticker"] for entry in manifest["files"]] == list(SYMBOLS)
    assert manifest["source"] == "Yahoo Finance chart API (v8)"
    assert set(manifest["columns"]) == {"date", "close", "adj_close"}
    for entry in manifest["files"]:
        path = PRICES / f"{entry['ticker']}.csv"
        assert entry["file"] == f"data/v2/prices/{entry['ticker']}.csv"
        assert entry["sha256"] == sha256_of(path), f"{path.name} is not the file the manifest describes"
        rows = market.read_price_csv(path)
        assert (entry["rows"], entry["first_date"], entry["last_date"]) == (len(rows), rows[0][0], rows[-1][0])
        assert entry["source"] == manifest["source"] and UTC_TIME.match(entry["downloaded_at"])
        url = urlsplit(entry["url"])
        assert (url.scheme, url.netloc, url.path) == (
            "https", "query1.finance.yahoo.com", f"/v8/finance/chart/{entry['ticker']}")
        assert set(parse_qs(url.query)) == {"period1", "period2", "interval", "events"}, "no key, no identity"
    assert manifest["price_cutoff_date"] == manifest["files"][0]["last_date"]
    assert manifest["user_agent"] == prices.USER_AGENT and "@" not in prices.USER_AGENT


def test_row_counts_and_date_range(series, manifest):
    """One row per exchange session from the last trading day of 2018 to the cutoff, for every symbol."""
    cutoff = manifest["price_cutoff_date"]
    sessions = sessions_by_rule(FIRST_DATE, cutoff)
    assert len(sessions) >= 2005 and cutoff >= "2026-12-21", "a later snapshot can only be longer"
    per_year = Counter(day[:4] for day in sessions)
    assert {year: per_year[year] for year in TRADING_DAYS} == TRADING_DAYS
    for ticker in SYMBOLS:
        days = [row[0] for row in series[ticker]]
        assert (days[0], days[-1], len(days)) == (FIRST_DATE, cutoff, len(sessions)), ticker
        assert days == sessions, f"{ticker}: a session is missing or a row is on a closed day"


def test_no_duplicate_dates_and_identical_calendars(series, trading_days):
    for ticker in SYMBOLS:
        days = [row[0] for row in series[ticker]]
        assert len(set(days)) == len(days), f"{ticker} has a date twice"
        assert days == sorted(days), f"{ticker} is not in date order"
        assert days == trading_days, f"{ticker} and SPY have different trading dates"


def test_calendar_has_the_known_closures_and_sessions(trading_days):
    """Dates written out by hand, so the calendar is not only compared with the script's own rules."""
    days = set(trading_days)
    closed = [
        "2019-04-19", "2020-04-10", "2021-04-02", "2022-04-15", "2023-04-07", "2024-03-29", "2025-04-18",
        "2026-04-03",                                       # Good Friday
        "2020-07-03", "2021-07-05", "2026-07-03",           # Independence Day on a Saturday, a Sunday, a Saturday
        "2021-12-24", "2022-12-26",                         # Christmas Day on a Saturday and on a Sunday
        "2022-06-20", "2023-06-19",                         # Juneteenth, an exchange holiday from 2022
        "2023-01-02",                                       # New Year's Day on a Sunday
        "2023-11-23", "2026-11-26",                         # Thanksgiving
        "2025-01-09",                                       # day of mourning for President Carter
    ]
    open_days = [
        "2021-12-31",                                       # New Year's Day 2022 was a Saturday: Friday stays open
        "2021-06-18",                                       # Juneteenth was not yet an exchange holiday
        "2019-12-24", "2023-11-24",                         # early closes are sessions
        "2020-03-16",
    ]
    assert [day for day in closed if day in days] == []
    assert [day for day in open_days if day not in days] == []


def test_no_gap_longer_than_five_calendar_days(trading_days):
    parsed = [date.fromisoformat(day) for day in trading_days]
    longest = max((later - earlier).days for earlier, later in zip(parsed, parsed[1:]))
    assert longest <= 5, "the longest so far is four days: a weekend with a holiday on the Friday or the Monday"


def test_prices_are_positive_numbers(series):
    for ticker, rows in series.items():
        for day, close, adj_close in rows:
            assert close > 0 and adj_close > 0, (ticker, day)
            assert adj_close <= close * (1 + 1e-6), f"{ticker} {day}: dividends only lower earlier adjusted prices"


def test_the_two_splits_are_not_visible_as_jumps(series, manifest):
    splits = {(entry["ticker"], split["date"]): split["ratio"]
              for entry in manifest["files"] for split in entry["splits"]}
    assert splits[("AAPL", "2020-08-31")] == "4:1" and splits[("GOOGL", "2022-07-18")] == "20:1"
    assert prices.EXPECTED_SPLITS.items() <= splits.items()
    for (ticker, day), unadjusted in ((("AAPL", "2020-08-31"), -0.75), (("GOOGL", "2022-07-18"), -0.95)):
        rows = series[ticker]
        index = [row[0] for row in rows].index(day)
        for column, name in ((1, "close"), (2, "adj_close")):
            change = rows[index][column] / rows[index - 1][column] - 1.0
            assert abs(change) < 0.05, f"{ticker} {name} moves {change:+.1%} on the split date"
            assert abs(change - unadjusted) > 0.5
    # and no other day looks like a split either: the largest one-day move in the files is about 15.5%
    for ticker, rows in series.items():
        for column in (1, 2):
            largest = max(abs(rows[i][column] / rows[i - 1][column] - 1.0) for i in range(1, len(rows)))
            assert largest < prices.MAX_ONE_DAY_MOVE, ticker


def test_adj_close_is_close_adjusted_for_the_dividends_in_the_manifest(series, manifest):
    for entry in manifest["files"]:
        ticker, rows, dividends = entry["ticker"], series[entry["ticker"]], entry["dividends"]
        assert dividends, f"{ticker} pays dividends; without them adj_close could not differ from close"
        rebuilt = prices.recompute_adj_close(rows, dividends)
        worst = max(abs(row[2] / value - 1.0) for row, value in zip(rows, rebuilt))
        assert worst < 1e-5, f"{ticker}: adj_close is not close adjusted for the recorded dividends ({worst:.1e})"

        # By hand for the latest dividend: the day before it goes ex carries that one adjustment and no other.
        days = [row[0] for row in rows]
        if any(dividend["ex_date"] > days[-1] for dividend in dividends):
            continue                                        # a dividend announced beyond the cutoff also adjusts
        latest = dividends[-1]
        index = days.index(latest["ex_date"])
        _day, close_before, adj_before = rows[index - 1]
        assert adj_before / close_before == pytest.approx(1.0 - latest["amount"] / close_before, abs=1e-6), ticker
        assert all(row[2] == row[1] for row in rows[index:]), f"{ticker}: nothing to adjust from the ex-date on"


def test_exchange_holiday_rules():
    assert prices.easter_sunday(2024) == date(2024, 3, 31) and prices.easter_sunday(2026) == date(2026, 4, 5)
    assert prices.nyse_holidays(2026) == {
        date(2026, 1, 1): "New Year's Day", date(2026, 1, 19): "Martin Luther King Jr. Day",
        date(2026, 2, 16): "Washington's Birthday", date(2026, 4, 3): "Good Friday",
        date(2026, 5, 25): "Memorial Day", date(2026, 6, 19): "Juneteenth",
        date(2026, 7, 3): "Independence Day", date(2026, 9, 7): "Labor Day",
        date(2026, 11, 26): "Thanksgiving Day", date(2026, 12, 25): "Christmas Day",
    }
    assert "Juneteenth" not in prices.nyse_holidays(2021).values()
    assert "New Year's Day" not in prices.nyse_holidays(2022).values(), "January 1, 2022 was a Saturday"
    assert date(2021, 12, 31) not in prices.nyse_holidays(2021)
    unexplained = prices.compare_with_holiday_rules(["2024-01-02", "2024-01-03", "2024-01-05"])
    assert unexplained["unexplained_closures"] == ["2024-01-04"]
    weekend = prices.compare_with_holiday_rules(["2024-01-05", "2024-01-06", "2024-01-08"])
    assert weekend["unexpected_sessions"] == {"2024-01-06": "weekend"}


def test_prices_are_written_as_the_shortest_text_that_keeps_the_single_precision_value():
    assert prices.price_text(prices.as_single(39.435)) == "39.435"          # arrives as 39.435001373291016
    assert prices.price_text(prices.as_single(731.48)) == "731.48"
    assert prices.price_text(prices.as_single(37.365845)) == "37.365845"
    assert prices.price_text(0.1) == "0.1", "a value that is not single precision keeps every digit"
    for text in ("39.435", "70.605705", "124.8075", "222.5261"):
        assert prices.as_single(float(prices.price_text(prices.as_single(float(text))))) == prices.as_single(float(text))


def test_todays_bar_is_kept_only_after_the_close_has_settled():
    rows = [("2018-12-28", 1.0, 1.0), ("2018-12-31", 2.0, 2.0), ("2019-01-02", 3.0, 3.0), ("2019-01-03", 4.0, 4.0)]
    during_session = eastern("2019-01-03", "12:00").astimezone(UTC)
    kept, notes = prices.trim_rows("TEST", rows, 2019, during_session)
    assert [row[0] for row in kept] == ["2018-12-31", "2019-01-02"] and "before 16:30" in notes[0]
    after_close = eastern("2019-01-03", "16:45").astimezone(UTC)
    kept, notes = prices.trim_rows("TEST", rows, 2019, after_close)
    assert [row[0] for row in kept] == ["2018-12-31", "2019-01-02", "2019-01-03"] and notes == []
    with pytest.raises(prices.CheckFailed, match="not the year's last weekday"):
        prices.trim_rows("TEST", rows[:1] + rows[2:], 2019, after_close)
    with pytest.raises(prices.CheckFailed, match="no price"):
        prices.trim_rows("TEST", rows[:2] + [("2019-01-02", None, None)], 2019, after_close)


# ---- the price download, against a stand-in for the source ----------------------------

class FakeResponse:
    def __init__(self, payload, content_type: str = "application/json;charset=utf-8", status_code: int = 200):
        self.payload, self.status_code = payload, status_code
        self.headers = {"Content-Type": content_type}
        self.content = json.dumps(payload).encode("utf-8")

    def json(self):
        return self.payload


class FakeYahoo:
    """Stands in for requests.Session and serves chart responses built from the tracked files."""

    def __init__(self, payloads: dict, content_type: str = "application/json;charset=utf-8"):
        self.payloads, self.content_type = payloads, content_type
        self.headers: dict[str, str] = {}
        self.urls: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def get(self, url: str, timeout=None):
        self.urls.append(url)
        return FakeResponse(self.payloads[urlsplit(url).path.rsplit("/", 1)[-1]], self.content_type)


def chart_payload(entry: dict, rows: list[tuple[str, float, float]]) -> dict:
    """The tracked rows of one symbol in the layout of the chart endpoint (single-precision values)."""
    def stamp(day: str) -> int:
        return int(eastern(day, "09:30").timestamp())

    return {"chart": {"error": None, "result": [{
        "meta": {"symbol": entry["ticker"], "dataGranularity": "1d", "currency": "USD",
                 "exchangeTimezoneName": "America/New_York", "fullExchangeName": entry["exchange"],
                 "instrumentType": entry["instrument_type"], "longName": entry["name"]},
        "timestamp": [stamp(day) for day, _close, _adj in rows],
        "indicators": {"quote": [{"close": [prices.as_single(close) for _day, close, _adj in rows]}],
                       "adjclose": [{"adjclose": [prices.as_single(adj) for _day, _close, adj in rows]}]},
        "events": {
            "splits": {str(stamp(split["date"])): {"date": stamp(split["date"]), "numerator": split["numerator"],
                                                   "denominator": split["denominator"]}
                       for split in entry["splits"]},
            "dividends": {str(stamp(dividend["ex_date"])): {"date": stamp(dividend["ex_date"]),
                                                            "amount": dividend["amount"]}
                          for dividend in entry["dividends"]},
        },
    }]}}


@pytest.fixture
def yahoo_payloads(manifest, series) -> dict:
    return {entry["ticker"]: chart_payload(entry, series[entry["ticker"]]) for entry in manifest["files"]}


def test_price_download_reproduces_the_tracked_files_with_one_polite_request_per_symbol(
        manifest, yahoo_payloads, monkeypatch, tmp_path, capsys):
    source = FakeYahoo(yahoo_payloads)
    pauses: list[float] = []
    monkeypatch.setattr(prices.requests, "Session", lambda: source)
    monkeypatch.setattr(prices.time, "sleep", pauses.append)

    written = prices.download_prices(out_dir=tmp_path, pause_seconds=0.0)
    capsys.readouterr()

    assert [urlsplit(url).path.rsplit("/", 1)[-1] for url in source.urls] == list(SYMBOLS), "one request per symbol"
    assert all(urlsplit(url).netloc == "query1.finance.yahoo.com" for url in source.urls)
    assert len(pauses) == len(SYMBOLS) - 1 and min(pauses) >= 1.0, "at least a second between requests, always"
    assert source.headers["User-Agent"] == prices.USER_AGENT and "@" not in source.headers["User-Agent"]

    assert sorted(path.name for path in tmp_path.iterdir()) == sorted([*(f"{t}.csv" for t in SYMBOLS), "manifest.json"])
    for ticker in SYMBOLS:
        assert (tmp_path / f"{ticker}.csv").read_bytes() == (PRICES / f"{ticker}.csv").read_bytes(), ticker
    assert written == json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert written["checks"] == manifest["checks"], "the checks stored in the manifest can be repeated"
    for key in ("dataset", "description", "source", "url_pattern", "user_agent", "columns", "number_format",
                "price_cutoff_date"):
        assert written[key] == manifest[key], f"{key}: the tracked manifest is not what the script writes now"
    same = ("ticker", "name", "instrument_type", "exchange", "rows", "first_date", "last_date", "sha256",
            "splits", "dividends", "notes")
    for new, old in zip(written["files"], manifest["files"]):
        assert {key: new[key] for key in same} == {key: old[key] for key in same}


def test_price_download_stops_at_a_browser_check_and_writes_nothing(yahoo_payloads, monkeypatch, tmp_path):
    """A page instead of JSON (a login wall, a key request, a browser check) is an error, not something to parse."""
    source = FakeYahoo(yahoo_payloads, content_type="text/html; charset=utf-8")
    monkeypatch.setattr(prices.requests, "Session", lambda: source)
    monkeypatch.setattr(prices.time, "sleep", lambda _seconds: None)
    with pytest.raises(prices.SourceUnavailable, match="do not work around it"):
        prices.download_prices(out_dir=tmp_path)
    assert len(source.urls) == 1 and list(tmp_path.iterdir()) == []


def test_price_download_writes_nothing_when_a_check_fails(yahoo_payloads, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(prices.time, "sleep", lambda _seconds: None)

    def run(payloads: dict) -> None:
        monkeypatch.setattr(prices.requests, "Session", lambda: FakeYahoo(payloads))
        prices.download_prices(out_dir=tmp_path)

    def changed(ticker: str, change) -> dict:
        payloads = json.loads(json.dumps(yahoo_payloads))
        change(payloads[ticker]["chart"]["result"][0])
        return payloads

    def drop_a_day(result: dict) -> None:
        for values in (result["timestamp"], result["indicators"]["quote"][0]["close"],
                       result["indicators"]["adjclose"][0]["adjclose"]):
            del values[1000]

    def undo_the_split_adjustment(result: dict) -> None:
        split_day = int(eastern("2020-08-31", "09:30").timestamp())
        closes = result["indicators"]["quote"][0]["close"]
        for index, stamp in enumerate(result["timestamp"]):
            if stamp < split_day:
                closes[index] = prices.as_single(closes[index] * 4)

    def a_negative_price(result: dict) -> None:
        result["indicators"]["quote"][0]["close"][500] = -1.0

    def without_one_session_everywhere() -> dict:
        payloads = json.loads(json.dumps(yahoo_payloads))
        for payload in payloads.values():
            drop_a_day(payload["chart"]["result"][0])
        return payloads

    with pytest.raises(prices.CheckFailed, match="trading dates differ"):
        run(changed("MSFT", drop_a_day))
    with pytest.raises(prices.CheckFailed, match="no exchange holiday explains"):
        run(without_one_session_everywhere())                 # the symbols agree, the calendar does not
    with pytest.raises(prices.CheckFailed, match="split of 2020-08-31 shows in close"):
        run(changed("AAPL", undo_the_split_adjustment))
    with pytest.raises(prices.CheckFailed, match="non-positive"):
        run(changed("QQQ", a_negative_price))
    capsys.readouterr()
    assert list(tmp_path.iterdir()) == []


# ---- earnings releases -----------------------------------------------------------------

def test_earnings_snapshot_records_its_source(snapshot):
    assert snapshot["source"] == "SEC EDGAR submissions API"
    assert UTC_TIME.match(snapshot["downloaded_at"])
    assert (snapshot["filter"]["form"], snapshot["filter"]["item"], snapshot["filter"]["filed_from"]) == (
        "8-K", "2.02", "2019-01-01")
    assert snapshot["filter"]["filed_to"] >= "2026-12-22"
    assert {source["ticker"] for source in snapshot["sources"]} == set(COMPANIES)
    for source in snapshot["sources"]:
        assert source["cik"] == filings_v2.CIKS[source["ticker"]]
        assert source["url"].startswith(f"https://data.sec.gov/submissions/CIK{source['cik']}")
        assert UTC_TIME.match(source["downloaded_at"]) and SHA256.match(source["response_sha256"])
    for ticker in COMPANIES:
        reach = min(source["filing_from"] for source in snapshot["sources"] if source["ticker"] == ticker)
        assert reach <= "2019-01-01", f"the filing lists of {ticker} do not reach back to the start date"


def test_every_event_is_an_item_2_02_8k_with_its_acceptance_time_in_eastern_time(snapshot):
    events = snapshot["events"]
    assert len({event["accession"] for event in events}) == len(events) >= 98
    for event in events:
        assert event["form"] == "8-K" and "2.02" in event["items"], event["accession"]
        assert snapshot["filter"]["filed_from"] <= event["filed_date"] <= snapshot["filter"]["filed_to"]
        assert event["cik"] == filings_v2.CIKS[event["ticker"]] and ACCESSION.match(event["accession"])
        assert event["index_url"] == (
            f"https://www.sec.gov/Archives/edgar/data/{int(event['cik'])}/{event['accession'].replace('-', '')}/"
            f"{event['accession']}-index.htm")
        accepted = datetime.fromisoformat(event["accepted_at_et"])
        assert accepted == datetime.fromisoformat(event["accepted_at_utc"].replace("Z", "+00:00"))
        assert accepted.utcoffset() == accepted.astimezone(EASTERN).utcoffset(), "the offset of New York on that day"
        if event["filed_date"] < "2027":
            assert accepted.date().isoformat() == event["filed_date"], "so far the filing date is the Eastern date"


def test_four_releases_per_company_and_year_and_two_other_filings(snapshot):
    events = snapshot["events"]
    filed = Counter((event["ticker"], event["filed_date"][:4]) for event in events)
    regular = Counter((event["ticker"], event["filed_date"][:4]) for event in events if event["is_regular_release"])
    for ticker in COMPANIES:
        for year in map(str, range(2019, 2027)):
            assert regular[(ticker, year)] == 4, (ticker, year)
            assert filed[(ticker, year)] == 4 + ((ticker, year) in OTHER_FILINGS), (ticker, year)
            assert snapshot["counts_by_filing_year"][ticker][year] == {
                "item_2_02_8k": filed[(ticker, year)], "regular_releases": 4}

    by_accession = {event["accession"]: event for event in events}
    flagged = {event["accession"] for event in events
               if not event["is_regular_release"] and event["filed_date"] < "2027"}
    assert flagged == set(OTHER_FILINGS.values())
    for accession in flagged:
        event = by_accession[accession]
        assert event["fiscal_year"] is None and event["fiscal_quarter"] is None and event["periodic_report"] is None
    assert "2 days after" in by_accession["0000320193-19-000002"]["note"]
    assert "0001652044-23-000041" in by_accession["0001652044-23-000034"]["note"]
    release = by_accession["0001652044-23-000041"]            # Alphabet's release of 2023-04-25, five days later
    assert (release["is_regular_release"], release["fiscal_year"], release["fiscal_quarter"]) == (True, 2023, 1)
    assert release["periodic_report"]["form"] == "10-Q" and release["fiscal_period_end"] == "2023-03-31"


def test_releases_report_consecutive_quarters_confirmed_by_the_periodic_reports(snapshot):
    for ticker in COMPANIES:
        releases = [event for event in snapshot["events"] if event["ticker"] == ticker and event["is_regular_release"]]
        assert (releases[0]["fiscal_year"], releases[0]["fiscal_quarter"]) == FIRST_QUARTER_REPORTED[ticker]
        numbered = [event["fiscal_year"] * 4 + event["fiscal_quarter"] for event in releases]
        assert numbered == list(range(numbered[0], numbered[0] + len(numbered))), f"{ticker}: a quarter is missing"
        for event in releases:
            assert 14 <= event["days_after_quarter_month_end"] <= 60 and event["note"] is None
            report = event["periodic_report"]
            if report is None:
                assert event is releases[-1], "only the newest release can be ahead of its 10-Q or 10-K"
                continue
            assert report["form"] == ("10-K" if event["fiscal_quarter"] == 4 else "10-Q")
            period_end = date.fromisoformat(event["fiscal_period_end"])
            month_end = date.fromisoformat(event["quarter_month_end_before_release"])
            assert abs((period_end - month_end).days) <= 7, event["accession"]
            assert datetime.fromisoformat(report["accepted_at_et"]) >= datetime.fromisoformat(event["accepted_at_et"])
    by_accession = {event["accession"]: event for event in snapshot["events"]}
    apple = by_accession["0000320193-26-000024"]              # accepted 2026-11-02 16:30:23 Eastern
    assert (apple["fiscal_year"], apple["fiscal_quarter"], apple["fiscal_period_end"]) == (2026, 4, "2026-09-26")
    assert apple["accepted_at_et"] == "2026-11-02T16:30:23-05:00"


def test_fiscal_quarter_before_a_release_day():
    quarter = earnings_script.fiscal_quarter_before
    assert quarter("AAPL", date(2019, 1, 29)) == (2019, 1, date(2018, 12, 31))      # year ends late September
    assert quarter("AAPL", date(2026, 11, 2)) == (2026, 4, date(2026, 9, 30))
    assert quarter("AAPL", date(2019, 4, 30)) == (2019, 2, date(2019, 3, 31))
    assert quarter("MSFT", date(2019, 7, 18)) == (2019, 4, date(2019, 6, 30))       # year ends June 30
    assert quarter("MSFT", date(2026, 10, 28)) == (2027, 1, date(2026, 9, 30))
    assert quarter("MSFT", date(2026, 1, 28)) == (2026, 2, date(2025, 12, 31))
    assert quarter("GOOGL", date(2019, 2, 4)) == (2018, 4, date(2018, 12, 31))      # calendar year
    assert quarter("GOOGL", date(2023, 4, 25)) == (2023, 1, date(2023, 3, 31))
    assert quarter("GOOGL", date(2024, 1, 1)) == (2023, 4, date(2023, 12, 31))
    assert quarter("GOOGL", date(2023, 12, 31)) == (2023, 3, date(2023, 9, 30)), "a quarter that ended before the day"


def test_acceptance_time_is_converted_from_utc_to_eastern():
    to_eastern = earnings_script.to_eastern
    assert to_eastern("2026-11-02T21:30:23.000Z").isoformat() == "2026-11-02T16:30:23-05:00"    # winter
    assert to_eastern("2020-07-30T22:55:04.000Z").isoformat() == "2020-07-30T18:55:04-04:00"    # summer
    assert to_eastern("2021-03-02T01:30:00.000Z").isoformat() == "2021-03-01T20:30:00-05:00"    # the evening before
    with pytest.raises(ValueError, match="does not end in Z"):
        to_eastern("2026-11-02T16:30:23")


def filing_row(accession: str, accepted_utc: str, form: str = "8-K", items: str = "2.02,9.01",
               report_date: str | None = None, filed: str | None = None) -> dict:
    return {"accessionNumber": accession, "filingDate": filed or accepted_utc[:10],
            "reportDate": report_date or accepted_utc[:10], "acceptanceDateTime": accepted_utc, "form": form,
            "items": items, "primaryDocument": "document.htm"}


def test_the_release_is_the_item_2_02_filing_closest_before_the_periodic_report():
    """The first quarter of 2023 of a calendar-year company, with four Item 2.02 filings."""
    filings = [
        filing_row("0000000001-23-000001", "2023-04-02T20:05:00.000Z"),     # two days after the quarter end
        filing_row("0000000001-23-000002", "2023-04-20T20:24:04.000Z"),     # in the window, not the closest
        filing_row("0000000001-23-000003", "2023-04-25T20:01:48.000Z"),     # the release
        filing_row("0000000001-23-000004", "2023-04-27T20:10:00.000Z"),     # after the 10-Q
    ]
    report = filing_row("0000000001-23-000010", "2023-04-26T00:15:00.000Z", form="10-Q", items="",
                        report_date="2023-03-31", filed="2023-04-26")
    events = earnings_script.describe_events("GOOGL", "0001652044", filings, [report])
    assert [event["is_regular_release"] for event in events] == [False, False, True, False]
    assert [(event["fiscal_year"], event["fiscal_quarter"]) for event in events] == [
        (None, None), (None, None), (2023, 1), (None, None)]
    assert events[2]["fiscal_period_end"] == "2023-03-31" and events[2]["note"] is None
    assert events[2]["periodic_report"] == {"form": "10-Q", "accession": "0000000001-23-000010",
                                            "filed_date": "2023-04-26", "accepted_at_et": "2023-04-25T20:15:00-04:00"}
    assert "2 days after" in events[0]["note"]
    assert "0000000001-23-000003" in events[1]["note"] and "closer to the 10-Q" in events[1]["note"]
    assert "after the 10-Q" in events[3]["note"]

    # Before the 10-Q is on EDGAR, the last filing in the window is taken and stays unconfirmed.
    events = earnings_script.describe_events("GOOGL", "0001652044", filings[:3], [])
    assert [event["is_regular_release"] for event in events] == [False, False, True]
    assert events[2]["periodic_report"] is None and events[2]["fiscal_period_end"] is None


class FakeEdgar:
    """Stands in for sec_http.PoliteSession: serves the pages it was given and counts the requests."""

    def __init__(self, pages: dict):
        self.pages, self.urls, self.request_count = pages, [], 0

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def edgar_pages(snapshot: dict) -> dict:
    """The submissions API as it would answer for the tracked events, split over a recent and an older page.

    Per company: the Item 2.02 filings and the 10-Q and 10-K reports of the
    snapshot, plus filings the script must leave out, plus a page that ends
    before 2019 and must not be requested (it is not served).
    """
    keys = ("accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "form", "items", "primaryDocument")

    def columns(rows: list[dict]) -> dict:
        return {key: [row[key] for row in rows] for key in keys}

    def utc(eastern_text: str) -> str:
        return datetime.fromisoformat(eastern_text).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    pages = {}
    for ticker, cik in filings_v2.CIKS.items():
        rows = []
        for event in snapshot["events"]:
            if event["ticker"] != ticker:
                continue
            rows.append({"accessionNumber": event["accession"], "filingDate": event["filed_date"],
                         "reportDate": event["report_date"], "acceptanceDateTime": utc(event["accepted_at_et"]),
                         "form": "8-K", "items": ",".join(event["items"]),
                         "primaryDocument": event["primary_document"]})
            report = event["periodic_report"]
            if report:
                rows.append(filing_row(report["accession"], utc(report["accepted_at_et"]), form=report["form"],
                                       items="", report_date=event["fiscal_period_end"], filed=report["filed_date"]))
        rows += [
            filing_row(f"{cik}-18-000001", "2018-11-01T20:30:00.000Z"),                    # before the range
            filing_row(f"{cik}-21-000901", "2021-03-01T21:30:00.000Z", items="5.02,9.01"),  # another item
            filing_row(f"{cik}-21-000902", "2021-03-02T21:30:00.000Z", form="4", items=""),
            filing_row(f"{cik}-21-000903", "2021-03-03T21:30:00.000Z", form="8-K/A"),       # another form
        ]
        recent = [row for row in rows if row["filingDate"] >= "2023-01-01"]
        older = [row for row in rows if row["filingDate"] < "2023-01-01"]
        pages[f"https://data.sec.gov/submissions/CIK{cik}.json"] = {
            "name": snapshot["entities"][ticker],
            "filings": {"recent": columns(recent), "files": [
                {"name": f"CIK{cik}-submissions-001.json", "filingCount": len(older),
                 "filingFrom": min(row["filingDate"] for row in older),
                 "filingTo": max(row["filingDate"] for row in older)},
                {"name": f"CIK{cik}-submissions-002.json", "filingCount": 1,
                 "filingFrom": "2010-01-04", "filingTo": "2017-12-29"},
            ]},
        }
        pages[f"https://data.sec.gov/submissions/CIK{cik}-submissions-001.json"] = columns(older)
    return pages


def test_earnings_download_reproduces_the_tracked_events(snapshot, monkeypatch, tmp_path, capsys):
    edgar = FakeEdgar(edgar_pages(snapshot))

    def get_checked(session, url):
        session.urls.append(url)
        session.request_count += 1
        return FakeResponse(session.pages[url])               # a page that is not served is a KeyError

    monkeypatch.setattr(earnings_script, "PoliteSession", lambda: edgar)
    monkeypatch.setattr(earnings_script, "get_checked", get_checked)
    out_path = tmp_path / "earnings_8k.json"
    written = earnings_script.download_earnings_dates(out_path=out_path)
    capsys.readouterr()

    assert edgar.urls == [url for cik in filings_v2.CIKS.values() for url in (
        f"https://data.sec.gov/submissions/CIK{cik}.json",
        f"https://data.sec.gov/submissions/CIK{cik}-submissions-001.json")], "the page that ends in 2017 is not needed"
    assert edgar.request_count == 6
    assert written == json.loads(out_path.read_text(encoding="utf-8"))
    assert written["events"] == snapshot["events"]
    assert written["counts_by_filing_year"] == snapshot["counts_by_filing_year"]
    for key in ("dataset", "source", "url_pattern", "entities", "notes"):
        assert written[key] == snapshot[key], f"{key}: the tracked file is not what the script writes now"
    assert {**written["filter"], "filed_to": None} == {**snapshot["filter"], "filed_to": None}
    assert written["other_forms_with_item_2_02"] == {
        ticker: [{"form": "8-K/A", "accession": f"{cik}-21-000903", "filed_date": "2021-03-03"}]
        for ticker, cik in filings_v2.CIKS.items()}
    assert [page["url"] for page in written["sources"]] == edgar.urls
    assert list(tmp_path.iterdir()) == [out_path]


# ---- the reaction-day rule ---------------------------------------------------------------

def test_after_the_close_the_reaction_day_is_the_next_trading_day(trading_days):
    reaction_day = market.reaction_day
    assert reaction_day(eastern("2024-01-30", "16:05"), trading_days) == ("after_close", "2024-01-31")
    assert reaction_day(eastern("2024-01-30", "16:00"), trading_days) == ("after_close", "2024-01-31")
    assert reaction_day(eastern("2024-01-30", "23:59:59"), trading_days) == ("after_close", "2024-01-31")
    # a Friday after the close: Monday
    assert reaction_day(eastern("2024-02-02", "16:30"), trading_days) == ("after_close", "2024-02-05")
    # the day before a market holiday: Thanksgiving, Good Friday, a Monday holiday, the special closure of 2025
    assert reaction_day(eastern("2023-11-22", "16:05"), trading_days) == ("after_close", "2023-11-24")
    assert reaction_day(eastern("2023-04-06", "17:00"), trading_days) == ("after_close", "2023-04-10")
    assert reaction_day(eastern("2024-01-12", "16:05"), trading_days) == ("after_close", "2024-01-16")
    assert reaction_day(eastern("2025-01-08", "16:05"), trading_days) == ("after_close", "2025-01-10")


def test_before_the_open_and_during_the_session_the_reaction_day_is_the_same_day(trading_days):
    reaction_day = market.reaction_day
    assert reaction_day(eastern("2024-01-30", "08:00"), trading_days) == ("before_open", "2024-01-30")
    assert reaction_day(eastern("2024-01-30", "00:00"), trading_days) == ("before_open", "2024-01-30")
    assert reaction_day(eastern("2024-01-30", "09:29:59"), trading_days) == ("before_open", "2024-01-30")
    assert reaction_day(eastern("2024-01-30", "11:00"), trading_days) == ("intraday", "2024-01-30")
    assert reaction_day(eastern("2024-01-30", "09:30"), trading_days) == ("intraday", "2024-01-30")
    assert reaction_day(eastern("2024-01-30", "15:59:59"), trading_days) == ("intraday", "2024-01-30")


def test_on_a_day_without_trading_the_reaction_day_is_the_next_trading_day(trading_days):
    reaction_day = market.reaction_day
    assert reaction_day(eastern("2024-02-03", "08:00"), trading_days) == ("before_open", "2024-02-05")   # Saturday
    assert reaction_day(eastern("2024-02-04", "18:00"), trading_days) == ("after_close", "2024-02-05")   # Sunday
    assert reaction_day(eastern("2023-04-07", "08:00"), trading_days) == ("before_open", "2023-04-10")   # Good Friday
    # there was no session for 12:00 to fall into, so it is not 'intraday'
    assert reaction_day(eastern("2024-02-03", "12:00"), trading_days) == ("before_open", "2024-02-05")
    assert reaction_day(eastern("2023-11-23", "10:00"), trading_days) == ("before_open", "2023-11-24")   # Thanksgiving


def test_the_reaction_day_is_decided_in_eastern_time(trading_days):
    reaction_day = market.reaction_day
    # the same UTC clock time is after the close in summer and during the session in winter
    assert reaction_day(datetime(2024, 7, 30, 20, 5, tzinfo=UTC), trading_days) == ("after_close", "2024-07-31")
    assert reaction_day(datetime(2024, 1, 30, 20, 5, tzinfo=UTC), trading_days) == ("intraday", "2024-01-30")
    # past midnight in UTC is still the evening before in New York
    assert reaction_day(datetime(2024, 1, 31, 0, 30, tzinfo=UTC), trading_days) == ("after_close", "2024-01-31")
    # EDGAR's own format, converted the way the download script does it
    accepted = earnings_script.to_eastern("2026-11-02T21:30:23.000Z")
    assert reaction_day(accepted, trading_days) == ("after_close", "2026-11-03")
    with pytest.raises(ValueError, match="time zone"):
        reaction_day(datetime(2024, 1, 30, 16, 5), trading_days)


def test_no_reaction_day_outside_the_calendar(trading_days):
    reaction_day = market.reaction_day
    last = trading_days[-1]
    assert reaction_day(eastern(last, "08:00"), trading_days) == ("before_open", last)
    assert reaction_day(eastern(last, "16:05"), trading_days) == ("after_close", None), "the next session is not known"
    day_after = (date.fromisoformat(last) + timedelta(days=1)).isoformat()
    assert reaction_day(eastern(day_after, "08:00"), trading_days) == ("before_open", None)
    assert reaction_day(eastern("2018-12-28", "17:00"), trading_days) == ("after_close", None)
    assert reaction_day(eastern("2024-01-30", "16:05"), []) == ("after_close", None)
    assert reaction_day(eastern("2024-01-30", "16:05"), trading_days[::-1]) == ("after_close", "2024-01-31")


# ---- the database --------------------------------------------------------------------------

def test_database_has_the_five_objects_and_their_columns(built):
    objects = dict(built.execute("SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
    assert objects == {"prices_daily": "table", "earnings_events": "table", "market_meta": "table",
                       "earnings_reactions": "view", "annual_returns": "view"}
    assert set(objects) == set(market.OWN_OBJECTS)
    for table, expected in TABLE_COLUMNS.items():
        assert [(row["name"], row["type"]) for row in built.execute(f"PRAGMA table_info({table})")] == expected
    for view, expected in VIEW_COLUMNS.items():
        assert [row["name"] for row in built.execute(f"PRAGMA table_info({view})")] == expected
    key = [row["name"] for row in built.execute("PRAGMA table_info(prices_daily)") if row["pk"]]
    assert key == ["ticker", "date"]
    assert built.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_prices_table_holds_the_files(built, series):
    counts = {row["ticker"]: row["n"] for row in built.execute(
        "SELECT ticker, COUNT(*) AS n FROM prices_daily GROUP BY ticker")}
    assert counts == {ticker: len(rows) for ticker, rows in series.items()}
    assert built.execute("SELECT ticker, date FROM prices_daily GROUP BY ticker, date HAVING COUNT(*) > 1").fetchall() == []
    for ticker, rows in series.items():
        stored = [tuple(row) for row in built.execute(
            "SELECT date, close, adj_close FROM prices_daily WHERE ticker = ? ORDER BY date", (ticker,))]
        assert stored == rows, ticker
    ranges = {tuple(row) for row in built.execute("SELECT MIN(date), MAX(date) FROM prices_daily GROUP BY ticker")}
    assert ranges == {(FIRST_DATE, series["SPY"][-1][0])}


def test_events_table_holds_the_snapshot_with_its_reaction_days(built, snapshot, trading_days):
    rows = {row["accession"]: row for row in built.execute("SELECT * FROM earnings_events")}
    assert len(rows) == len(snapshot["events"])
    for event in snapshot["events"]:
        row = rows[event["accession"]]
        timing, reaction_date = market.reaction_day(datetime.fromisoformat(event["accepted_at_et"]), trading_days)
        assert (row["company_ticker"], row["filed_date"], row["accepted_at_et"], row["source_url"]) == (
            event["ticker"], event["filed_date"], event["accepted_at_et"], event["index_url"])
        assert (row["timing"], row["reaction_date"]) == (timing, reaction_date)
        assert (row["fiscal_year"], row["fiscal_quarter"], row["is_regular_release"]) == (
            event["fiscal_year"], event["fiscal_quarter"], int(event["is_regular_release"]))
    per_company = Counter(row["company_ticker"] for row in rows.values() if row["filed_date"] < "2027")
    assert per_company == {"AAPL": 33, "MSFT": 32, "GOOGL": 33}

    # Every filing of 2019 to 2026 was accepted after 16:00 on a trading day, Monday to Thursday,
    # so each reacts on the next calendar day. The other two branches of the rule have no real case yet.
    for row in rows.values():
        if row["filed_date"] >= "2027":
            continue
        accepted = datetime.fromisoformat(row["accepted_at_et"])
        assert row["timing"] == "after_close" and accepted.date().isoformat() in trading_days
        assert row["reaction_date"] == (accepted.date() + timedelta(days=1)).isoformat()


def test_every_create_statement_explains_itself(built):
    ddl = dict(built.execute("SELECT name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
    comments = {}
    for name, sql in ddl.items():
        assert re.match(r"CREATE (TABLE|VIEW) \w+ (\(|AS)\s*/\*", sql), f"{name}: the comment must be inside the statement"
        assert "--" not in sql, f"{name}: the SQL tool joins the lines of the DDL, a line comment would hide the rest"
        comments[name] = re.sub(r"\s+", " ", sql[sql.index("/*"):sql.index("*/")])
        assert len(comments[name]) < 650, f"{name}: the model reads this with every query, keep it short"
    prices_comment = comments["prices_daily"]
    assert "in USD" in prices_comment and "splits only" in prices_comment and "price cutoff" in prices_comment
    assert "adjusted for dividends" in prices_comment and "total return" in prices_comment
    events_comment = comments["earnings_events"]
    assert "US Eastern" in events_comment and "next trading day for after_close" in events_comment
    for word in ("after_close (16:00 or later)", "before_open (before 09:30)", "intraday"):
        assert word in events_comment
    reactions = comments["earnings_reactions"]
    assert "in percent" in reactions and "percentage points" in reactions and "Not rounded" in reactions
    assert "small sample" in reactions and "describe what happened" in reactions
    assert "do not establish that the release caused the move" in reactions and "no forecast" in reactions
    annual = comments["annual_returns"]
    assert "in percent" in annual and "is_partial = 1" in annual and "not fiscal year" in annual
    assert "price_cutoff_date" in comments["market_meta"] and "UTC" in comments["market_meta"]


def test_market_meta_names_the_cutoff_the_sources_and_the_download_times(built, manifest, snapshot):
    meta = dict(built.execute("SELECT key, value FROM market_meta"))
    downloaded = sorted(entry["downloaded_at"] for entry in manifest["files"])
    assert meta["price_cutoff_date"] == manifest["price_cutoff_date"]
    assert meta["price_cutoff_date"] == built.execute("SELECT MAX(date) FROM prices_daily").fetchone()[0]
    assert meta["price_first_date"] == FIRST_DATE
    assert meta["price_source"] == "Yahoo Finance chart API (v8)"
    assert (meta["price_downloaded_at_utc_first"], meta["price_downloaded_at_utc_last"]) == (downloaded[0], downloaded[-1])
    assert meta["earnings_source"] == "SEC EDGAR submissions API: form 8-K with Item 2.02"
    assert meta["earnings_downloaded_at_utc"] == snapshot["downloaded_at"]
    assert "do not establish causes" in meta["interpretation"]
    assert "16:00" in meta["reaction_day_rule"] and "09:30" in meta["reaction_day_rule"]
    assert all(isinstance(value, str) and value for value in meta.values())


def test_one_annual_return_recomputed_by_hand(built, series):
    """Apple in 2019, from the two rows of AAPL.csv that bound the year."""
    adj_close = {day: adj for day, _close, adj in series["AAPL"]}
    close = {day: value for day, value, _adj in series["AAPL"]}
    by_hand = (adj_close["2019-12-31"] / adj_close["2018-12-31"] - 1.0) * 100.0
    assert 88.9 < by_hand < 89.0                              # 37.365845 -> 70.605705 in the snapshot of 2026-12-22
    price_only = (close["2019-12-31"] / close["2018-12-31"] - 1.0) * 100.0      # 39.435 -> 73.4125
    assert price_only == pytest.approx(86.1608, abs=0.001)
    assert 2.5 < by_hand - price_only < 3.1, "the four dividends of 2019, reinvested"

    row = built.execute("SELECT * FROM annual_returns WHERE ticker = 'AAPL' AND year = 2019").fetchone()
    assert (row["start_date"], row["end_date"], row["is_partial"]) == ("2018-12-31", "2019-12-31", 0)
    assert row["total_return_pct"] == pytest.approx(by_hand, abs=1e-9)


def test_annual_returns_cover_every_ticker_and_year(built, series):
    rows = built.execute("SELECT * FROM annual_returns ORDER BY ticker, year").fetchall()
    last_day = series["SPY"][-1][0]
    years = list(range(2019, int(last_day[:4]) + 1))
    assert [(row["ticker"], row["year"]) for row in rows] == [(t, y) for t in sorted(SYMBOLS) for y in years]
    for row in rows:
        days = [day for day, _close, _adj in series[row["ticker"]]]
        adj_close = {day: adj for day, _close, adj in series[row["ticker"]]}
        start = max(day for day in days if day < f"{row['year']}-01-01")
        end = max(day for day in days if day <= f"{row['year']}-12-31")
        assert (row["start_date"], row["end_date"]) == (start, end)
        assert row["total_return_pct"] == pytest.approx((adj_close[end] / adj_close[start] - 1.0) * 100.0, abs=1e-9)
        complete = end == prices.last_weekday_of_year(row["year"]).isoformat()
        assert row["is_partial"] == (0 if complete else 1), (row["ticker"], row["year"])
        assert row["is_partial"] == 0 or row["year"] == years[-1], "only the last year can be incomplete"
    assert built.execute("SELECT COUNT(*) FROM annual_returns WHERE typeof(total_return_pct) <> 'real'").fetchone()[0] == 0
    by_year = {row["year"]: row for row in rows if row["ticker"] == "SPY"}
    assert (by_year[2022]["start_date"], by_year[2022]["end_date"]) == ("2021-12-31", "2022-12-30")
    assert by_year[2022]["total_return_pct"] == pytest.approx(-18.18, abs=0.05)
    assert by_year[2019]["total_return_pct"] == pytest.approx(31.22, abs=0.05)


def test_one_earnings_reaction_recomputed_by_hand(built, series):
    """Apple's letter to investors, accepted on 2019-01-02 at 16:30 Eastern: the reaction day is 2019-01-03."""
    def one_day(ticker: str) -> float:
        adj_close = {day: adj for day, _close, adj in series[ticker]}
        return (adj_close["2019-01-03"] / adj_close["2019-01-02"] - 1.0) * 100.0

    stock, spy, qqq = one_day("AAPL"), one_day("SPY"), one_day("QQQ")
    assert stock == pytest.approx(-9.96, abs=0.01)            # close 39.48 -> 35.5475
    assert spy == pytest.approx(-2.39, abs=0.01) and qqq == pytest.approx(-3.27, abs=0.01)

    row = built.execute("SELECT * FROM earnings_reactions WHERE accession = '0000320193-19-000002'").fetchone()
    assert (row["company_ticker"], row["timing"], row["is_regular_release"]) == ("AAPL", "after_close", 0)
    assert (row["previous_trading_date"], row["reaction_date"]) == ("2019-01-02", "2019-01-03")
    assert row["stock_return_pct"] == pytest.approx(stock, abs=1e-9)
    assert row["spy_return_pct"] == pytest.approx(spy, abs=1e-9)
    assert row["qqq_return_pct"] == pytest.approx(qqq, abs=1e-9)
    assert row["excess_vs_spy_pp"] == pytest.approx(stock - spy, abs=1e-9)
    assert row["excess_vs_spy_pp"] == pytest.approx(-7.57, abs=0.01)


def test_every_earnings_reaction_is_the_close_to_close_return_of_its_reaction_day(built, series, trading_days):
    events = {row["accession"]: row for row in built.execute("SELECT * FROM earnings_events")}
    reactions = built.execute("SELECT * FROM earnings_reactions").fetchall()
    assert {row["accession"] for row in reactions} == {
        accession for accession, event in events.items() if event["reaction_date"] is not None}
    adj_close = {ticker: {day: adj for day, _close, adj in rows} for ticker, rows in series.items()}
    for row in reactions:
        event = events[row["accession"]]
        day = event["reaction_date"]
        previous = trading_days[trading_days.index(day) - 1]
        assert (row["reaction_date"], row["previous_trading_date"]) == (day, previous)

        def one_day(ticker: str) -> float:
            return (adj_close[ticker][day] / adj_close[ticker][previous] - 1.0) * 100.0

        assert row["stock_return_pct"] == pytest.approx(one_day(row["company_ticker"]), abs=1e-9)
        assert row["spy_return_pct"] == pytest.approx(one_day("SPY"), abs=1e-9)
        assert row["qqq_return_pct"] == pytest.approx(one_day("QQQ"), abs=1e-9)
        assert row["excess_vs_spy_pp"] == pytest.approx(row["stock_return_pct"] - row["spy_return_pct"], abs=1e-12)
        for column in ("fiscal_year", "fiscal_quarter", "is_regular_release", "timing"):
            assert row[column] == event[column]
    unrounded = built.execute(
        "SELECT COUNT(*) FROM earnings_reactions WHERE typeof(stock_return_pct) = 'real' "
        "AND typeof(spy_return_pct) = 'real' AND typeof(qqq_return_pct) = 'real' "
        "AND typeof(excess_vs_spy_pp) = 'real'").fetchone()[0]
    assert unrounded == len(reactions)


def test_timings_other_than_after_close_reach_the_table_and_the_view(snapshot, trading_days, tmp_path, capsys):
    """The real filings are all after the close; here three of them are moved to other times of day."""
    copy = tmp_path / "prices"
    shutil.copytree(PRICES, copy)
    changed = json.loads(json.dumps(snapshot))
    last = trading_days[-1]
    moved = {0: eastern("2024-01-30", "08:00"),               # before the open
             1: eastern("2024-01-30", "11:00"),               # during the session
             2: eastern("2024-02-03", "12:00"),               # a Saturday
             3: eastern(last, "16:05")}                       # after the last close in the price data
    for index, accepted in moved.items():
        changed["events"][index]["accepted_at_et"] = accepted.isoformat()
        changed["events"][index]["accepted_at_utc"] = accepted.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    (copy / "earnings_8k.json").write_text(json.dumps(changed), encoding="utf-8")

    db_path = tmp_path / "market.db"
    stats = market.build(db_path=db_path, prices_dir=copy)
    capsys.readouterr()
    assert stats["events_without_reaction_date"] == 1
    conn = read_only(db_path)
    try:
        stored = {row["accession"]: (row["timing"], row["reaction_date"])
                  for row in conn.execute("SELECT * FROM earnings_events")}
        in_view = {row["accession"]: row for row in conn.execute("SELECT * FROM earnings_reactions")}
    finally:
        conn.close()
    accessions = [changed["events"][index]["accession"] for index in range(4)]
    assert [stored[accession] for accession in accessions] == [
        ("before_open", "2024-01-30"), ("intraday", "2024-01-30"), ("before_open", "2024-02-05"), ("after_close", None)]
    assert in_view[accessions[0]]["previous_trading_date"] == "2024-01-29"
    assert in_view[accessions[1]]["timing"] == "intraday"
    assert in_view[accessions[2]]["previous_trading_date"] == "2024-02-02"
    assert accessions[3] not in in_view and len(in_view) == len(changed["events"]) - 1


def test_the_agents_sql_tool_shows_the_comments_and_reads_the_views(built_path, series):
    from app.tools.sql_tool import build_schema_doc, run_sql

    schema = build_schema_doc(built_path)
    assert "CREATE TABLE prices_daily ( /* Daily closing prices in USD" in schema
    assert "CREATE VIEW earnings_reactions AS /* One row per earnings_events row" in schema
    assert "do not establish that the release caused the move" in schema
    assert "CREATE VIEW annual_returns AS /* Total return in percent per ticker and calendar year" in schema

    years = int(series["SPY"][-1][0][:4]) - 2018
    result = run_sql("SELECT year, total_return_pct, is_partial FROM annual_returns WHERE ticker = 'SPY' ORDER BY year",
                     built_path)
    assert result.ok and not result.truncated and len(result.rows) == years
    result = run_sql("SELECT company_ticker, COUNT(*) AS releases, AVG(stock_return_pct) AS mean_pct, "
                     "AVG(excess_vs_spy_pp) AS mean_excess_pp FROM earnings_reactions "
                     "WHERE is_regular_release = 1 GROUP BY company_ticker ORDER BY company_ticker", built_path)
    assert result.ok and [row[0] for row in result.rows] == sorted(COMPANIES)
    assert all(row[1] >= 32 for row in result.rows)
    result = run_sql("SELECT value FROM market_meta WHERE key = 'price_cutoff_date'", built_path)
    assert result.ok and result.rows == [[series["SPY"][-1][0]]]
    assert not run_sql("DELETE FROM prices_daily", built_path).ok


# ---- building: where it writes and where it does not ------------------------------------------

def test_the_build_is_deterministic(built_path, tmp_path, capsys):
    first, second = tmp_path / "first.db", tmp_path / "second.db"
    market.build(db_path=first)
    market.build(db_path=second)
    market.build(db_path=second)                              # over its own earlier output
    capsys.readouterr()
    assert contents(first) == contents(second) == contents(built_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["first.db", "second.db"], "no half-built file left"


def test_the_database_in_the_data_directory_is_current(built_path):
    """data/v2/market.db is what scripts/build_market_v2.py makes from the tracked files."""
    if not MARKET_DB.is_file():
        pytest.skip("data/v2/market.db has not been built: python scripts/build_market_v2.py")
    assert contents(MARKET_DB) == contents(built_path)


def other_database(path: Path) -> None:
    """A database that already holds other objects, and stale versions of two of the market objects."""
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE companies (ticker TEXT PRIMARY KEY, name TEXT NOT NULL);
        INSERT INTO companies VALUES ('AAPL', 'Apple Inc.'), ('MSFT', 'Microsoft Corporation'), ('GOOGL', 'Alphabet Inc.');
        CREATE INDEX companies_by_name ON companies (name);
        CREATE VIEW company_names AS SELECT name FROM companies ORDER BY name;
        CREATE TABLE prices_daily (stale TEXT);
        INSERT INTO prices_daily VALUES ('left by an earlier version');
        CREATE VIEW annual_returns AS SELECT 'stale' AS note;
    """)
    conn.commit()
    conn.close()


def test_into_existing_adds_the_objects_and_leaves_other_tables_untouched(built_path, tmp_path, capsys):
    target = tmp_path / "other.db"
    other_database(target)
    foreign = ("companies", "company_names")
    before = contents(target, only=foreign)
    assert [row[1] for row in before["schema"]] == ["companies", "companies_by_name", "company_names"]

    market.main(["--db", str(target), "--into-existing"])
    first = contents(target)
    market.main(["--db", str(target), "--into-existing"])
    second = contents(target)
    capsys.readouterr()

    assert first == second, "running it again changes nothing"
    assert contents(target, only=foreign) == before, "the other table, its index and its view are as they were"
    assert contents(target, without=foreign) == contents(built_path), "the market objects are those of a fresh build"
    assert first["tables"]["companies"] == sorted(
        [("AAPL", "Apple Inc."), ("MSFT", "Microsoft Corporation"), ("GOOGL", "Alphabet Inc.")], key=repr)
    conn = read_only(target)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()
    assert [path.name for path in tmp_path.iterdir()] == ["other.db"]


def test_into_existing_needs_a_database_that_exists(tmp_path):
    with pytest.raises(FileNotFoundError, match="--into-existing adds to a database that is there"):
        market.build(db_path=tmp_path / "missing.db", into_existing=True)
    assert list(tmp_path.iterdir()) == []


def test_without_the_flag_a_database_with_other_tables_is_not_replaced(tmp_path):
    target = tmp_path / "other.db"
    other_database(target)
    digest = sha256_of(target)
    with pytest.raises(ValueError, match="Use --into-existing"):
        market.build(db_path=target)
    not_a_database = tmp_path / "notes.db"
    not_a_database.write_text("not a database, and long enough to be read as a header by SQLite " * 4, encoding="utf-8")
    with pytest.raises(ValueError, match="not an SQLite database"):
        market.build(db_path=not_a_database)
    assert sha256_of(target) == digest
    assert sorted(path.name for path in tmp_path.iterdir()) == ["notes.db", "other.db"]


def test_the_builder_refuses_the_v1_database(monkeypatch, tmp_path):
    """Checked on a stand-in path: the real v1 file is never handed to the builder, not even by a test."""
    assert market.V1_DB_PATH == PROJECT_ROOT / "data" / "financials.db"
    stand_in = tmp_path / "financials.db"
    other_database(stand_in)
    digest = sha256_of(stand_in)
    monkeypatch.setattr(market, "V1_DB_PATH", stand_in)
    for into_existing in (False, True):
        with pytest.raises(ValueError, match="refusing to write to the v1 database"):
            market.build(db_path=tmp_path / "." / "financials.db", into_existing=into_existing)
    assert sha256_of(stand_in) == digest


def test_price_files_that_differ_from_the_manifest_are_refused(tmp_path):
    copy = tmp_path / "prices"
    shutil.copytree(PRICES, copy)
    path = copy / "MSFT.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    day, close, adj_close = lines[100].split(",")
    lines[100] = f"{day},{float(close) + 1},{adj_close}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="MSFT.csv: SHA-256 differs from the manifest"):
        market.build(db_path=tmp_path / "market.db", prices_dir=copy)
    assert not (tmp_path / "market.db").exists() and not (tmp_path / "market.db.building").exists()


# ---- nothing personal, and the notes agree with the data -----------------------------------------

def test_no_script_or_data_file_carries_an_email_address():
    """The SEC User-Agent (a name and an e-mail address) lives in .env only; the price source gets a generic one."""
    for name in ("download_prices.py", "download_earnings_dates.py", "build_market_v2.py"):
        source = (SCRIPTS / name).read_text(encoding="utf-8")
        assert not EMAIL.search(source), name
    earnings_source = (SCRIPTS / "download_earnings_dates.py").read_text(encoding="utf-8")
    assert "PoliteSession" in earnings_source and '"User-Agent"' not in earnings_source
    for path in sorted(PRICES.iterdir()):
        if not path.name.startswith("."):
            assert not EMAIL.search(path.read_text(encoding="utf-8")), path.name
    if NOTES.is_file():
        assert not EMAIL.search(NOTES.read_text(encoding="utf-8"))


def test_the_notes_quote_the_snapshot(manifest, snapshot):
    """docs/phase3_prices_notes.md describes one snapshot; after a new download it has to be brought up to date."""
    notes = NOTES.read_text(encoding="utf-8")
    assert f"**{manifest['price_cutoff_date']}**" in notes, "the cutoff date"
    assert f"{manifest['files'][0]['rows']:,}" in notes, "rows per symbol"
    assert f"{len(snapshot['events'])} filings" in notes, "the number of Item 2.02 filings"
    for entry in manifest["files"]:
        assert entry["downloaded_at"] in notes and entry["sha256"][:12] in notes, entry["ticker"]
    assert snapshot["downloaded_at"] in notes
