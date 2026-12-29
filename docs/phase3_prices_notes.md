# Phase 3C notes: share prices and earnings-release dates

Written 2026-12-22. Everything below was measured or read in that session; where
something could not be checked, it says so.

The figures built from these files describe what happened. There are 32 quarterly
releases per company, so the returns around them are a small sample: they support no
statement about causes and no forecast (section 7.3).

## 1. What was built

Daily prices of AAPL, MSFT, GOOGL and two benchmark funds (SPY for the S&P 500, QQQ for
the Nasdaq-100), the dates and times of the three companies' earnings releases, and a
SQLite database with both and two views on top. The agent reads only the local files;
the two download scripts are the only code that goes online.

| File | What it is |
|---|---|
| `scripts/download_prices.py` | Downloads the five price series, checks them, writes the CSV files and the manifest |
| `scripts/download_earnings_dates.py` | Lists the 8-K filings with Item 2.02 from EDGAR, writes `earnings_8k.json` |
| `scripts/build_market_v2.py` | Builds the tables and views, offline; holds the reaction-day rule |
| `data/v2/prices/<TICKER>.csv` | `date,close,adj_close`, one row per trading day, five files |
| `data/v2/prices/manifest.json` | Per price file: source, URL, download time, rows, first and last date, SHA-256; splits, dividends and check results |
| `data/v2/prices/earnings_8k.json` | The Item 2.02 filings, with source URLs, download times and response hashes |
| `data/v2/market.db` | `prices_daily`, `earnings_events`, `market_meta`, and the views `earnings_reactions` and `annual_returns` |
| `tests/test_market_v2.py` | 47 tests, offline |
| `docs/phase3_prices_notes.md` | This file |

Nothing that existed before was changed. `data/v2/financials.db` was not written to;
`--into-existing` was tried on a copy of it in a scratch directory (section 7.4).

Headline results:

- Price cutoff: **2026-12-21**, the last completed trading day when the files were
  downloaded (about 02:12 New York time on 2026-12-22). The first row is 2018-12-31.
- 2,005 rows per symbol, 10,025 in all. The five symbols have exactly the same dates, and
  those dates are exactly the sessions of the New York Stock Exchange by its holiday
  rules: no day missing, none extra.
- Neither split is visible: Apple's close changes by +3.39% on 2020-08-31 and Alphabet's
  by -2.46% on 2022-07-18.
- `adj_close` equals `close` adjusted for the dividends that came with the same response,
  to within 5.5e-7.
- 98 filings with Item 2.02: Apple 33, Microsoft 32, Alphabet 33. 96 of them are
  quarterly releases, 32 per company, four in every calendar year from 2019 to 2026. The
  other two are a guidance letter (Apple, 2019) and a notice about reporting changes
  (Alphabet, 2023).
- All 98 were accepted by EDGAR after 16:00 Eastern on a trading day, Monday to Thursday,
  so every reaction day is the next calendar day.
- Returns were not cross-checked against a second price vendor: none was reachable
  (section 3.1). Two comparisons with figures printed in the companies' 10-Ks agree
  (section 3.5).

## 2. Rebuild commands

```bash
# Prices: 5 requests to Yahoo Finance, one per symbol, one second apart. No key, no login.
.venv/bin/python scripts/download_prices.py

# Earnings releases: 5 requests to data.sec.gov. Needs SEC_USER_AGENT in .env.
.venv/bin/python scripts/download_earnings_dates.py

# The database, offline, about 0.3 seconds. Writes data/v2/market.db.
.venv/bin/python scripts/build_market_v2.py

# The same objects into a database that already exists. Only these five objects are replaced.
.venv/bin/python scripts/build_market_v2.py --db <path> --into-existing

# The tests (47 tests, about 6 seconds, no network).
.venv/bin/python -m pytest tests/test_market_v2.py -q
```

Each download script writes nothing unless every request succeeds and every check passes.
The build verifies the SHA-256 of each CSV file against the manifest before reading it.

After a new price download the cutoff, the hashes and the download times change, and
`adj_close` changes in its last digits even for old dates (section 8, item 1). After a new
earnings download the download time changes, and the list of filings once a new release
has been filed. The database then has to be rebuilt, and the figures quoted in these
notes brought up to date: `test_the_database_in_the_data_directory_is_current` and
`test_the_notes_quote_the_snapshot` fail until both are done.

## 3. Prices

### 3.1 Source

Yahoo Finance's chart endpoint:

```
https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?period1=<epoch>&period2=<epoch>&interval=1d&events=div%2Csplits
```

It answered with JSON to a plain request: no API key, no cookie, no login. The User-Agent
sent is `Mozilla/5.0 (compatible; research-data-script)`, with no name and no address.
One request per symbol, at least one second apart (the script cannot be told to wait
less). In the whole session Yahoo received 11 requests: one probe and two runs of five.

The endpoint is not a documented API. It can change or be withdrawn, and its terms of use
were not reviewed. If it ever answers with a login page, a key request or a browser check,
the script stops with an error that says not to work around it.

