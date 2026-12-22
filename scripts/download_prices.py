"""Daily share prices for the v2 market data: one CSV per symbol and a manifest.

    python scripts/download_prices.py

Symbols: AAPL, MSFT, GOOGL and two benchmark funds, SPY (S&P 500) and QQQ
(Nasdaq-100). Range: from the last trading day of 2018, so that the return of
calendar year 2019 can be computed, to the latest completed trading day.

Source: Yahoo Finance's chart endpoint. One request per symbol, at least one
second apart, with a generic User-Agent; no key, no login, no cookie:

    https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?period1=<epoch>&period2=<epoch>&interval=1d&events=div%2Csplits

The response holds two price series and the corporate actions behind them:

    close      the closing price, restated for share splits only (a price level)
    adj_close  the same series also adjusted for cash dividends: every close
               before an ex-dividend date is multiplied by
               (1 - dividend / previous close). The ratio of two adj_close
               values is a total return with dividends reinvested.

Both statements are checked on every run, not assumed: no split may show as a
one-day jump, and adj_close is recomputed from close and the dividends in the
same response (see run_checks). The splits and dividends are kept in the
manifest so that the check can be repeated without the network.

The dates of SPY are the trading calendar of everything built on these files,
so a missing day would move every date derived from it. Each run therefore
compares the dates with the New York Stock Exchange's holiday rules: every
weekday without prices must be a holiday (or listed in SPECIAL_CLOSURES), and
no holiday or weekend may have prices.

Written to data/v2/prices/:

    <SYMBOL>.csv    date,close,adj_close  (one row per trading day, ascending)
    manifest.json   per file: source, URL, download time (UTC), rows, first and
                    last date, SHA-256; the corporate actions; the check results

Nothing is written unless every symbol downloads and every check passes. If the
source ever answers with a login page, a key request or a browser check, the
script stops; it must not be made to work around one.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import struct
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "v2" / "prices"
SYMBOLS = ("AAPL", "MSFT", "GOOGL", "SPY", "QQQ")
FIRST_RETURN_YEAR = 2019                 # the first row is the last trading day of the year before

SOURCE_NAME = "Yahoo Finance chart API (v8)"
URL_PATTERN = ("https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
               "?period1={period1}&period2={period2}&interval=1d&events=div%2Csplits")
USER_AGENT = "Mozilla/5.0 (compatible; research-data-script)"      # generic: no name, no address
MIN_PAUSE_SECONDS = 1.0                  # between two requests
REQUEST_TIMEOUT_SECONDS = 60

EXCHANGE_ZONE = ZoneInfo("America/New_York")
SESSION_SETTLED = (16, 30)               # today's bar is kept only from 16:30 New York time on

MAX_GAP_DAYS = 5                         # longest allowed distance between two trading days, in calendar days
MAX_ONE_DAY_MOVE = 0.30                  # an unadjusted 3-for-2 split is -33%, a 4-for-1 is -75%
ADJ_CLOSE_TOLERANCE = 1e-4               # relative; the source sends single-precision numbers
# Splits inside the default range. The source must report them, and they must not be visible in close.
EXPECTED_SPLITS = {("AAPL", "2020-08-31"): "4:1", ("GOOGL", "2022-07-18"): "20:1"}
# Weekdays on which the exchanges were closed outside the holiday rules. A new one makes the
# calendar check fail until it is confirmed and added here.
SPECIAL_CLOSURES = {"2025-01-09": "national day of mourning for President Carter"}

COLUMNS = ("date", "close", "adj_close")
COLUMN_NOTES = {
    "date": "trading day, YYYY-MM-DD, New York calendar date of the session",
    "close": "closing price in USD restated for share splits only (a price level; dividends are not added back)",
    "adj_close": "close also adjusted for cash dividends: each close before an ex-dividend date is multiplied by "
                 "(1 - dividend / previous close). adj_close(b) / adj_close(a) - 1 is the total return from a to b "
                 "with dividends reinvested. The level of old values changes with every later dividend, so only "
                 "ratios within one snapshot are meaningful.",
}


class SourceUnavailable(RuntimeError):
    """The source did not answer with the expected JSON (blocked, changed, or asking for credentials)."""


class CheckFailed(RuntimeError):
    """The downloaded data failed a sanity check; nothing was written."""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def relative(path: Path) -> str:
    """Path as written in the manifest: relative to the project root when it is inside it."""
    try:
        return Path(path).resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


# ---- download ----------------------------------------------------------------------

def request_window(first_return_year: int, now: datetime) -> tuple[int, int]:
    """(period1, period2) in epoch seconds: from a week before the prior year's end to tomorrow."""
    start = datetime(first_return_year - 1, 12, 24, tzinfo=timezone.utc)
    end = now.astimezone(timezone.utc) + timedelta(days=1)
    return int(start.timestamp()), int(end.timestamp())


