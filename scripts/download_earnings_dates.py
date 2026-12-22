"""Earnings-release dates from EDGAR for the v2 market data.

    python scripts/download_earnings_dates.py

Lists every 8-K that carries Item 2.02 (Results of Operations and Financial
Condition) filed by Apple, Microsoft or Alphabet from 2019-01-01 to today, and
writes data/v2/prices/earnings_8k.json.

Source: the EDGAR submissions API, https://data.sec.gov/submissions/CIK<cik>.json.
It holds a company's latest filings (about 1,000 of any form); older ones are
on the pages named under filings.files, which are fetched when they reach into
the requested range. Requests go through sec_http.PoliteSession: the declared
User-Agent from SEC_USER_AGENT, a pause between requests, SEC hosts only.

What is kept per filing: ticker, accession number, filing date, report date,
the acceptance time as EDGAR gives it (UTC) and converted to US Eastern time,
the items, and the URL of the filing's index page on EDGAR.

What is derived here, from EDGAR data alone:

- the release day: the US Eastern calendar date of acceptance. The 8-K's report
  date is usually the same day, but it is the date of the earliest event the
  filing reports and can be several days earlier.
- fiscal_year and fiscal_quarter: the last fiscal quarter that ended before the
  release day (fiscal_quarter_before). Apple's fiscal year ends in late
  September, Microsoft's on June 30, Alphabet's on December 31.
- fiscal_period_end: the period end of the company's own 10-Q or 10-K for that
  quarter, read from the same API. It confirms the derived quarter.
- is_regular_release: true for the quarterly earnings release. Per quarter that
  is the Item 2.02 8-K accepted 14 to 60 days after the quarter's month end and
  closest before the 10-Q or 10-K for the quarter. Any other Item 2.02 8-K (a
  guidance letter, a notice about reporting changes) is kept but flagged, with
  the reason in "note" and no fiscal year or quarter.

The day on which the share price can react is not stored here. It depends on
the trading calendar and is computed by scripts/build_market_v2.py from the
Eastern acceptance time and the dates in data/v2/prices/SPY.csv.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from filings_v2 import CIKS, SUBMISSIONS_URL
from sec_http import PoliteSession, get_checked, utc_now

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_PATH = PROJECT_ROOT / "data" / "v2" / "prices" / "earnings_8k.json"
START_DATE = "2019-01-01"
FORM = "8-K"
ITEM = "2.02"
PERIODIC_FORMS = ("10-Q", "10-K")

PAGE_URL = "https://data.sec.gov/submissions/{name}"
INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession_nodash}/{accession}-index.htm"
EASTERN = ZoneInfo("America/New_York")

# Month in which the fiscal year ends. Apple's year ends on the last Saturday of September.
FISCAL_YEAR_END_MONTH = {"AAPL": 9, "MSFT": 6, "GOOGL": 12}
# A quarterly release comes this many days after the quarter's month end (observed: 18 to 35).
REGULAR_LAG_DAYS = (14, 60)
# A 10-Q or 10-K belongs to a quarter when its period ends within this many days of the month end
# (Apple's quarters end on a Saturday, from six days before the month end to one day after).
PERIOD_END_TOLERANCE_DAYS = 7


def relative(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


# ---- pure helpers ------------------------------------------------------------------

def to_eastern(acceptance: str) -> datetime:
    """EDGAR's acceptanceDateTime ('2026-11-02T21:30:23.000Z', UTC) as a US Eastern datetime.

    The value is real UTC: Apple's releases are accepted at 20:30Z in summer and
    21:30Z in winter, which is 16:30 in New York on both sides of the clock change.
    """
    if not acceptance.endswith("Z"):
        raise ValueError(f"acceptance time {acceptance!r} does not end in Z; the API's format has changed")
    moment = datetime.strptime(acceptance[:-1].split(".")[0], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    return moment.astimezone(EASTERN)


def month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def fiscal_quarter_before(ticker: str, day: date) -> tuple[int, int, date]:
    """(fiscal_year, fiscal_quarter, quarter_end) of the last fiscal quarter that ended before `day`.

    quarter_end is the last day of the quarter's closing month. Apple's quarters
    end on a Saturday close to it (from six days before to one day after in
    2018-2026), which makes no difference for a release published weeks
    afterwards. The fiscal year is named after the calendar year in which it ends.
    """
    year_end_month = FISCAL_YEAR_END_MONTH[ticker]
    year, month = day.year, day.month
    while True:
        month -= 1
        if month == 0:
            year, month = year - 1, 12
        if (year_end_month - month) % 3 == 0:
            break
    quarter = 4 - ((year_end_month - month) % 12) // 3
    fiscal_year = year if month <= year_end_month else year + 1
    return fiscal_year, quarter, month_end(year, month)


def index_url(cik: str, accession: str) -> str:
    return INDEX_URL.format(cik=int(cik), accession_nodash=accession.replace("-", ""), accession=accession)


def filing_rows(block: dict) -> list[dict]:
    """The API's column arrays as one dict per filing."""
    keys = ("accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "form", "items", "primaryDocument")
    return [{key: block[key][i] for key in keys} for i in range(len(block["accessionNumber"]))]


def has_item(row: dict, item: str = ITEM) -> bool:
    return item in [part.strip() for part in row["items"].split(",")]


def find_periodic_report(reports: list[dict], quarter: int, quarter_end: date) -> dict | None:
    """The company's 10-Q (quarters 1 to 3) or 10-K (quarter 4) whose period ends at this quarter end."""
    form = "10-K" if quarter == 4 else "10-Q"
    matches = [report for report in reports
               if report["form"] == form and report["reportDate"]
               and abs((date.fromisoformat(report["reportDate"]) - quarter_end).days) <= PERIOD_END_TOLERANCE_DAYS]
    return min(matches, key=lambda report: report["filingDate"]) if matches else None


def describe_events(ticker: str, cik: str, filings: list[dict], reports: list[dict]) -> list[dict]:
    """One record per Item 2.02 8-K, oldest first, with the fiscal period and the regular-release flag.

    filings: the company's 8-K rows with Item 2.02 inside the date range.
    reports: its 10-Q and 10-K rows (any date), used to confirm each quarter.

    Within a fiscal quarter the regular release is the filing accepted 14 to 60
    days after the quarter's month end and closest before the quarter's 10-Q or
    10-K (the last one in that window when no such report is on EDGAR yet).
    """
    prepared = []
    for row in sorted(filings, key=lambda row: (row["acceptanceDateTime"], row["accessionNumber"])):
        accepted = to_eastern(row["acceptanceDateTime"])
        fiscal_year, quarter, quarter_end = fiscal_quarter_before(ticker, accepted.date())
        prepared.append({"row": row, "accepted": accepted, "fiscal_year": fiscal_year, "quarter": quarter,
                         "quarter_end": quarter_end, "lag": (accepted.date() - quarter_end).days})

    by_quarter: dict[tuple[int, int], list[dict]] = {}
    for item in prepared:
        by_quarter.setdefault((item["fiscal_year"], item["quarter"]), []).append(item)
    for (fiscal_year, quarter), group in by_quarter.items():
        periodic = find_periodic_report(reports, quarter, group[0]["quarter_end"])
        periodic_accepted = to_eastern(periodic["acceptanceDateTime"]) if periodic else None
        in_window = [item for item in group if REGULAR_LAG_DAYS[0] <= item["lag"] <= REGULAR_LAG_DAYS[1]]
        candidates = [item for item in in_window if periodic is None or item["accepted"] <= periodic_accepted]
        release = candidates[-1] if candidates else None
        for item in group:
            item["periodic"] = periodic if item is release else None
            if item is release:
                item["note"] = None
            elif item not in in_window:
                item["note"] = (f"Not a quarterly release: accepted {item['lag']} days after the month end of the "
                                f"last fiscal quarter ({item['quarter_end'].isoformat()}); a release comes "
                                f"{REGULAR_LAG_DAYS[0]} to {REGULAR_LAG_DAYS[1]} days after.")
            elif item not in candidates:
                item["note"] = (f"Not the quarterly release: accepted after the {periodic['form']} for fiscal "
                                f"{fiscal_year} Q{quarter} was filed ({periodic['filingDate']}).")
            else:
                item["note"] = (f"Not the quarterly release: fiscal {fiscal_year} Q{quarter} has another Item {ITEM} "
                                f"8-K, {release['row']['accessionNumber']} accepted on "
                                f"{release['accepted'].date().isoformat()}, closer to the "
                                f"{periodic['form'] if periodic else '10-Q or 10-K'} for the quarter; that one is "
                                "taken as the release.")

    events = []
    for item in prepared:
        row, periodic, regular = item["row"], item["periodic"], item["note"] is None
        events.append({
            "ticker": ticker,
            "cik": cik,
            "form": row["form"],
            "accession": row["accessionNumber"],
            "filed_date": row["filingDate"],
            "report_date": row["reportDate"],
            "accepted_at_utc": row["acceptanceDateTime"].split(".")[0] + "Z",
            "accepted_at_et": item["accepted"].isoformat(),
            "items": [part.strip() for part in row["items"].split(",")],
            "index_url": index_url(cik, row["accessionNumber"]),
            "primary_document": row["primaryDocument"],
            "is_regular_release": regular,
            "fiscal_year": item["fiscal_year"] if regular else None,
            "fiscal_quarter": item["quarter"] if regular else None,
            "fiscal_period_end": periodic["reportDate"] if periodic else None,
            "periodic_report": ({"form": periodic["form"], "accession": periodic["accessionNumber"],
                                 "filed_date": periodic["filingDate"],
                                 "accepted_at_et": to_eastern(periodic["acceptanceDateTime"]).isoformat()}
                                if periodic else None),
            "quarter_month_end_before_release": item["quarter_end"].isoformat(),
            "days_after_quarter_month_end": item["lag"],
            "note": item["note"],
        })
    return events


def count_by_year(events: list[dict]) -> dict[str, dict[str, dict[str, int]]]:
    """ticker -> filing year -> {"item_2_02_8k": n, "regular_releases": n}."""
    counts: dict[str, dict[str, dict[str, int]]] = {}
    for event in events:
        year = counts.setdefault(event["ticker"], {}).setdefault(
            event["filed_date"][:4], {"item_2_02_8k": 0, "regular_releases": 0})
        year["item_2_02_8k"] += 1
        year["regular_releases"] += int(event["is_regular_release"])
    return counts


# ---- download ----------------------------------------------------------------------

def download_company(session: PoliteSession, ticker: str, cik: str, start_date: str) -> tuple[list[dict], list[dict], str]:
    """(all filing rows, source records, entity name) for one company, back to start_date."""
    sources, rows = [], []

    def fetch(url: str) -> dict:
        print(f"Downloading {ticker} filing list from {url}")
        response = get_checked(session, url)
        payload = response.json()
        sources.append({"ticker": ticker, "cik": cik, "url": url, "downloaded_at": utc_now(),
                        "response_bytes": len(response.content),
                        "response_sha256": hashlib.sha256(response.content).hexdigest()})
        return payload

    main = fetch(SUBMISSIONS_URL.format(cik=cik))
    page_rows = filing_rows(main["filings"]["recent"])
    sources[-1].update(filings=len(page_rows), filing_from=min(row["filingDate"] for row in page_rows),
                       filing_to=max(row["filingDate"] for row in page_rows))
    rows += page_rows
    for page in main["filings"]["files"]:
        if page["filingTo"] < start_date:
            continue
        page_rows = filing_rows(fetch(PAGE_URL.format(name=page["name"])))
        sources[-1].update(filings=len(page_rows), filing_from=min(row["filingDate"] for row in page_rows),
                           filing_to=max(row["filingDate"] for row in page_rows))
        rows += page_rows
    accessions = [row["accessionNumber"] for row in rows]
    if len(accessions) != len(set(accessions)):
        raise RuntimeError(f"{ticker}: an accession number appears on two pages of the filing list")
    if min(row["filingDate"] for row in rows) > start_date:
        raise RuntimeError(f"{ticker}: the filing list starts after {start_date}")
    return rows, sources, main.get("name", "")


def build_snapshot(per_company: dict[str, tuple[list[dict], list[dict], str]], start_date: str, end_date: str) -> dict:
    """The JSON document from the downloaded filing lists. No network."""
    events, sources, other_forms, names = [], [], {}, {}
    for ticker, (rows, company_sources, name) in per_company.items():
        cik = CIKS[ticker]
        names[ticker] = name
        sources += company_sources
        in_range = [row for row in rows if start_date <= row["filingDate"] <= end_date and has_item(row)]
        for row in in_range:
            if row["form"] != FORM:
                other_forms.setdefault(ticker, []).append(
                    {"form": row["form"], "accession": row["accessionNumber"], "filed_date": row["filingDate"]})
        reports = [row for row in rows if row["form"] in PERIODIC_FORMS]
        events += describe_events(ticker, cik, [row for row in in_range if row["form"] == FORM], reports)
    return {
        "dataset": "v2 market data: earnings-release dates",
        "description": f"Every {FORM} with Item {ITEM} (Results of Operations and Financial Condition) filed by "
                       f"Apple, Microsoft and Alphabet from {start_date} to {end_date}, written by "
                       "scripts/download_earnings_dates.py.",
        "source": "SEC EDGAR submissions API",
        "url_pattern": SUBMISSIONS_URL.replace("{cik}", "<10-digit CIK>")
                       + " and, for older filings, " + PAGE_URL.replace("{name}", "<page named under filings.files>"),
        "downloaded_at": max(source["downloaded_at"] for source in sources),
        "filter": {"form": FORM, "item": ITEM, "filed_from": start_date, "filed_to": end_date},
        "entities": names,
        "notes": {
            "accepted_at_et": "EDGAR's acceptanceDateTime is UTC; accepted_at_et is the same moment in US Eastern "
                              "time with its UTC offset. It is when EDGAR accepted the filing. When the press "
                              "release itself became public is not in this file.",
            "report_date": "the 8-K's date of the earliest event reported, as EDGAR lists it. Usually the release "
                           "day, sometimes a few days earlier; the release day used here is the Eastern date of "
                           "acceptance.",
            "fiscal_period": "fiscal_year and fiscal_quarter name the last fiscal quarter that ended before the "
                             "release day (fiscal years end: AAPL late September, MSFT June 30, GOOGL December 31; "
                             "a fiscal year is named after the calendar year in which it ends). "
                             "fiscal_period_end is the period end of the company's own 10-Q or 10-K for that "
                             "quarter and confirms it; periodic_report names that filing, its filing date "
                             "and when EDGAR accepted it.",
            "is_regular_release": f"true for the quarterly earnings release: per fiscal quarter, the Item {ITEM} 8-K "
                                  f"accepted {REGULAR_LAG_DAYS[0]} to {REGULAR_LAG_DAYS[1]} days after the "
                                  "quarter's month end and closest before the 10-Q or 10-K for that quarter. Other "
                                  f"Item {ITEM} filings are kept with false, no fiscal_year or fiscal_quarter, and "
                                  "the reason in note.",
            "days_after_quarter_month_end": "days from quarter_month_end_before_release, the last day of the "
                                            "closing month of the last fiscal quarter that ended before the "
                                            "release day, to the Eastern date of acceptance. Apple's quarters end "
                                            "on a Saturday up to six days before or one day after that month end.",
            "reaction_day": "not stored here: scripts/build_market_v2.py derives it from accepted_at_et and the "
                            "trading dates in data/v2/prices/SPY.csv.",
        },
        "sources": sources,
        "other_forms_with_item_2_02": other_forms,
        "counts_by_filing_year": count_by_year(events),
        "events": events,
    }


def check_snapshot(snapshot: dict) -> list[str]:
    """Lines describing everything unusual in the events. Raises when the data contradict the rules."""
    lines, problems = [], []
    accessions = [event["accession"] for event in snapshot["events"]]
    if len(accessions) != len(set(accessions)):
        problems.append("an accession number appears twice")
    for event in snapshot["events"]:
        label = f"{event['ticker']} {event['accession']} (filed {event['filed_date']})"
        if event["accepted_at_et"][:10] != event["filed_date"]:
            lines.append(f"{label}: accepted on {event['accepted_at_et'][:10]} Eastern, filing date differs")
        if event["report_date"] != event["filed_date"]:
            lines.append(f"{label}: report date {event['report_date']} is not the filing date")
        if not event["is_regular_release"]:
            lines.append(f"{label}: {event['note']}")
            continue
        if event["periodic_report"] is None:
            lines.append(f"{label}: no 10-Q or 10-K on EDGAR yet for fiscal {event['fiscal_year']} "
                         f"Q{event['fiscal_quarter']}; the quarter is not confirmed")
        elif (datetime.fromisoformat(event["periodic_report"]["accepted_at_et"])
              < datetime.fromisoformat(event["accepted_at_et"])):
            problems.append(f"{label}: the {event['periodic_report']['form']} for its quarter was accepted before it")
    quarters: dict[tuple, int] = {}
    for event in snapshot["events"]:
        if event["is_regular_release"]:
            key = (event["ticker"], event["fiscal_year"], event["fiscal_quarter"])
            quarters[key] = quarters.get(key, 0) + 1
    if any(count != 1 for count in quarters.values()):
        problems.append("a fiscal quarter has more than one regular release")
    for ticker, by_year in snapshot["counts_by_filing_year"].items():
        for year, count in sorted(by_year.items()):
            if count["item_2_02_8k"] != 4 or count["regular_releases"] != 4:
                lines.append(f"{ticker} {year}: {count['item_2_02_8k']} Item {ITEM} 8-K filings, "
                             f"{count['regular_releases']} regular releases")
    for ticker, others in snapshot["other_forms_with_item_2_02"].items():
        lines.append(f"{ticker}: {len(others)} filing(s) of another form carry Item {ITEM} and are not included: "
                     + ", ".join(f"{other['form']} {other['accession']}" for other in others))
    if problems:
        raise RuntimeError("The EDGAR data contradict the rules of this script:\n  " + "\n  ".join(problems))
    return lines


def download_earnings_dates(out_path: Path = DEFAULT_OUT_PATH, start_date: str = START_DATE) -> dict:
    end_date = datetime.now(EASTERN).date().isoformat()
    per_company = {}
    with PoliteSession() as session:
        for ticker, cik in CIKS.items():
            per_company[ticker] = download_company(session, ticker, cik, start_date)
        print(f"SEC requests made: {session.request_count}")
    snapshot = build_snapshot(per_company, start_date, end_date)
    unusual = check_snapshot(snapshot)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = out_path.with_name(out_path.name + ".writing")
    temporary.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, out_path)

    for ticker, by_year in snapshot["counts_by_filing_year"].items():
        total = sum(count["item_2_02_8k"] for count in by_year.values())
        regular = sum(count["regular_releases"] for count in by_year.values())
        years = ", ".join(f"{year}: {count['item_2_02_8k']}" for year, count in sorted(by_year.items()))
        print(f"{ticker}: {total} Item {ITEM} 8-K filings, {regular} regular releases ({years})")
    if unusual:
        print("Worth knowing:")
        for line in unusual:
            print(f"  {line}")
    print(f"Wrote {len(snapshot['events'])} events to {relative(out_path)}")
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description="List earnings-release 8-K filings (Item 2.02) from EDGAR")
    parser.add_argument("--out", default=str(DEFAULT_OUT_PATH), help="Output JSON path")
    parser.add_argument("--start-date", default=START_DATE, help="Earliest filing date, YYYY-MM-DD")
    args = parser.parse_args()
    download_earnings_dates(out_path=Path(args.out), start_date=args.start_date)


if __name__ == "__main__":
    main()