Other sources tried, one or two requests each, none usable without circumvention:

| Source | What happened |
|---|---|
| Stooq CSV endpoint (`stooq.com/q/d/l/`) | HTTP 200 with an HTML page asking for JavaScript to verify the browser. Not worked around; Stooq was dropped |
| Nasdaq historical quote API | The connection was reset (HTTP/2 stream error) |
| FRED CSV (`fredgraph.csv`, S&P 500 index) | HTTP/2 stream error with curl, a 30-second read timeout with a plain request |

So there is one price source, and no second vendor to compare it with.

### 3.2 What `close` and `adj_close` are

| Column | Meaning | How it was checked |
|---|---|---|
| `date` | Trading day, the New York calendar date of the session | The bar timestamps are 09:30 New York time |
| `close` | Closing price in USD, restated for share splits only. A price level; dividends are not added back | The two splits are not visible (3.4); average repurchase prices in the 10-Ks sit inside the range of closes (3.5) |
| `adj_close` | `close` also adjusted for cash dividends: every close before an ex-dividend date is multiplied by (1 - dividend / previous close). `adj_close(b) / adj_close(a) - 1` is the total return from a to b with dividends reinvested | Rebuilt from `close` and the dividends in the same response: largest relative difference 4.5e-7 to 5.5e-7 per symbol |

Yahoo returns both series, so both are kept under the names the task asked for. Two
consequences of the definition:

- The level of `adj_close` is not a price anyone paid, and old values move down with every
  later dividend. Only ratios within one snapshot mean something.
- On the last day `adj_close` equals `close`. QQQ's latest dividend went ex on the cutoff
  day itself (2026-12-21, $1.181), SPY's on 2026-12-18 ($2.337).

The response carries the splits and dividends behind the series. They are stored in the
manifest, so the check can be repeated offline (a test does).

### 3.3 The snapshot

| File | Instrument (as the source names it) | Rows | First date | Last date | Downloaded (UTC) | SHA-256 (first 12) | Dividends | Split |
|---|---|---|---|---|---|---|---|---|
| `AAPL.csv` | Apple Inc., NasdaqGS | 2,005 | 2018-12-31 | 2026-12-21 | 2026-12-22T07:11:59Z | `7e55f5bdfda8` | 32 | 4:1 on 2020-08-31 |
| `MSFT.csv` | Microsoft Corporation, NasdaqGS | 2,005 | 2018-12-31 | 2026-12-21 | 2026-12-22T07:12:01Z | `d1cdf73713b8` | 32 | none |
| `GOOGL.csv` | Alphabet Inc. (Class A), NasdaqGS | 2,005 | 2018-12-31 | 2026-12-21 | 2026-12-22T07:12:02Z | `585331bed279` | 11 | 20:1 on 2022-07-18 |
| `SPY.csv` | State Street SPDR S&P 500 ETF Trust, NYSEArca | 2,005 | 2018-12-31 | 2026-12-21 | 2026-12-22T07:12:03Z | `2dad1a64ec7c` | 32 | none |
| `QQQ.csv` | Invesco QQQ Trust, NasdaqGM | 2,005 | 2018-12-31 | 2026-12-21 | 2026-12-22T07:12:04Z | `288ae6a63610` | 32 | none |

The full hashes, the request URLs and every dividend are in `manifest.json`. Alphabet's
first dividend is 2024-06-10 ($0.20).

Number format: the source sends single-precision numbers widened to doubles (39.435
arrives as 39.435001373291016). Each value is written as the shortest decimal that reads
back as the same single-precision number, so the files hold what was sent and no padding.
All 20,050 values are exact single-precision numbers.

A bar dated today is kept only from 16:30 New York time on. The download ran at about
02:12 New York time, hours before the session of 2026-12-22 opened, and the last bar in
the files is 2026-12-21.

### 3.4 Checks, run by the download script on every run

Nothing is written if one fails. Results of the final run:

| Check | Result |
|---|---|
| The five symbols have identical trading dates | Yes: 2,005 each |
| No gap longer than 5 calendar days | Longest is 4 (a weekend next to a Monday or Friday holiday) |
| Every weekday without prices is an exchange holiday; no prices on a holiday or weekend | 76 weekdays without prices, all explained; no session on a closed day |
| No non-positive or non-finite price | None. Lowest closes: AAPL 35.5475, MSFT 97.4, GOOGL 51.2735, SPY 222.95, QQQ 149.82 |
| No one-day move beyond 30% in either column | Largest is +15.51% (MSFT, 2026-07-30) |
| The splits the source reports are not visible in `close`; the two expected splits are reported | See below |
| `adj_close` can be rebuilt from `close` and the dividends | Within 4.5e-7 to 5.5e-7 (tolerance 1e-4) |
| `adj_close` never above `close`, and equal to it on the last day | Holds |