def fetch_chart(session: requests.Session, symbol: str, period1: int, period2: int) -> tuple[dict, str, str]:
    """One GET for one symbol. Returns (parsed JSON, the URL, the download time in UTC)."""
    url = URL_PATTERN.format(symbol=symbol, period1=period1, period2=period2)
    response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    downloaded_at = utc_now()
    content_type = response.headers.get("Content-Type", "")
    if response.status_code != 200 or "json" not in content_type.lower():
        raise SourceUnavailable(
            f"{symbol}: HTTP {response.status_code} with content type {content_type or 'none'} from {url}. "
            "If the site now wants a login, an API key or a browser check, do not work around it: "
            "use another free public source and say so in the manifest."
        )
    return response.json(), url, downloaded_at


def parse_chart(payload: dict, symbol: str) -> dict:
    """Rows, splits, dividends and a few identifying fields from one chart response.

    Each row is (date, close, adj_close); the date is the New York calendar day
    of the bar's timestamp. Raises SourceUnavailable when the layout is not the
    expected one.
    """
    chart = payload.get("chart") or {}
    if chart.get("error") or not chart.get("result"):
        raise SourceUnavailable(f"{symbol}: the source returned an error: {chart.get('error')!r}")
    if len(chart["result"]) != 1:
        raise SourceUnavailable(f"{symbol}: expected one result, got {len(chart['result'])}")
    result = chart["result"][0]
    meta = result["meta"]
    if meta.get("symbol") != symbol or meta.get("dataGranularity") != "1d":
        raise SourceUnavailable(f"{symbol}: the response is for {meta.get('symbol')!r} at "
                                f"{meta.get('dataGranularity')!r}")
    if meta.get("exchangeTimezoneName") != EXCHANGE_ZONE.key or meta.get("currency") != "USD":
        raise SourceUnavailable(f"{symbol}: expected a USD quote on a New York exchange, got "
                                f"{meta.get('currency')!r} in {meta.get('exchangeTimezoneName')!r}")
    stamps = result.get("timestamp") or []
    closes = result["indicators"]["quote"][0]["close"]
    adjusted = result["indicators"]["adjclose"][0]["adjclose"]
    if not stamps or not (len(stamps) == len(closes) == len(adjusted)):
        raise SourceUnavailable(f"{symbol}: {len(stamps)} timestamps, {len(closes)} closes, "
                                f"{len(adjusted)} adjusted closes")

    def day(stamp: int) -> str:
        return datetime.fromtimestamp(stamp, EXCHANGE_ZONE).date().isoformat()

    rows = [(day(stamp), close, adj) for stamp, close, adj in zip(stamps, closes, adjusted)]
    events = result.get("events") or {}
    splits = sorted(
        ({"date": day(item["date"]), "ratio": f"{item['numerator']:g}:{item['denominator']:g}",
          "numerator": item["numerator"], "denominator": item["denominator"]}
         for item in (events.get("splits") or {}).values()),
        key=lambda item: item["date"])
    dividends = sorted(
        ({"ex_date": day(item["date"]), "amount": item["amount"]}
         for item in (events.get("dividends") or {}).values()),
        key=lambda item: item["ex_date"])
    return {
        "rows": rows,
        "splits": splits,
        "dividends": dividends,
        "exchange": meta.get("fullExchangeName") or meta.get("exchangeName"),
        "instrument_type": meta.get("instrumentType"),
        "name": meta.get("longName") or meta.get("shortName"),
    }