The calendar check compares the dates with the New York Stock Exchange's holiday rules,
coded in the script: nine holidays, Juneteenth from 2022, a Sunday holiday observed on
Monday and a Saturday one on Friday, except that there is no Friday closure when New
Year's Day falls on a Saturday (2021-12-31 was a session, and it is in the data).

| Weekdays without prices, 2019-01-01 to 2026-12-21 | Count |
|---|---|
| Good Friday, Martin Luther King Jr. Day, Washington's Birthday, Memorial Day, Independence Day, Labor Day, Thanksgiving Day | 8 each |
| New Year's Day (not observed in 2022), Christmas Day (2026's is after the cutoff) | 7 each |
| Juneteenth (2022 to 2026) | 5 |
| 2025-01-09, the one closure outside the rules | 1 |

Trading days per year: 252, 253, 252, 251, 250, 252, 250 for 2019 to 2025, and 244 in 2026
up to the cutoff.

The splits:

| Split | `close` the day before | `close` on the split date | Change | An unadjusted series would show |
|---|---|---|---|---|
| Apple 4-for-1, 2020-08-31 | 124.8075 (2020-08-28) | 129.04 | +3.39% | -75% |
| Alphabet 20-for-1, 2022-07-18 | 111.7775 (2022-07-15) | 109.03 | -2.46% | -95% |

Largest one-day moves in `close`:

| Symbol | Largest fall | Largest rise |
|---|---|---|
| AAPL | -12.86% (2020-03-16) | +15.33% (2025-04-09) |
| MSFT | -14.74% (2020-03-16) | +15.51% (2026-07-30) |
| GOOGL | -12.64% (2026-10-29) | +10.22% (2024-04-26) |
| SPY | -10.94% (2020-03-16) | +10.50% (2025-04-09) |
| QQQ | -11.98% (2020-03-16) | +12.00% (2025-04-09) |

Microsoft's +15.51% and Alphabet's -12.64% are reaction days of earnings releases. Both
levels held on the following days (Microsoft's close went from 390.54 to 451.10, then
464.72, 487.65, 492.81; Alphabet's from 324.89 to 283.82, then 279.84, 278.99), so they
are moves, not bad values.

### 3.5 Comparison with figures printed in the 10-Ks

No second vendor could be reached, so these are the only independent figures the prices
were compared with. Both come from PDFs already in `data/v2/pdfs`.

**Apple's five-year total return table** (fiscal 2026 10-K, PDF pages 25 and 26): $100
invested at the close of 2021-09-24, dividends reinvested, whole dollars. Computed from
`adj_close` at the last trading day of each fiscal year:

| | 2022-09-23 | 2023-09-29 | 2024-09-27 | 2025-09-26 | 2026-09-25 |
|---|---|---|---|---|---|
| Apple, printed | 103 | 118 | 158 | 178 | 238 |
| AAPL, from `adj_close` | 103.0 | 117.9 | 157.6 | 177.6 | 238.0 |
| S&P 500 Index, printed | 84 | 99 | 135 | 158 | 187 |
| SPY, from `adj_close` | 84.1 | 99.3 | 134.5 | 157.7 | 185.8 |

All five Apple figures round to the printed dollars. SPY is a fund that tracks the index
and charges a fee, and the 10-K does not say on which dates the index is measured; it is
within one dollar of the index for four of the five years and 1.2 below after five.
This is a rough check in whole dollars over fiscal-year windows, not a vendor comparison.

**Average price paid in share repurchases** (10-K, Item 5), against the closes of the same
window. Purchases are made during the day, so the average is not a mean of closes; it
should sit inside their range and near their mean:

| Company and window | Average price paid | Mean close | Lowest and highest close |
|---|---|---|---|
| AAPL 2026-06-28 to 2026-08-01 | 317.45 | 319.23 | 281.74 to 340.08 |
| AAPL 2026-08-02 to 2026-08-29 (open market) | 309.66 | 309.86 | 302.25 to 319.70 |
| AAPL 2026-08-30 to 2026-09-26 | 329.22 | 329.91 | 315.34 to 341.07 |
| MSFT April 2026 | 398.88 | 401.90 | 369.37 to 432.92 |
| MSFT May 2026 | 416.81 | 417.59 | 405.21 to 450.24 |
| MSFT June 2026 | 396.19 | 394.93 | 352.83 to 460.52 |
| GOOGL October 2025 (Class A) | 253.20 | 254.17 | 236.57 to 281.48 |
| GOOGL November 2025 (Class A) | 286.00 | 292.93 | 276.41 to 323.44 |

All eight are inside the range, between 2.4% below and 0.3% above the mean close. Sources:
Apple fiscal 2026 10-K PDF page 25, Microsoft fiscal 2026 10-K PDF page 32, Alphabet 2025
10-K PDF page 27. This supports the level of `close` in 2025 and 2026; it says nothing
about earlier years.

## 4. Earnings releases

### 4.1 Source and what is kept

EDGAR's submissions API, `https://data.sec.gov/submissions/CIK<cik>.json`, plus the older
pages it names under `filings.files`. Requests go through `scripts/sec_http.py`
(`PoliteSession`: the declared User-Agent from `SEC_USER_AGENT`, a pause between requests,
SEC hosts only). Downloaded 2026-12-22T07:41:56Z, five requests:

| Company | Page | Filings on it | From | To |
|---|---|---|---|---|
| Apple | `CIK0000320193.json` | 1,000 | 2015-10-27 | 2026-12-17 |
| Microsoft | `CIK0000789019.json` | 1,004 | 2020-12-02 | 2026-12-15 |
| Microsoft | `CIK0000789019-submissions-001.json` | 2,000 | 2008-10-01 | 2020-11-24 |
| Alphabet | `CIK0001652044.json` | 1,000 | 2023-11-03 | 2026-12-17 |
| Alphabet | `CIK0001652044-submissions-001.json` | 1,764 | 2015-10-02 | 2023-10-30 |

Kept: every form 8-K whose items include 2.02, filed from 2019-01-01 to 2026-12-22. That
is 98 filings. No other form (an 8-K/A, for example) carries Item 2.02 in that range.

Per filing the JSON has the ticker, the accession number, the filing date, the report
date, the acceptance time as EDGAR gives it (UTC) and in US Eastern time, the items, the
URL of the filing's index page, and the fields derived in 4.3 and 4.5. The response size
and SHA-256 of each page are recorded. The run before this one, at 07:17:40Z, received
the same five pages byte for byte (same sizes and hashes) and gave the same 98 events;
it was repeated only because two explanatory sentences that the script writes into the
file were corrected.

In the whole session SEC received 30 requests: four runs of the script (five each), one
run that saved the filing lists to a scratch directory, and five single pages (three 8-K
documents and two index pages, sections 4.2 and 4.4).

### 4.2 Counts per company and year

Item 2.02 filings by filing year; the number of quarterly releases is four in every cell.

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
|---|---|---|---|---|---|---|---|---|---|
| Apple | **5** | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 33 |
| Microsoft | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 32 |
| Alphabet | 4 | 4 | 4 | 4 | **5** | 4 | 4 | 4 | 33 |

The two years with five each hold one Item 2.02 filing that is not a quarterly release.
Both documents were read on EDGAR:

- **Apple, 2019-01-02**, accession `0000320193-19-000002`, accepted 16:30:03 Eastern. The
  8-K furnishes a letter to investors that revises the guidance for the first fiscal
  quarter, which had ended on December 29, 2018. It is not an earnings release; the
  release for that quarter followed on 2019-01-29. Apple's close fell 9.96% on 2019-01-03.
- **Alphabet, 2023-04-20**, accession `0001652044-23-000034`, accepted 16:24:04 Eastern,
  items 2.02, 8.01 and 9.01. Item 2.02 refers to Item 8.01, which furnishes a blog post
  about reporting and disclosure topics for the first-quarter results and says those are
  expected on April 25. The release itself is `0001652044-23-000041`, accepted
  2023-04-25 at 16:01:48, which furnishes the press release for the quarter ended March
  31, 2023.

Both are kept in the data with `is_regular_release` false and no fiscal year or quarter.

### 4.3 Which filing is the quarterly release

The rule, applied per company and fiscal quarter: the release is the Item 2.02 8-K accepted
14 to 60 days after the month end of the quarter and closest before the company's 10-Q or
10-K for that quarter. When that report is not on EDGAR yet, the last filing in the window
is taken and the quarter stays unconfirmed (no such case now). Every other Item 2.02
filing is flagged, with the reason in `note`.

A first version of the rule took the earliest filing in the window. It labelled Alphabet's
notice of 2023-04-20 as the release and flagged the real one of 2023-04-25. The listing of
all events showed it, the documents settled it, and the rule was changed.

What the rule rests on, in this data:

- The 96 releases come 18 to 35 days after the quarter's month end (Apple 27 to 34,
  Microsoft 18 to 30, Alphabet 22 to 35).
- Every release has its 10-Q or 10-K on EDGAR, accepted after the release: on the same
  day for 79 of them (Alphabet all 32, Microsoft 27, Apple 20), on the next day for 12
  (Apple), two days later for 3 and 8 and 14 days later for one each (Microsoft; the last
  two are 10-Ks). Microsoft's same-day reports were accepted 2.5 to 9 minutes after the
  8-K.
- The period end of that report is the month end itself for all 64 Microsoft and Alphabet
  quarters. Apple's 32 quarters end on a Saturday, from six days before the month end to
  one day after; the rule accepts up to seven days either way.
- Only the three documents named in 4.2 were opened. The other 95 filings are classified
  by timing alone.

### 4.4 Acceptance times