def last_weekday_of_year(year: int) -> date:
    day = date(year, 12, 31)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def trim_rows(symbol: str, rows: list[tuple], first_return_year: int, now: datetime) -> tuple[list[tuple], list[str]]:
    """Rows from the last trading day of the prior year to the latest completed session.

    Returns (rows, notes). A bar dated today in New York is dropped unless it is
    16:30 there or later: before that the session may be open or the close not
    final. Raises CheckFailed on a missing value or a row out of order.
    """
    notes = []
    now_ny = now.astimezone(EXCHANGE_ZONE)
    today = now_ny.date().isoformat()
    settled = (now_ny.hour, now_ny.minute) >= SESSION_SETTLED
    kept = []
    for day, close, adj in rows:
        if day > today:
            raise CheckFailed(f"{symbol}: a bar is dated {day}, after today ({today})")
        if day == today and not settled:
            notes.append(f"dropped the bar of {day}: downloaded at {now_ny.strftime('%H:%M')} New York time, "
                         "before 16:30")
            continue
        if close is None or adj is None:
            raise CheckFailed(f"{symbol}: no price on {day}")
        kept.append((day, float(close), float(adj)))
    days = [row[0] for row in kept]
    if days != sorted(set(days)):
        raise CheckFailed(f"{symbol}: dates are not strictly ascending")
    prior = [day for day in days if day.startswith(str(first_return_year - 1))]
    if not prior:
        raise CheckFailed(f"{symbol}: no row in {first_return_year - 1}")
    first = prior[-1]
    if first != last_weekday_of_year(first_return_year - 1).isoformat():
        raise CheckFailed(f"{symbol}: the last row of {first_return_year - 1} is {first}, not the year's last weekday")
    return [row for row in kept if row[0] >= first], notes


# ---- number format -----------------------------------------------------------------