EDGAR gives `acceptanceDateTime` in UTC with a Z. Apple's releases are accepted at 20:30Z
in summer and 21:30Z in winter, which is 16:30 in New York on both sides of the clock
change, so the value is real UTC and is converted with the `America/New_York` zone. Two
index pages on EDGAR, which show Eastern time, agree with the conversion: accepted
2026-11-02 16:30:23 for `0000320193-26-000024` (winter) and 2020-07-30 18:55:04 for
`0000320193-20-000060` (summer).

All 98 acceptance times lie between 16:01:19 and 18:55:04 Eastern, on a trading day:
Monday 5, Tuesday 36, Wednesday 25, Thursday 32, never a Friday and never the day before
a market holiday.

| Company | Usual time | Others |
|---|---|---|
| Apple | 16:30:03 to 16:35:44 (32 filings) | 18:55:04 on 2020-07-30 |
| Microsoft | 16:02:47 to 16:08:56 (29) | 16:12:57 on 2020-10-27, 16:28:00 on 2023-01-24, 16:41:19 on 2021-07-27 |
| Alphabet | 16:01:19 to 16:03:38 (30) | 16:24:04 on 2023-04-20 (the notice), 16:36:42 on 2021-07-27, 18:40:20 on 2020-07-30 |

The acceptance time is when the 8-K reached EDGAR. The press release may have been public
earlier, through a newswire or the company's website; no such timestamps were collected.
For these filings it makes no difference to the reaction day, because every one of them is
after the close either way.

### 4.5 The fiscal quarter a release reports

The last fiscal quarter that ended before the release day, where the release day is the
Eastern date of acceptance. Fiscal years end in late September (Apple), on June 30
(Microsoft) and on December 31 (Alphabet), and a fiscal year is named after the calendar
year in which it ends, as the companies do: Microsoft's quarter ended 2026-09-30 is the
first quarter of fiscal 2027.

The period end of the matching 10-Q or 10-K is stored next to it (`fiscal_period_end`),
for example 2026-09-26 for Apple's fourth quarter of fiscal 2026. Releases cover:

| Company | First quarter reported | Last quarter reported |
|---|---|---|
| Apple | FY2019 Q1 (released 2019-01-29) | FY2026 Q4 (released 2026-11-02) |
| Microsoft | FY2019 Q2 (released 2019-01-30) | FY2027 Q1 (released 2026-10-28) |
| Alphabet | FY2018 Q4 (released 2019-02-04) | FY2026 Q3 (released 2026-10-28) |

The 8-K's report date was not used for this. It is the date of the earliest event the
filing reports and is earlier than the filing date on four releases (section 8, item 6).
With either date the quarter comes out the same for all 98 filings.

## 5. The reaction day

The day whose close-to-close return can first reflect the filing. A pure function,
`reaction_day(accepted_at, trading_days)` in `scripts/build_market_v2.py`; the trading
calendar is the set of dates in `SPY.csv`.

| Accepted (US Eastern) | `timing` | Reaction day |
|---|---|---|
| 16:00:00 or later | `after_close` | The next trading day |
| Before 09:30:00 | `before_open` | The same day |
| 09:30:00 to 15:59:59 | `intraday` | The same day; its return includes trading before the news |
| Any time on a day without trading | `before_open`, or `after_close` from 16:00 | The next trading day |
| On a day outside the price data, or after the last close in it | by the clock | None: not known yet |

Two worked examples from the data:

1. **Apple, fourth quarter of fiscal 2026.** `0000320193-26-000024` was accepted on Monday
   2026-11-02 at 16:30:23 EST, half an hour after the close. Monday's close cannot reflect
   it, so the reaction day is Tuesday 2026-11-03. AAPL `adj_close` went from 338.06314 to
   331.648, a return of -1.90%. SPY returned +0.30% and QQQ +0.62% that day, so Apple's
   return minus SPY's is -2.20 percentage points.
2. **Microsoft, fourth quarter of fiscal 2026.** `0001193125-26-323632` was accepted on
   Wednesday 2026-07-29 at 16:04:53 EDT. The reaction day is Thursday 2026-07-30: MSFT
   `adj_close` went from 389.05463 to 449.3843, +15.51%, with SPY at +1.68% and QQQ at
   +3.30%; the difference to SPY is +13.83 percentage points. It is the largest one-day
   move of any of the five symbols in the files.

A third, for the late acceptances: Apple's release of 2020-07-30 was accepted at 18:55:04
EDT. Still after the close, so the reaction day is 2020-07-31 (+10.47%).

Every real filing takes the first row of the table on a Monday to Thursday. The other
rows (a Friday, the day before a holiday, before the open, during the session, a day
without trading, the end of the data) are exercised only by synthetic timestamps in the
tests. Early closes at 13:00 are not modelled: a filing at 14:00 on such a day would be
called `intraday`. None of the 98 is near that case.

## 6. Tests

`tests/test_market_v2.py`: 47 tests, about 6 seconds, network refused for the whole
module. They read the tracked files and build the database into pytest's temporary
directory.

- Price files against the manifest; rows per symbol equal to the exchange sessions from
  2018-12-31 to the cutoff; a list of closures and sessions written out by hand; no
  duplicate date; identical calendars; no gap over five days; positive prices; the two
  splits; `adj_close` rebuilt from the dividends, and by hand for the latest dividend.
- The price download run against a stand-in for Yahoo that serves the tracked data: it
  reproduces the five CSV files byte for byte, the stored check results and the manifest's
  explanatory texts, makes one request per symbol, waits at least a second even when asked
  for zero, and writes nothing when it gets an HTML page, a missing day, an unadjusted
  split or a negative price.
- The earnings snapshot: sources, Eastern times, four releases per company and year, the
  two other filings, consecutive quarters confirmed by the periodic reports. The download
  run against a stand-in for EDGAR reproduces all 98 events and the explanatory notes in
  the file, and does not ask for a page that ends before 2019.
- The reaction-day rule: 16:05, a Friday, the day before Thanksgiving, Good Friday, a
  Monday holiday and the 2025 closure, 08:00, 11:00, the boundaries at 09:30 and 16:00,
  weekends and holidays, UTC input in summer and winter, the end of the calendar, a
  datetime without a zone.
- The database: objects and columns, the comments, Apple's 2019 return and the reaction
  of 2019-01-03 recomputed by hand from the CSV, every row of both views recomputed in
  Python, other timings pushed through a modified copy of the snapshot, the views read
  through the agent's SQL tool.
- Building: deterministic; `data/v2/market.db` equals a fresh build; `--into-existing`
  leaves another table, its index and its view untouched and can be repeated; refusals
  for the v1 database, for a database with other tables, for a file that is not a
  database, and for a price file that differs from the manifest.

To check the tests themselves, 19 faults were put into the three scripts one at a time
(the 16:00 boundary, no Eastern conversion, returns from `close`, the difference taken
against QQQ, `is_partial` never set, hashes not checked, the first filing in the window
taken as the release, no pause between requests, and so on). The first pass caught 18;
the calendar check of the download was not covered, a case was added, and all 19 are
caught now. Two more were tried by hand, a changed explanatory text in each download
script; the comparison with the tracked files catches both.

## 7. The database

### 7.1 Objects

`data/v2/market.db`, 716,800 bytes, built with SQLite 3.53.0.

| Object | Rows | Content |
|---|---|---|
| `prices_daily` (table) | 10,025 | `ticker, date, close, adj_close`; primary key (ticker, date) |
| `earnings_events` (table) | 98 | `company_ticker, accession, filed_date, accepted_at_et, timing, reaction_date, fiscal_year, fiscal_quarter, is_regular_release, source_url` |
| `market_meta` (table) | 18 | Key and value: the cutoff, sources, URL patterns, download times, definitions, the rule |
| `earnings_reactions` (view) | 98 | Per event: the stock's, SPY's and QQQ's close-to-close total return on the reaction day in percent, and the stock's minus SPY's in percentage points |
| `annual_returns` (view) | 40 | Per ticker and calendar year: `start_date, end_date, total_return_pct, is_partial` |

Returns are not rounded. `source_url` is the filing's index page on EDGAR.

Every CREATE statement has a block comment inside it, because the agent's SQL tool shows
the stored DDL to the model and SQLite does not keep a comment placed before CREATE. The
comment on `earnings_reactions` says that the figures describe what happened on those
days, do not establish that the release caused the move, and support no forecast.
`market_meta` repeats it under `interpretation`. The DDL of the five objects is 4,287
characters as the tool prints it.

### 7.2 Annual returns

Total return in percent from `adj_close`, calendar years, rounded here to two decimals.

| | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 to 12-21 |
|---|---|---|---|---|---|---|---|---|
| AAPL | 88.96 | 82.31 | 34.65 | -26.40 | 49.01 | 30.71 | 9.05 | 26.24 |
| MSFT | 57.56 | 42.53 | 52.48 | -28.02 | 58.19 | 12.93 | 15.58 | -4.35 |
| GOOGL | 28.18 | 30.85 | 65.30 | -39.09 | 58.32 | 36.01 | 65.99 | -7.05 |
| SPY | 31.22 | 18.33 | 28.73 | -18.18 | 26.18 | 24.89 | 17.72 | 8.46 |
| QQQ | 38.96 | 48.41 | 27.42 | -32.58 | 54.86 | 25.58 | 20.77 | 10.94 |

Each year runs from the last trading day of the year before to the last trading day of
the year: 2022 from 2021-12-31 to 2022-12-30, for example. 2026 has `is_partial = 1`: the
data stop on 2026-12-21, before the year's last weekday. There is no row for 2018, which
has one day.

These were not compared with another vendor's figures.

### 7.3 Reactions to the 96 quarterly releases

What the view holds, per company, 32 releases each (`is_regular_release = 1`):