def as_single(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def price_text(value: float) -> str:
    """The shortest decimal that reads back as the same single-precision number.

    The source sends single-precision values widened to doubles: 39.435 arrives
    as 39.435001373291016. Writing '39.435' keeps exactly the information that
    was sent and drops the padding. A value that is not a single-precision
    number is written with every digit.
    """
    single = as_single(value)
    if single != value:
        return repr(value)
    for digits in range(1, 10):
        candidate = float(f"{value:.{digits}g}")
        if as_single(candidate) == single:
            return repr(candidate)
    return repr(value)


def csv_text(rows: list[tuple]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(COLUMNS)
    for day, close, adj in rows:
        writer.writerow((day, price_text(close), price_text(adj)))
    return buffer.getvalue()


def read_csv(path: Path) -> list[tuple]:
    """[(date, close, adj_close)] from a file written by this script."""
    with Path(path).open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = tuple(next(reader))
        if header != COLUMNS:
            raise ValueError(f"{path}: header {header}, expected {COLUMNS}")
        return [(day, float(close), float(adj)) for day, close, adj in reader]


# ---- exchange holidays -------------------------------------------------------------

def easter_sunday(year: int) -> date:
    """Western Easter (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    weekday_term = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * weekday_term) // 451
    month = (h + weekday_term - 7 * m + 114) // 31
    day = (h + weekday_term - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """The n-th Monday (weekday 0) ... Sunday (6) of a month."""
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7, weeks=n - 1)


def last_weekday_of_month(year: int, month: int, weekday: int) -> date:
    last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def observed(day: date, saturday_moves_to_friday: bool = True) -> date | None:
    """The weekday on which a fixed-date holiday closes the exchange (None: not observed)."""
    if day.weekday() == 5:
        return day - timedelta(days=1) if saturday_moves_to_friday else None
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def nyse_holidays(year: int) -> dict[date, str]:
    """Full-day closures of the New York Stock Exchange in one year, by its holiday rules.

    A holiday on a Sunday is observed on Monday, one on a Saturday on Friday,
    except New Year's Day: when January 1 is a Saturday the exchange stays open
    on December 31. Juneteenth is a holiday from 2022. Early closes (1 p.m.) are
    not full-day closures and are not listed.
    """
    days = {
        observed(date(year, 1, 1), saturday_moves_to_friday=False): "New Year's Day",
        nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        nth_weekday(year, 2, 0, 3): "Washington's Birthday",
        easter_sunday(year) - timedelta(days=2): "Good Friday",
        last_weekday_of_month(year, 5, 0): "Memorial Day",
        observed(date(year, 7, 4)): "Independence Day",
        nth_weekday(year, 9, 0, 1): "Labor Day",
        nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
        observed(date(year, 12, 25)): "Christmas Day",
    }
    if year >= 2022:
        days[observed(date(year, 6, 19))] = "Juneteenth"
    days.pop(None, None)
    return days


def compare_with_holiday_rules(days: list[str]) -> dict:
    """Weekdays without a session and sessions on a non-trading day, between the first and last date.

    Returns {"closed_weekdays": {date: reason}, "unexplained_closures": [...],
    "unexpected_sessions": {date: reason}}. A closure is explained by a holiday
    rule or by SPECIAL_CLOSURES.
    """
    sessions = set(days)
    first, last = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    rules: dict[date, str] = {}
    for year in range(first.year, last.year + 1):
        rules.update(nyse_holidays(year))
    closed, unexplained, unexpected = {}, [], {}
    day = first
    while day <= last:
        text = day.isoformat()
        reason = rules.get(day) or SPECIAL_CLOSURES.get(text)
        if day.weekday() >= 5:
            if text in sessions:
                unexpected[text] = "weekend"
        elif text in sessions:
            if reason:
                unexpected[text] = reason
        else:
            closed[text] = reason or "unexplained"
            if not reason:
                unexplained.append(text)
        day += timedelta(days=1)
    return {"closed_weekdays": closed, "unexplained_closures": unexplained, "unexpected_sessions": unexpected}


# ---- checks ------------------------------------------------------------------------

def one_day_moves(rows: list[tuple], column: int) -> list[tuple[str, float]]:
    """[(date, value / previous value - 1)] for column 1 (close) or 2 (adj_close)."""
    return [(rows[i][0], rows[i][column] / rows[i - 1][column] - 1.0) for i in range(1, len(rows))]


def recompute_adj_close(rows: list[tuple], dividends: list[dict]) -> list[float]:
    """adj_close rebuilt from close and the dividends, walking back from the last day.

    On an ex-dividend date every earlier close is scaled by
    (1 - dividend / close of the day before). The last value equals the close,
    unless a dividend goes ex after the last row (a download made before that
    day's bar is kept): then every row is scaled against the last close.
    """
    by_date = {}
    factor = 1.0
    for dividend in dividends:
        if dividend["ex_date"] > rows[-1][0]:
            factor *= 1.0 - dividend["amount"] / rows[-1][1]
        else:
            by_date[dividend["ex_date"]] = by_date.get(dividend["ex_date"], 0.0) + dividend["amount"]
    rebuilt = [0.0] * len(rows)
    for i in range(len(rows) - 1, -1, -1):
        day, close, _adj = rows[i]
        rebuilt[i] = close * factor
        if day in by_date and i > 0:
            factor *= 1.0 - by_date[day] / rows[i - 1][1]
    return rebuilt


def run_checks(series: dict[str, list[tuple]], splits: dict[str, list[dict]],
               dividends: dict[str, list[dict]]) -> dict:
    """Sanity checks over all symbols; returns their results, raises CheckFailed listing every problem.

    series: symbol -> [(date, close, adj_close)] ascending.
    """
    problems: list[str] = []
    symbols = list(series)
    reference = [row[0] for row in series[symbols[0]]]
    results: dict = {"symbols": symbols, "trading_days": len(reference),
                     "first_date": reference[0], "last_date": reference[-1]}

    # 1. one calendar for all symbols
    for symbol in symbols[1:]:
        days = [row[0] for row in series[symbol]]
        if days != reference:
            extra, missing = sorted(set(days) - set(reference)), sorted(set(reference) - set(days))
            problems.append(f"{symbol}: trading dates differ from {symbols[0]} "
                            f"(only in {symbol}: {extra[:5]}, missing: {missing[:5]})")
    results["calendars_identical"] = not problems

    # 2. no long gap
    parsed = [date.fromisoformat(day) for day in reference]
    gaps = [((parsed[i] - parsed[i - 1]).days, reference[i - 1], reference[i]) for i in range(1, len(parsed))]
    longest = max(gaps) if gaps else (0, reference[0], reference[0])
    results["longest_gap"] = {"calendar_days": longest[0], "from": longest[1], "to": longest[2]}
    if longest[0] > MAX_GAP_DAYS:
        problems.append(f"gap of {longest[0]} calendar days between {longest[1]} and {longest[2]}")

    # 2b. the calendar is complete: every weekday without prices is an exchange holiday
    comparison = compare_with_holiday_rules(reference)
    by_reason: dict[str, int] = {}
    for reason in comparison["closed_weekdays"].values():
        by_reason[reason] = by_reason.get(reason, 0) + 1
    by_year: dict[str, int] = {}
    for day in reference:
        by_year[day[:4]] = by_year.get(day[:4], 0) + 1
    results["calendar_vs_exchange_holiday_rules"] = {
        "trading_days_per_year": by_year,
        "weekdays_without_prices": len(comparison["closed_weekdays"]),
        "by_reason": dict(sorted(by_reason.items())),
        "special_closures": {day: reason for day, reason in comparison["closed_weekdays"].items()
                             if day in SPECIAL_CLOSURES},
        "unexplained_closures": comparison["unexplained_closures"],
        "sessions_on_a_holiday_or_weekend": comparison["unexpected_sessions"],
    }
    if comparison["unexplained_closures"]:
        problems.append(f"weekdays without prices that no exchange holiday explains: "
                        f"{comparison['unexplained_closures'][:10]} (a missing day, or a closure to confirm and add "
                        "to SPECIAL_CLOSURES)")
    if comparison["unexpected_sessions"]:
        problems.append(f"prices on a holiday or weekend: {list(comparison['unexpected_sessions'].items())[:10]}")

    results["per_symbol"] = {}
    for symbol in symbols:
        rows = series[symbol]
        info: dict = {}
        # 3. prices are positive, finite numbers
        bad = [row[0] for row in rows if not all(math.isfinite(value) and value > 0 for value in row[1:])]
        if bad:
            problems.append(f"{symbol}: non-positive or non-finite price on {bad[:5]}")
            results["per_symbol"][symbol] = info
            continue
        info["lowest_close"] = float(price_text(min(row[1] for row in rows)))
        info["values_not_single_precision"] = sum(
            1 for row in rows for value in row[1:] if as_single(value) != value)

        # 4. no one-day jump of a size a split would leave behind
        for name, column in (("close", 1), ("adj_close", 2)):
            moves = one_day_moves(rows, column)
            low, high = min(moves, key=lambda item: item[1]), max(moves, key=lambda item: item[1])
            info[f"largest_one_day_fall_{name}"] = {"date": low[0], "pct": low[1] * 100}
            info[f"largest_one_day_rise_{name}"] = {"date": high[0], "pct": high[1] * 100}
            for day, move in (low, high):
                if abs(move) > MAX_ONE_DAY_MOVE:
                    problems.append(f"{symbol}: {name} moves {move:+.1%} on {day}; "
                                    "a split or a bad value is visible in the series")

        # 5. the splits the source reports are not visible in close
        close_moves = dict(one_day_moves(rows, 1))
        info["splits"] = []
        for split in splits.get(symbol, []):
            move = close_moves.get(split["date"])
            if move is None:
                continue                                  # outside the stored range
            unadjusted = split["denominator"] / split["numerator"] - 1.0
            info["splits"].append({"date": split["date"], "ratio": split["ratio"],
                                   "close_change_pct": move * 100, "unadjusted_change_would_be_pct": unadjusted * 100})
            if abs(move - unadjusted) < 0.10:
                problems.append(f"{symbol}: the {split['ratio']} split of {split['date']} shows in close ({move:+.1%})")
        for (expected_symbol, day), ratio in EXPECTED_SPLITS.items():
            if expected_symbol == symbol and rows[0][0] < day <= rows[-1][0]:
                if not any(split["date"] == day and split["ratio"] == ratio for split in splits.get(symbol, [])):
                    problems.append(f"{symbol}: the source does not report the {ratio} split of {day}")

        # 6. adj_close is close adjusted for the dividends of the same response
        rebuilt = recompute_adj_close(rows, dividends.get(symbol, []))
        worst = max(range(len(rows)), key=lambda i: abs(rows[i][2] / rebuilt[i] - 1.0))
        difference = abs(rows[worst][2] / rebuilt[worst] - 1.0)
        info["dividends"] = len(dividends.get(symbol, []))
        info["adj_close_vs_recomputed_max_relative_difference"] = difference
        info["adj_close_vs_recomputed_worst_date"] = rows[worst][0]
        if difference > ADJ_CLOSE_TOLERANCE:
            problems.append(f"{symbol}: adj_close differs from close adjusted for the reported dividends by "
                            f"{difference:.2e} on {rows[worst][0]}")
        pending = [dividend for dividend in dividends.get(symbol, []) if dividend["ex_date"] > rows[-1][0]]
        if not pending and rows[-1][2] != rows[-1][1]:
            problems.append(f"{symbol}: adj_close and close differ on the last day ({rows[-1][0]})")
        if any(row[2] > row[1] * (1 + 1e-6) for row in rows):
            problems.append(f"{symbol}: adj_close is above close on some day")
        results["per_symbol"][symbol] = info

    if problems:
        raise CheckFailed("The downloaded prices failed these checks:\n  " + "\n  ".join(problems))
    return results


def compare_with_previous(out_dir: Path, series: dict[str, list[tuple]]) -> list[str]:
    """What changed against the snapshot already on disk, for the log. Never blocks.

    adj_close is not stable to the last digit: the source recomputes it in
    single precision, and two downloads minutes apart differ by up to about
    1e-6 relative on many dates. A new dividend moves every earlier adj_close
    by the dividend yield, about 1e-3. The largest relative difference tells
    the two apart.
    """
    lines = []
    for symbol, rows in series.items():
        path = out_dir / f"{symbol}.csv"
        if not path.is_file():
            continue
        try:
            old = {day: (close, adj) for day, close, adj in read_csv(path)}
        except (ValueError, OSError) as exc:
            lines.append(f"  {symbol}: previous file not readable ({exc})")
            continue
        new = {day: (close, adj) for day, close, adj in rows}
        shared = sorted(set(old) & set(new))
        parts = []
        for name, column in (("close", 0), ("adj_close", 1)):
            changed = [day for day in shared if price_text(old[day][column]) != price_text(new[day][column])]
            largest = max((abs(new[day][column] / old[day][column] - 1.0) for day in changed), default=0.0)
            parts.append(f"{name} differs on {len(changed)}" + (f" (at most {largest:.1e} relative)" if changed else ""))
        lines.append(f"  {symbol}: {len(shared)} dates in both snapshots, {len(set(new) - set(old))} new, "
                     f"{len(set(old) - set(new))} gone; " + ", ".join(parts))
    return lines


# ---- output ------------------------------------------------------------------------

def write_snapshot(out_dir: Path, downloads: dict[str, dict], checks: dict, first_return_year: int) -> dict:
    """Write the CSV files and the manifest; each file is moved into place when complete."""
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for symbol, item in downloads.items():
        text = csv_text(item["rows"])
        path = out_dir / f"{symbol}.csv"
        temporary = out_dir / f"{symbol}.csv.writing"
        temporary.write_text(text, encoding="utf-8", newline="")
        os.replace(temporary, path)
        files.append({
            "file": relative(path),
            "ticker": symbol,
            "name": item["name"],
            "instrument_type": item["instrument_type"],
            "exchange": item["exchange"],
            "currency": "USD",
            "source": SOURCE_NAME,
            "url_pattern": URL_PATTERN,
            "url": item["url"],
            "downloaded_at": item["downloaded_at"],
            "rows": len(item["rows"]),
            "first_date": item["rows"][0][0],
            "last_date": item["rows"][-1][0],
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "notes": item["notes"],
            "splits": item["splits"],
            "dividends": item["dividends"],
        })
    manifest = {
        "dataset": "v2 market data: daily prices",
        "description": "Daily closing prices of AAPL, MSFT, GOOGL, SPY and QQQ from the last trading day of "
                       f"{first_return_year - 1} to the latest completed trading day, written by "
                       "scripts/download_prices.py. Times are UTC. The splits and dividends are those the source "
                       "returned with the prices; adj_close can be rebuilt from close and the dividends.",
        "source": SOURCE_NAME,
        "url_pattern": URL_PATTERN,
        "user_agent": USER_AGENT,
        "columns": COLUMN_NOTES,
        "number_format": "The source sends single-precision numbers. Each value is written as the shortest decimal "
                         "that reads back as the same single-precision number.",
        "price_cutoff_date": checks["last_date"],
        "files": files,
        "checks": checks,
    }
    manifest_path = out_dir / "manifest.json"
    temporary = out_dir / "manifest.json.writing"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, manifest_path)
    return manifest


def download_prices(out_dir: Path = DEFAULT_OUT_DIR, symbols: tuple[str, ...] = SYMBOLS,
                    first_return_year: int = FIRST_RETURN_YEAR, pause_seconds: float = MIN_PAUSE_SECONDS) -> dict:
    """Download every symbol, check the data, then write the snapshot. Returns the manifest."""
    pause_seconds = max(pause_seconds, MIN_PAUSE_SECONDS)
    now = datetime.now(timezone.utc)
    period1, period2 = request_window(first_return_year, now)
    downloads: dict[str, dict] = {}
    with requests.Session() as session:
        session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        for index, symbol in enumerate(symbols):
            if index:
                time.sleep(pause_seconds)
            print(f"Downloading {symbol} from {SOURCE_NAME}")
            payload, url, downloaded_at = fetch_chart(session, symbol, period1, period2)
            parsed = parse_chart(payload, symbol)
            rows, notes = trim_rows(symbol, parsed["rows"], first_return_year, now)
            first = rows[0][0]
            downloads[symbol] = {
                **parsed,
                "rows": rows,
                "notes": notes,
                "url": url,
                "downloaded_at": downloaded_at,
                "splits": [split for split in parsed["splits"] if split["date"] > first],
                "dividends": [dividend for dividend in parsed["dividends"] if dividend["ex_date"] > first],
            }
            for note in notes:
                print(f"  {note}")
            print(f"  {len(rows)} rows, {rows[0][0]} to {rows[-1][0]}, {len(downloads[symbol]['dividends'])} dividends, "
                  f"{len(downloads[symbol]['splits'])} splits")

    series = {symbol: item["rows"] for symbol, item in downloads.items()}
    checks = run_checks(series,
                        {symbol: item["splits"] for symbol, item in downloads.items()},
                        {symbol: item["dividends"] for symbol, item in downloads.items()})
    changes = compare_with_previous(out_dir, series)
    manifest = write_snapshot(out_dir, downloads, checks, first_return_year)

    print(f"Checks passed: {checks['trading_days']} trading days per symbol, identical calendars, "
          f"longest gap {checks['longest_gap']['calendar_days']} calendar days "
          f"({checks['longest_gap']['from']} to {checks['longest_gap']['to']}).")
    holiday_check = checks["calendar_vs_exchange_holiday_rules"]
    print(f"  {holiday_check['weekdays_without_prices']} weekdays without prices, all exchange holidays "
          f"({len(holiday_check['special_closures'])} special closure: "
          f"{', '.join(holiday_check['special_closures']) or 'none'}); no prices on a holiday or weekend.")
    for symbol, info in checks["per_symbol"].items():
        fall, rise = info["largest_one_day_fall_close"], info["largest_one_day_rise_close"]
        splits_text = "; ".join(f"{split['ratio']} split {split['date']}: close {split['close_change_pct']:+.2f}%"
                                for split in info["splits"]) or "no split"
        print(f"  {symbol}: close moves between {fall['pct']:+.2f}% ({fall['date']}) and {rise['pct']:+.2f}% "
              f"({rise['date']}); {splits_text}; adj_close rebuilt from {info['dividends']} dividends within "
              f"{info['adj_close_vs_recomputed_max_relative_difference']:.1e}")
    if changes:
        print("Against the previous snapshot:")
        print("\n".join(changes))
    print(f"Price cutoff: {manifest['price_cutoff_date']}. Wrote {len(manifest['files'])} CSV files and "
          f"{relative(out_dir / 'manifest.json')}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Download daily prices for the v2 market data")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="Directory for the CSV files and the manifest")
    parser.add_argument("--symbols", nargs="+", default=list(SYMBOLS), help="Symbols to download")
    parser.add_argument("--first-year", type=int, default=FIRST_RETURN_YEAR,
                        help="First calendar year whose return can be computed (the data start one trading day before)")
    parser.add_argument("--pause", type=float, default=MIN_PAUSE_SECONDS,
                        help="Seconds between two requests (never less than one)")
    args = parser.parse_args()
    download_prices(out_dir=Path(args.out_dir), symbols=tuple(args.symbols),
                    first_return_year=args.first_year, pause_seconds=args.pause)


if __name__ == "__main__":
    main()