| | Days up | Days down | Days above SPY | Largest fall | Largest rise | Median absolute move |
|---|---|---|---|---|---|---|
| Apple | 15 | 17 | 17 | -7.35% (2026-07-31) | +10.47% (2020-07-31) | 2.47% |
| Microsoft | 16 | 16 | 17 | -9.99% (2026-01-29) | +15.51% (2026-07-30) | 3.19% |
| Alphabet | 17 | 15 | 19 | -12.64% (2026-10-29) | +10.22% (2024-04-26) | 5.00% |

For scale, the median absolute one-day move over all 2,004 days is 0.93% (Apple), 0.95%
(Microsoft) and 1.04% (Alphabet).

On 80 of the 96 reaction days the move was larger than that median (Apple 25 of 32,
Microsoft 27, Alphabet 28).

How far this goes: these are 32 one-day moves per company. They show that the day after a
release was usually a larger move than an ordinary day, and in which direction it went
each time. They do not show why. Other news reaches the market on the same days, several
of these companies report on the same evening (Microsoft and Alphabet both on 2026-10-28,
for example), and a close-to-close return also contains the whole next session. No
average of 32 moves is a forecast of the next one.

### 7.4 Where the build writes

- Default: `data/v2/market.db`, built as `market.db.building` and moved into place. An
  existing target is replaced only if it holds nothing but these five objects.
- `--db <path> --into-existing`: in one transaction, drops the five objects if present and
  creates them again. Nothing else is touched. The objects are identified by name.
- `data/financials.db` (v1) is refused in both modes.
- No build time is stored, so the same inputs give the same database. Two fresh builds
  were byte-identical here.

`--into-existing` was tried on a copy of `data/v2/financials.db` in a scratch directory,
twice in a row, with the final script: the copy went from 11 to 16 tables and views
(SQLite's own `sqlite_sequence` not counted); the DDL of the 11 others, their 10 indexes
and all their rows (1,757, and 6 in `sqlite_sequence`) were unchanged; `PRAGMA
integrity_check` returned ok; the market objects equalled those of `data/v2/market.db`;
the second run changed no content. A query joining `earnings_reactions` to `companies`
ran through the agent's SQL tool on the copy. `data/v2/financials.db` itself had the same
SHA-256 before and after. It was never opened for writing.

## 8. Anomalies

1. **`adj_close` is not stable to the last digit between downloads.** Two downloads eleven
   minutes apart (07:00 and 07:12 UTC; the second is the snapshot kept) gave identical
   `close` on all 2,005 dates and different `adj_close` on 1,266 to 1,395 dates per symbol,
   by at most 7.6e-7 relative. The values arrive in single precision, and the source
   evidently does not compute them the same way twice. The largest effect on a one-day
   or an annual return is about 0.0001 percentage points. Consequences: the CSV hashes
   change with every download even when nothing happened, and returns should not be
   quoted beyond three decimals.
2. **Stooq, the Nasdaq API and FRED could not be used** (3.1). One price source, no vendor
   cross-check.
3. **Three filings accepted late on 2020-07-30.** Alphabet's 8-K at 18:40:20, Apple's at
   18:55:04 and Microsoft's 10-K at 20:44:46 Eastern, all with the filing date 2020-07-30.
   Every other filing in the set accepted after 18:00 (52 periodic reports) carries the
   next day's filing date. Three late acceptances on one evening, each dated that day,
   look like a delay on EDGAR's side rather than at three companies. That is a guess from
   the pattern: no SEC notice was looked up. The reaction day is 2020-07-31 either way.
4. **The filing date is not the day of acceptance for 52 of the 96 periodic reports**
   (accepted 18:00 to 21:56, dated the next day). For the 98 8-Ks the two dates agree.
   The data use the acceptance time, never the filing date, to place a filing in time.
5. **Two Item 2.02 filings are not releases** (4.2): Apple 2019, Alphabet 2023.
6. **Report date before filing date on four releases:** Microsoft `0001193125-25-256310`
   (filed 2025-10-29, report date 2025-10-28, items 2.02, 7.01, 9.01); Alphabet
   `0001652044-23-000067` (2023-07-25, 2023-07-20), `0001652044-23-000088` (2023-10-24,
   2023-10-18, with Item 5.02) and `0001652044-25-000040` (2025-04-24, 2025-04-23, with
   Item 8.01). The reaction day comes from the acceptance time, so it is not affected.
7. **One closure outside the holiday rules:** 2025-01-09. All five symbols have no row.
   It is listed in the script as the national day of mourning for President Carter; that
   reason is from general knowledge, not from an exchange notice read in this session.
8. **Every real filing is after the close** (section 5). Two of the three branches of the
   rule have no real case.
9. **Large moves on reaction days** (3.4) are in the data as they are.

## 9. What was not verified

- Prices and returns against a second vendor. Only the two 10-K comparisons in 3.5.
- `close` against official exchange closing prices, and the dividend amounts and
  ex-dates against company announcements. The dividends are internally consistent with
  `adj_close`; that is all.
- The exchange's holiday rules and the 2025-01-09 closure against the exchange's own
  calendar. The rules explain every weekday without prices, and no session falls on a
  closed day.
- When each press release became public. Only EDGAR's acceptance time is known (4.4).
  A release published during trading hours and filed after 16:00 would get the next day
  as its reaction day; whether any of the 98 is such a case was not checked against the
  companies' own pages.
- The content of 95 of the 98 filings (4.3).
- Early closes.
- Yahoo's terms of use for this endpoint.
- `scripts/README.md` does not mention the three new scripts: existing files were not to
  be changed.

## 10. What the code that uses this should know

- For quarterly releases filter `is_regular_release = 1`. The other two filings are in
  `earnings_events` and in `earnings_reactions`, flagged.
- The SQL tool returns at most 50 rows. `SELECT * FROM earnings_reactions` has 98 and
  comes back truncated; one company has 33 at most. `annual_returns` has 40.
- A `fiscal_year` in `earnings_events` can lie outside the financial tables: Alphabet's
  first release reports FY2018 Q4, Microsoft's latest FY2027 Q1. The financial tables are
  annual; there are no quarterly figures to join to.
- Use ratios of `adj_close` for returns and `close` for a price level. Do not compare
  `adj_close` levels between two snapshots.
- `annual_returns` is by calendar year, the financial tables by fiscal year. `is_partial`
  marks the unfinished year.
- Nothing after the price cutoff is known. `market_meta` has `price_cutoff_date`.
- The tool reads one database. The market objects are in `data/v2/market.db`; to query
  them next to the financial tables, run the build with `--into-existing` on that
  database. That step was left to whoever integrates this. On the scratch copy it made
  the schema text the tool shows the model grow from 8,420 to 12,712 characters.
- Pointed at `market.db` alone, the tool still appends its fixed notes and example
  queries about the financial tables (6,161 characters in all, 4,287 of them the market
  DDL). Those notes then describe tables that are not in the file. `EXTRA_NOTES` in
  `app/tools/sql_tool.py` has no entry for the market objects; nothing under `app/` was
  changed here.
- The tool's result carries a fixed line about monetary amounts in raw USD. Prices are USD
  per share; the returns are percent and percentage points.
- Returns around earnings dates describe what happened. They are not evidence of a cause
  and not a forecast.

## 11. Decisions made here, for the decision log

1. **Yahoo's chart endpoint is the price source.** It was the only candidate that answered
   a plain request; Stooq asked for a browser check, which was not worked around. It also
   returns both price series and the corporate actions in one response, which is what
   makes the definitions checkable.
2. **Both series are kept, `close` and `adj_close`, with the meanings in 3.2.** The task
   asked for a split-adjusted level and a total-return series, and the source has both.
3. **Values are written as the shortest decimal that keeps the single-precision number.**
   It adds no false precision and keeps `close` identical between downloads.
4. **Today's bar is dropped before 16:30 New York time.** A bar taken during the session
   is not a close.
5. **The download fails unless the dates equal the exchange's sessions by rule.** Every
   date derived later depends on this calendar; a silently missing day would shift
   reaction days. A closure outside the rules has to be confirmed and added to
   `SPECIAL_CLOSURES` by hand.
6. **The trading calendar is the dates of SPY.** The task said so; the five files are
   checked to be identical, so the choice of file changes nothing.
7. **The reaction day is computed in the build, not stored in the JSON.** It depends on
   the price calendar; one place computes it, from the acceptance time.
8. **On a day without trading a filing is never `intraday`.** The task's rule does not
   cover 09:30 to 16:00 on a weekend or holiday; there was no session, so the filing
   reaches the market before the next open.
9. **No reaction day outside the price data.** After the last close the next session is
   not known, so the value is NULL and the event is left out of the view.
10. **The release day is the Eastern date of acceptance, not the 8-K's report date.**
    Four releases have an earlier report date.
11. **The release is the Item 2.02 filing closest before the 10-Q or 10-K, 14 to 60 days
    after the quarter's month end.** "First in the window" got Alphabet's April 2023
    wrong (4.3).
12. **Filings that are not releases keep no fiscal year or quarter.** A guidance letter
    reports no quarter; a value there would invite a join that means nothing.
13. **A fiscal year is named after the calendar year in which it ends.** That is how the
    three companies and the financial tables name them.
14. **A separate `market.db` by default, and `--into-existing` for merging.** The task
    asked for both, and `data/v2/financials.db` was not to be touched here.
15. **The build stores no timestamp of its own.** The same inputs give the same database,
    which is what lets a test compare `data/v2/market.db` with a fresh build.
16. **`is_partial` compares the last price date with the year's last weekday.** It needs no
    holiday table in SQL: December 31 is not an exchange holiday.
17. **Comments are block comments inside each CREATE, kept under about 600 characters.**
    The SQL tool joins the lines of the DDL, so a line comment would swallow what follows;
    the model reads this text with every query.
18. **The tests do not pin figures that a new download changes**, except through the
    notes test, which fails on purpose until these notes are updated.
