# Phase 3 data notes: the v2 dataset

Written 2026-12-22. Everything below was measured or read in that session; where
something could not be checked, it says so.

## 1. What was built

`data/v2/` is a second dataset next to the take-home's v1 data. v1 is untouched:
`data/financials.db` and the six PDFs in `data/pdfs/` still have their SHA-256 hashes
(pinned in `tests/test_data_v2.py`).

| | v1 | v2 |
|---|---|---|
| 10-K PDFs | 6 (FY2024, FY2025) | 11 (FY2023 to FY2026; Alphabet to FY2025) |
| Income statements, balance sheets | FY2023 to FY2025 | FY2019 to FY2026 (Alphabet to FY2025) |
| Cash flow statement | none | `cash_flows` and the `free_cash_flow` view, same years |
| Segment and regional revenue | FY2023 to FY2025 | FY2021 to FY2026 (Alphabet to FY2025), each row with file and page |
| Microsoft's earlier segment composition | none | `segment_revenue_prior_basis`, FY2021 to FY2024 |
| Provenance | none | `data_sources`, `value_provenance`, `verified_values` |

Headline results:

- 529 statement values (23 company-years x 23 fields). 359 are confirmed on a 10-K page of
  the corpus, 153 come from XBRL for years no filing of the corpus prints, 17 are NULL
  with a recorded reason.
- 916 page checks: the build reads each figure back from every filing that prints it.
  913 equal the database. The other 3 are one known recast (Microsoft's depreciation line,
  section 7.5).
- No XBRL value disagrees with a 10-K page of the corpus.
- v2 equals v1 in all 693 cells of the FY2023 to FY2025 overlap.
- Every segment, region and prior-basis total equals consolidated revenue to the dollar.

## 2. Rebuild commands

```bash
# Everything, offline: verifies v1, rebuilds the database, rewrites the manifest (about 2 seconds
# when the extraction check is cached, about 3.5 minutes when it is not).
.venv/bin/python scripts/prepare_data_v2.py --skip-download

# The same with 6 SEC requests: re-checks EDGAR and refreshes companyfacts.
# Needs SEC_USER_AGENT in .env. Renders only PDFs that are missing.
.venv/bin/python scripts/prepare_data_v2.py

# Only the database, from the tracked extracts and the PDFs (about 1.3 seconds).
.venv/bin/python scripts/build_sqlite_v2.py

# The tests (36 tests, about 2 seconds, no network).
.venv/bin/python -m pytest tests/test_data_v2.py -q

# What the extractor finds in any PDF or directory.
.venv/bin/python scripts/check_extraction.py data/v2/pdfs
```

`prepare_data_v2.py` was run three ways: offline twice in a row (all 53 files under
`data/v2`, `data/pdfs` and `data/financials.db` byte-identical after the second run),
with the network (6 requests), and from an empty scratch directory with the network
(9 requests, five PDFs rendered again). The scratch build gave the same database, byte for
byte, the same extraction results, and re-rendered PDFs whose text is identical on every
page to the ones kept here.

## 3. Files

| Path | Tracked | What it is |
|---|---|---|
| `data/v2/pdfs/` (11 PDFs) | yes | the corpus |
| `data/v2/pdfs_alt/` (3 PDFs, README) | yes | the owner's browser prints of FY2023, not used |
| `data/v2/financials.db` | yes | the database |
| `data/v2/xbrl_extract/<TICKER>_facts.json` | yes | compact copy of the companyfacts facts the build needs (180 KB, 197 KB, 117 KB) |
| `data/v2/manifest.json` | yes | source URL, download time, SHA-256 and pages of every artifact |
| `data/v2/edgar_10k_filings.json` | yes | what the EDGAR submissions API lists, and the confirmation of the corpus |
| `data/v2/extraction_check.json` | yes | what `app/tools/pdf_tool.py` extracts from each PDF |
| `data/v2/xbrl_raw/`, `data/v2/html_raw/` | no (git-ignored) | full companyfacts and submissions JSON, filing HTML |
| `scripts/prepare_data_v2.py` | | orchestrates all steps |
| `scripts/build_sqlite_v2.py` | | builds and checks the database |
| `scripts/curated_v2.py` | | hand-curated numbers, tags, line labels, page map |
| `scripts/filings_v2.py` | | the eleven filings, EDGAR confirmation, download and render |
| `scripts/xbrl_extract.py` | | companyfacts download and the compact extract |
| `scripts/filing_pages.py` | | reads one PDF page as table rows |
| `scripts/check_extraction.py` | | runs the project's extractor over PDFs |
| `scripts/sec_http.py` | | SEC session: declared User-Agent, rate limit, host allow-list |
| `tests/test_data_v2.py` | | 36 tests |

Changed existing files: `scripts/download_filings.py` and `scripts/download_xbrl.py` take
the User-Agent from `SEC_USER_AGENT` (through `sec_http.sec_headers()`) instead of the
hard-coded one. `download_and_render_filings` gained an optional `filings=` argument.
Nothing else changed, and `scripts/prepare_data.py` still imports and works as before.

## 4. Filings

### 4.1 The corpus

| File | Period end | Filed | Accession | Produced by | Pages | First page of Items 1 / 1A / 1B / 7 / 7A / 8 | Chunks |
|---|---|---|---|---|---|---|---|
| `AAPL_FY2023_10-K.pdf` | 2023-09-30 | 2023-11-03 | `0000320193-23-000106` | playwright-render | 58 | 3 / 7 / 19 / 22 / 28 / 28 | 78 |
| `AAPL_FY2024_10-K.pdf` | 2024-09-28 | 2024-11-01 | `0000320193-24-000123` | copied-from-v1 | 59 | 3 / 7 / 19 / 23 / 29 / 29 | 78 |
| `AAPL_FY2025_10-K.pdf` | 2025-09-27 | 2025-10-31 | `0000320193-25-000079` | copied-from-v1 | 58 | 4 / 7 / 19 / 22 / 28 / 29 | 80 |
| `AAPL_FY2026_10-K.pdf` | 2026-09-26 | 2026-11-03 | `0000320193-26-000026` | playwright-render | 64 | 4 / 8 / 23 / 26 / 32 / 33 | 88 |
| `GOOGL_FY2023_10-K.pdf` | 2023-12-31 | 2024-01-31 | `0001652044-24-000022` | playwright-render | 92 | 5 / 12 / 26 / 29 / 46 / 47 | 116 |
| `GOOGL_FY2024_10-K.pdf` | 2024-12-31 | 2025-02-05 | `0001652044-25-000014` | copied-from-v1 | 98 | 5 / 12 / 28 / 32 / 48 / 51 | 119 |
| `GOOGL_FY2025_10-K.pdf` | 2025-12-31 | 2026-02-05 | `0001652044-26-000018` | copied-from-v1 | 98 | 4 / 9 / 26 / 29 / 44 / 46 | 123 |
| `MSFT_FY2023_10-K.pdf` | 2023-06-30 | 2023-07-27 | `0000950170-23-035122` | playwright-render | 94 | 3 / 20 / 32 / 34 / 48 / 49 | 118 |
| `MSFT_FY2024_10-K.pdf` | 2024-06-30 | 2024-07-30 | `0000950170-24-087843` | copied-from-v1 | 109 | 3 / 20 / 35 / 39 / 54 / 55 | 126 |
| `MSFT_FY2025_10-K.pdf` | 2025-06-30 | 2025-07-30 | `0000950170-25-100235` | copied-from-v1 | 94 | 3 / 16 / 29 / 33 / 47 / 47 | 113 |
| `MSFT_FY2026_10-K.pdf` | 2026-06-30 | 2026-07-29 | `0001193125-26-323660` | playwright-render | 96 | 3 / 14 / 29 / 33 / 47 / 48 | 116 |

920 pages and 1,155 chunks in total. The six v1 filings give 639 chunks, the `chunk_count`
recorded in `data/index/meta.json`.

- The six v1 files were copied (`shutil.copy2`); their SHA-256 hashes equal the v1 hashes.
- The five new files were rendered on 2026-12-22 between 05:10:22Z and 05:10:25Z with
  Playwright 1.66.1 and Chromium 161.0.8219.4, from HTML downloaded between 05:09:54Z and
  05:10:01Z. The HTML's SHA-256 is in the manifest.
- Source URLs follow one pattern:
  `https://www.sec.gov/Archives/edgar/data/<10-digit CIK>/<accession without dashes>/<document>`,
  with documents `aapl-20230930.htm`, `aapl-20240928.htm`, `aapl-20250927.htm`,
  `aapl-20260926.htm`, `goog-20231231.htm`, `goog-20241231.htm`, `goog-20251231.htm`,
  `msft-20230630.htm`, `msft-20240630.htm`, `msft-20250630.htm`, `msft-20260630.htm`.
  The full URLs are in `data/v2/manifest.json`.
- The v1 files have no download record. They have been in the repository since its first
  commit (2026-11-02) and their PDF metadata says Chromium, Skia/PDF m145, created
  2026-03-21. The manifest gives `downloaded_at: null` for them and says why.

### 4.2 EDGAR confirmation

Source: `https://data.sec.gov/submissions/CIK<cik>.json` for CIK 0000320193 (Apple),
0000789019 (Microsoft) and 0001652044 (Alphabet), last fetched 2026-12-22T06:09:49Z to
06:09:50Z. `scripts/filings_v2.confirm_on_edgar` compares accession, report date, filing
date, form and primary document of all eleven filings with the API and fails on any
difference. All eleven match.

- **Apple FY2026**: 10-K for the period ending 2026-09-26, filed 2026-11-03, accession
  `0000320193-26-000026`. It is the newest annual report on EDGAR for Apple.
- **Microsoft FY2026**: 10-K for the period ending 2026-06-30, filed 2026-07-29, accession
  `0001193125-26-323660`. It is the newest for Microsoft. Its accession prefix differs from
  the earlier years (`0000950170`). The prefix identifies who submitted the filing, not the
  company; EDGAR lists the filing under Microsoft's CIK with the expected report date.
- **Alphabet FY2026: not yet filed.** As of 2026-12-22T06:09:50Z the newest annual report
  on EDGAR is the 10-K for the period ending 2025-12-31, filed 2026-02-05
  (`0001652044-26-000018`). No 10-K, 10-K/A or 10-KT has a report date of 2026-12-31, and
  the newest Alphabet filing of any form is a Form 4 filed 2026-12-17. Alphabet's fiscal
  year ends on December 31 and its last three 10-Ks were filed between January 31 and
  February 5, so the FY2026 10-K should appear around early February 2027. Until then
  Alphabet has one year less than the other two in every table. When it appears,
  `prepare_data_v2.py` stops with a message asking to add it to `filings_v2.V2_FILINGS`.

Limit of this check: the API's "recent" block holds each company's latest 1,000 or so
filings of any form. For Alphabet that reaches back to 2023-11-03, so only its last three
10-Ks are listed. That covers the corpus.

## 5. FY2023 PDFs: browser print or Playwright render

The owner had printed the three FY2023 10-Ks to PDF from a desktop browser (Chrome 158,
2026-12-22 04:34 to 04:36 UTC). The same three filings were rendered with the flow of
`scripts/download_filings.py` (HTML from EDGAR, images inlined, forced page breaks
removed, headless Chromium, the same PDF options). Both sets went through the project's
extractor with `scripts/check_extraction.py`.

| | AAPL print / render | GOOGL print / render | MSFT print / render |
|---|---|---|---|
| Pages | 74 / 58 | 135 / 92 | 117 / 94 |
| First page of Items 1, 1A, 1B, 7, 7A, 8 | 4, 10, 26, 31, 38, 39 / 3, 7, 19, 22, 28, 28 | 6, 18, 42, 48, 69, 72 / 5, 12, 26, 29, 46, 47 | 6, 25, 39, 42, 59, 60 / 3, 20, 32, 34, 48, 49 |
| Boilerplate keys | 3 / 1 | 4 / 2 | 5 / 4 |
| Chunks | 78 / 78 | 119 / 116 | 120 / 118 |
| Print header or footer lines inside chunks | 174 / 0 | 327 / 0 | 312 / 0 |
| Chunks containing such a line | 62 / 0 | 98 / 0 | 109 / 0 |
| Table rows in chunks | 379 / 381 | 617 / 589 | 661 / 664 |
| File size | 2.6 MB / 0.73 MB | 4.3 MB / 1.44 MB | 9.6 MB / 1.44 MB |

What the numbers say:

- Both versions are usable: all six Item headers are found in both, and the figures read
  the same. The 15 income statement, balance sheet, cash flow, segment and region pages of
  the three renders have 362 rows with figures; 350 of them are in the browser print with
  the same label and the same figures. The other 12 are labels that wrap at a different
  point (for example "and 7,464") and page furniture (a footer, page numbers, a footnote
  mark).
- The browser prints add a header and a footer to every page: print time, document title,
  source URL, and a counter such as `12/74`. The extractor removes a repeated line only if
  it contains a letter. The title and the URL are removed. The print time and the counter
  have no letter and stay: 174, 327 and 312 such lines end up inside chunks (chunks
  overlap, so one page's header can be counted twice), in 79%, 82% and 91% of all chunks.
  Every one of them is noise in the text that gets embedded and quoted.
- For Microsoft the printed title is the bare string `10-K`. It becomes a boilerplate key,
  and the 6 lines of the filing itself that read `10-K` are removed with it.
- The prints keep the page breaks that the filing's HTML forces; the Playwright flow
  removes them with a style override (`OVERRIDE_CSS` in `download_filings.py`). In the
  three prints 7, 25 and 1 pages hold nothing but the browser's header and footer, and 20,
  30 and 37 more end in the upper three quarters of the page (8, 6 and 1 in the renders).
  So their page numbers are not comparable with the eight other filings (117 pages against
  94 for the same Microsoft filing). Paper size and body font size are the same in both.

**Choice: the Playwright renders.** They are in `data/v2/pdfs/`. The three browser prints
were moved with `git mv` to `data/v2/pdfs_alt/`, with a README that repeats this table.
Nothing reads that directory.

### 5.1 Control: the Chromium version moves page breaks

The six v1 PDFs were made with Chromium 145 (`Skia/PDF m145`); this machine has 161. To see
whether that matters, the six v1 filings were rendered again with 161 and compared with the
shipped files.

| Filing | Shipped pages | Re-rendered pages | Pages with identical text |
|---|---|---|---|
| AAPL FY2024 | 59 | 59 | 57 |
| AAPL FY2025 | 58 | 58 | 52 |
| GOOGL FY2024 | 98 | 98 | 87 |
| GOOGL FY2025 | 98 | 99 | 76 |
| MSFT FY2024 | 109 | 109 | 109 |
| MSFT FY2025 | 94 | 94 | 94 |

In all six the two versions hold exactly the same lines and words; only the places where
pages break differ. Two consequences:

1. The v1 PDFs are copied, never re-rendered. A re-render changes the bytes, and with them
   the index signature, and it moves page breaks, so a page cited in a golden answer could
   stop being the page that carries the text.
2. The five new PDFs are committed. `prepare_data_v2.py` renders a filing only when its PDF
   is missing, and the database build fails if a cited figure is not on its page, so a
   render that breaks pages differently cannot slip in unnoticed. With the same Chromium
   (161.0.8219.4) a second render gave identical text on all 404 pages of the five files.

## 6. Extraction checks on the eleven PDFs

Section 4.1 gives pages, Item start pages and chunks. In addition, for every PDF: all six
Item headers are found, in ascending page order; no print header or footer line reaches a
chunk; between 341 and 695 table rows are rendered (5,953 in total); the longest chunk is
4,544 to 4,558 characters.

| Filer | Contents pages | Boilerplate keys |
|---|---|---|
| Apple (4 filings) | 3 | `Apple Inc. \| <year> Form 10-K \|` |
| Alphabet (3 filings) | 3 | `Alphabet Inc.`, `Table of Contents` |
| Microsoft (4 filings) | 2 (FY2024: 2 and 3) | `(In millions)`, `Item`, `PART I`, `PART II` |

Oddities worth knowing:

1. **`(In millions)` is a boilerplate key in all four Microsoft filings, including v1's
   two.** The line is on 29 of 94 pages (FY2023), 32 of 109 (FY2024), 28 of 94 (FY2025) and
   28 of 96 (FY2026), which is at or just above the 30% threshold (28, 32, 28, 28 pages).
   Most captions survive, because a caption inside a detected table is read from the
   table's cell box. The captions that are dropped: 2 of 52, 4 of 53, 5 of 48 and 5 of 49.
   D2 in `docs/decisions.md` says of this residual risk "none observed on the six filings";
   for the two v1 Microsoft filings that is not accurate. This is existing v1 behaviour in
   `app/tools/pdf_tool.py`, which this task did not touch. Not fixed.
2. Microsoft FY2024 has two contents pages; the other ten filings have one.
3. Items 7A and 8 start on the same page in Apple FY2023 and FY2024 and in Microsoft
   FY2025. The page is split at the header, as designed.
4. Microsoft's statements run over a page break in three of its four filings (FY2023,
   FY2024 and FY2026; for example the FY2026 balance sheet on pages 49 and 50). The page
   map in `curated_v2.STATEMENT_PAGES` lists both pages.
5. Microsoft prints a negative amount as `(44,477 )`, with a space before the bracket.
   `filing_pages.py` reads it as `(44,477)`.

## 7. Structured data

### 7.1 Source and selection rule

The source is the SEC companyfacts API, `https://data.sec.gov/api/xbrl/companyfacts/CIK<cik>.json`,
downloaded 2026-12-22 at 05:16:18Z (Apple), 05:16:19Z (Microsoft) and 05:16:20Z
(Alphabet). A second download at about 06:10Z returned the same bytes, so the first
snapshots and their download times were kept. The snapshots (7.8 MB, 10.1 MB and 6.6 MB on
disk) are git-ignored. The tracked extracts keep, for 38 concepts, only facts
from 10-K filings that are either a 350 to 380 day period or a year-end balance:
1,117, 1,225 and 719 facts. Each extract records the source URL, the download time and
the SHA-256 of the response. The database builds from the extracts alone
(`test_database_rebuilds_from_the_tracked_extracts_without_network` rebuilds it with
network connections blocked and compares every row).

The selection is v1's, imported from `scripts/build_sqlite.py`, not copied: the same
concept lists, and per field and period the first concept of the list that has a 10-K
fact, then the latest filing date. `fiscal_year` is the year of `period_end`. The build
asserts that this gives exactly what v1's own functions give for the same facts.

The latest-filed rule picks a restated figure in 8 cells. Each is noted in
`value_provenance.note` with the earlier value:

| Cell | Stored | Earlier filing said |
|---|---|---|
| AAPL eps_basic / eps_diluted FY2019 | 2.99 / 2.97 | 11.97 / 11.89 (10-K filed 2019-10-31) |
| GOOGL eps_basic / eps_diluted FY2020 | 2.96 / 2.93 | 59.15 / 58.61 (10-K filed 2021-02-03) |
| GOOGL eps_basic / eps_diluted FY2021 | 5.69 / 5.61 | 113.88 / 112.20 (10-K filed 2022-02-02) |
| GOOGL total_debt FY2023 | 13,000 | 14,862 (10-K filed 2024-01-31; see 7.2) |
| MSFT total_debt FY2019 | 72,178 | 72,200 (10-K filed 2019-08-01) |

The per-share restatements are by a factor of 4 (Apple) and 20 (Alphabet). No filing of the
corpus explains them: a search of the eleven PDFs for "stock split" and "-for-one" finds
only Apple's sentence about share awards settling one-for-one. So the stored notes state
the ratio and nothing about its cause.

### 7.2 Departures from the plain rule

The plain rule works for FY2023 to FY2025. For older years it silently changes what a
column means in three places, and one value is on a different share basis. Each departure
is declared in `curated_v2.py`, checked by the build, and written to `data_sources` and
`value_provenance`.

| Cell | Plain rule gives | Stored | Why |
|---|---|---|---|
| AAPL `total_debt` FY2019-FY2021 | `LongTermDebtNoncurrent`: 91,807 / 98,667 / 109,106 | `LongTermDebtCurrent + LongTermDebtNoncurrent`: 102,067 / 107,440 / 118,719 | companyfacts has no `LongTermDebt` (total term debt) fact from an Apple 10-K for FY2019 to FY2021; the facts for FY2022 and later start with the FY2023 10-K. The fallback is the non-current part alone. The sum equals `LongTermDebt` in each of FY2022 to FY2026 (checked by the build). |
| MSFT `total_operating_expenses` FY2019-FY2022 | no fact (NULL) | R&D + sales and marketing + general and administrative: 39,974 / 43,978 / 45,940 / 52,237 | companyfacts has no `OperatingExpenses` fact from a Microsoft 10-K for FY2019 to FY2022; the facts for FY2023 and later start with the FY2025 10-K. The three lines sum to the tag in FY2023 to FY2026 and to gross margin minus operating income in every year from FY2019. |
| GOOGL `total_debt` FY2019-FY2022 | `LongTermDebt`: 4,685 / 15,319 / 15,440 / 15,312 | total debt minus finance leases: 4,000 / 14,000 / 13,000 / 13,000 | In the FY2023 10-K Alphabet's `LongTermDebt` fact is "the aggregate future principal payments for long-term debt, including finance lease liabilities" (14,862 for 2023, pages 71-72; the inline XBRL of that total carries the tag). From the FY2024 10-K on the fact is the face value of the notes (13,000 for 2023), which is what v1 stores for FY2023 to FY2025. The subtraction gives the face value of the notes: the FY2023 10-K prints it for 2022 and 2023 on page 71 (notes 13,000 and 13,000; finance leases 2,142 and 1,746; total debt 15,142 and 14,746). For FY2019 to FY2021 it rests on the two tags alone. |
| GOOGL `eps_basic`, `eps_diluted` FY2019 | 49.59 / 49.16 | NULL | Never restated to the later share basis: FY2020 and FY2021 were, in the FY2022 10-K (filed 2023-02-03); FY2019 has no fact after the FY2021 10-K. Stored as it is, the EPS column would drop by a factor of about 17 from FY2019 to FY2020. |

The plain-rule values in the second column were read from the same extracts; for the
Alphabet debt row they are also kept in `value_provenance.note`.

### 7.3 Tags and line labels: income statement and balance sheet

Tags are us-gaap. Labels are the filing's own. Pages are in 7.6.

| Field | Apple | Microsoft | Alphabet |
|---|---|---|---|
| revenue | `RevenueFromContractWithCustomerExcludingAssessedTax`, "Total net sales" | same tag, "Total revenue" | same tag for FY2019-FY2024 and `Revenues` for FY2025, "Revenues" |
| cost_of_revenue | `CostOfGoodsAndServicesSold`, "Total cost of sales" | `CostOfGoodsAndServicesSold`, "Total cost of revenue" | `CostOfRevenue`, "Cost of revenues" |
| gross_profit | `GrossProfit`, "Gross margin" | `GrossProfit`, "Gross margin" | not reported: NULL |
| research_and_development | `ResearchAndDevelopmentExpense`, "Research and development" | same | same |
| total_operating_expenses | `OperatingExpenses`, "Total operating expenses" | see 7.2; "Operating expenses" in the segment note | `CostsAndExpenses`, "Total costs and expenses" |
| operating_income | `OperatingIncomeLoss`, "Operating income" | same | same tag, "Income from operations" |
| net_income | `NetIncomeLoss`, "Net income" | same | same |
| eps_basic, eps_diluted | `EarningsPerShareBasic`, `EarningsPerShareDiluted`; "Basic", "Diluted" | same | same tags, "Basic net income per share ...", "Diluted net income per share ..." |
| total_assets | `Assets`, "Total assets" | same | same |
| total_liabilities | `Liabilities`, "Total liabilities" | same | same |
| stockholders_equity | `StockholdersEquity`, "Total shareholders’ equity" | same tag, "Total stockholders’ equity" | same tag, "Total stockholders’ equity" |
| cash_and_equivalents | `CashAndCashEquivalentsAtCarryingValue`, "Cash and cash equivalents" | same | same |
| total_debt | `LongTermDebt` (see 7.2), "Total term debt" in the debt note | `LongTermDebt`, "Total debt" in the debt note | `LongTermDebt` (see 7.2); in the debt note "Total face value of long-term debt", and "2014-2020 Notes issuances" in the FY2023 10-K |
| short_term_debt | `CommercialPaper`, "Commercial paper" | `CommercialPaper`, "Short-term debt" | `CommercialPaper`, stated in a sentence of the debt note |
| accounts_receivable | `AccountsReceivableNetCurrent`, "Accounts receivable, net" | same tag, "Accounts receivable, net of allowance for doubtful accounts of ..." | same tag, "Accounts receivable, net" |
| total_current_assets | `AssetsCurrent`, "Total current assets" | same | same |
| total_current_liabilities | `LiabilitiesCurrent`, "Total current liabilities" | same | same |

Three columns do not mean the same thing for every company. This is v1's behaviour, now
written into `data_sources.note`:

- **`total_operating_expenses`.** For Alphabet it is total costs and expenses and
  *includes* cost of revenues. For Apple and Microsoft it excludes cost of revenue. A
  comparable Alphabet figure is `total_operating_expenses - cost_of_revenue`.
- **`total_debt`.** Apple and Microsoft: carrying value of term debt including the current
  portion. Alphabet: face value of the notes. None includes commercial paper, which is in
  `short_term_debt`. Alphabet's excludes finance leases.
- **`gross_profit`.** NULL for Alphabet in every year. `revenue - cost_of_revenue` gives it.

### 7.4 Cash flow statement

`cash_flows(id, company_ticker, fiscal_year, period_start, period_end, period_type,
operating_cash_flow, capital_expenditures, depreciation_amortization, share_repurchases,
dividends_paid)`, raw USD. Cash paid is stored as a positive number. The view
`free_cash_flow` is `operating_cash_flow - capital_expenditures`.

The tag for each field was decided per company by reading its cash flow statement, and the
choice was then tested: every value from FY2021 on is compared with the statement page of
every filing that prints the year.

| Field | Apple | Microsoft | Alphabet |
|---|---|---|---|
| operating_cash_flow | `NetCashProvidedByUsedInOperatingActivities`, "Cash generated by operating activities" | same tag, "Net cash from operations" | same tag, "Net cash provided by operating activities" |
| capital_expenditures | `PaymentsToAcquirePropertyPlantAndEquipment`, "Payments for acquisition of property, plant and equipment" | same tag, "Additions to property and equipment" | same tag, "Purchases of property and equipment" |
| depreciation_amortization | `DepreciationDepletionAndAmortization`, "Depreciation and amortization" | **no usable tag**; read from the line "Depreciation, amortization, and other" | `Depreciation` (FY2021 on), "Depreciation of property and equipment" |
| share_repurchases | `PaymentsForRepurchaseOfCommonStock`, "Repurchases of common stock" | same tag, "Common stock repurchased" | same tag, "Repurchases of stock" |
| dividends_paid | `PaymentsOfDividends`, "Payments for dividends and dividend equivalents" | `PaymentsOfDividendsCommonStock`, "Common stock cash dividends paid" | `PaymentsOfDividends` (FY2022 on), "Dividend payments" |

Cash flow statement pages checked (1-based PDF pages of `data/v2/pdfs/`):

| Filing | Apple | Microsoft | Alphabet |
|---|---|---|---|
| FY2023 10-K (prints FY2021-FY2023) | 33 | 51-52 | 54 |
| FY2024 10-K (FY2022-FY2024) | 35 | 57-58 | 57 |
| FY2025 10-K (FY2023-FY2025) | 34 | 50 | 53 |
| FY2026 10-K (FY2024-FY2026) | 38 | 50-51 | not filed |

Result: 167 cash-flow page checks, 164 equal. For Apple and Alphabet every XBRL value
equals every page. For Microsoft the four tagged fields equal every page; the three
differences are in the hand-read depreciation line (7.5). The row-level record, with file,
page, printed label and printed figure, is in `verified_values`.

Things that differ by company:

- **`depreciation_amortization` is three different lines.** Apple: depreciation and
  amortization. Microsoft: depreciation, amortization, and other. Alphabet: depreciation of
  property and equipment only; its statement has no amortization line. Do not rank the
  companies on this column without saying so.
- **Microsoft's line has no standard tag.** The inline XBRL of the FY2023 and FY2026
  filings tags it `msft:DepreciationAmortizationAndOther`, a company-specific element, and
  companyfacts returns standard taxonomies only: no concept in Microsoft's companyfacts
  carries the statement values. companyfacts does have a us-gaap `Depreciation` fact for
  Microsoft, but it is the rounded depreciation expense of the property and equipment note
  (9,300 / 12,600 / 11,000 / 15,200 / 22,000 / 34,300 for FY2021 to FY2026; the FY2026
  10-K, page 66, says "$34.3 billion, $22.0 billion, and $15.2 billion"), not the
  statement line (11,686 / 14,460 / 13,861 / 20,958 / 29,433 / 38,534). The six years were
  read from the statements and are in `curated_v2.FILING_VALUES` with their pages. FY2019
  and FY2020 are NULL: no filing of the corpus prints them.
- **Alphabet's depreciation.** companyfacts has annual `Depreciation` facts for FY2021 to
  FY2025, the first of them from the FY2023 10-K, and no annual fact under any us-gaap
  concept with "Depreciation" or "Amortization" in its name for FY2019 or FY2020. Those two
  years are NULL.
- **Alphabet's dividends.** companyfacts has `PaymentsOfDividends` facts for FY2022 to
  FY2025 (0, 0, 7,363, 10,049) and none for FY2018 to FY2021. For FY2019 to FY2021 the
  value 0 comes from the FY2023 10-K, page 27: "We have never declared or paid any cash
  dividend on our common or capital stock." The FY2024 10-K says dividends were first paid
  in June 2024 (pages 38, 46, 83). These three cells have origin `filing-statement`.

### 7.5 The one difference between filings: Microsoft's depreciation line

The FY2026 10-K recast its cash flow statement (Note 1, "Recast of Certain Prior Period
Information", page 52): "We have recast certain prior period amounts on our consolidated
cash flows statements to conform to the current period presentation." The note does not
say which lines. Comparing the statement of the FY2025 10-K with that of the FY2026 10-K
line by line shows it: of the 33 lines, two differ for FY2024 and FY2025, and by the same
amounts in opposite directions. "Depreciation, amortization, and other" is lower and "Net
recognized losses (gains) on investments and derivatives" is higher. Net cash from
operations is unchanged (`test_microsoft_recast_moved_an_amount_between_two_cash_flow_lines`).

| Fiscal year | FY2024 10-K p57 | FY2025 10-K p50 | FY2026 10-K p50 | Stored |
|---|---|---|---|---|
| FY2024 | 22,287 | 22,287 | 20,958 | 20,958 |
| FY2025 | | 34,153 | 29,433 | 29,433 |
| FY2026 | | | 38,534 | 38,534 |

The differences are 1,329 and 4,720. The other line changed by the same amounts (FY2024:
305 to 1,634; FY2025: 609 to 5,329).

Choice: the most recent presentation, so FY2024 to FY2026 are on one basis. Both figures
are recorded: the three older printings are rows of `verified_values` with `matches = 0`
and a note, and are listed in `curated_v2.KNOWN_DIFFERENCES`. The build fails on any
difference that is not listed there, and on any listed difference that no longer occurs.

Cost of the choice: FY2021 to FY2023 (11,686 / 14,460 / 13,861) exist only on the earlier
presentation, so the series changes presentation between FY2023 and FY2024. The step from
13,861 to 20,958 mixes the two. `data_sources.note` says so.

### 7.6 What is checked against a page, and what is XBRL-only

Statement pages by filing (income, balance sheet, cash flow, debt note):

| | FY2023 10-K | FY2024 10-K | FY2025 10-K | FY2026 10-K |
|---|---|---|---|---|
| Apple | 29, 31, 33, 45 | 31, 33, 35, 45 | 30, 32, 34, 45 | 34, 36, 38, 51 |
| Microsoft | 49, 50-51, 51-52, 70 | 55, 56-57, 57-58, 79 | 48, 49, 50, 69 (segment note 79) | 48-49, 49-50, 50-51, 69 (segment note 81) |
| Alphabet | 52, 51, 54, 71 | 55, 54, 57, 76 | 51, 50, 53, 73 | not filed |

A 10-K prints three years of flows and two year-end balance sheets, and the oldest filing
of the corpus is FY2023. So:

- **Income statement and cash flow values from FY2021 on, and balance sheet values from
  FY2022 on: every non-NULL value is confirmed on at least one page** (359 values).
- **Income and cash flow FY2019 and FY2020, balance sheets FY2019 to FY2021: XBRL-only**
  (153 values, `value_provenance.pdf_check = 'xbrl-only'`). They come from the same tags
  that were confirmed in the later years, but no page of the corpus prints them. Eight of
  them are computed values (7.2): AAPL total_debt FY2019 to FY2021, MSFT
  total_operating_expenses FY2019 and FY2020, GOOGL total_debt FY2019 to FY2021.

Page checks by filing (equal / total): AAPL 90/90 in each of its four filings; GOOGL 86/86,
84/84, 84/84; MSFT 73/73, 74/75, 76/78, 76/76. Eleven of the checks are sentences rather
than table rows (Alphabet's dividends and commercial paper), and twelve are sums of three
printed lines (Microsoft's operating expenses, whose income statement has no total line).

Arithmetic the build also enforces for all 23 company-years: every amount is a whole
number of millions; gross profit = revenue - cost of revenue; operating expenses = gross
profit - operating income (Apple, Microsoft); total costs and expenses = revenue -
operating income (Alphabet); assets = liabilities + equity.

### 7.7 NULL cells

17 cells, each with its reason in `value_provenance.note`:

| Cells | Years | Reason |
|---|---|---|
| GOOGL gross_profit | FY2019-FY2025 (7) | Alphabet does not report it (NULL in v1 too) |
| GOOGL eps_basic, eps_diluted | FY2019 (2) | different share basis, never restated (7.2) |
| MSFT short_term_debt | FY2020, FY2021, FY2022, FY2026 (4) | companyfacts has no commercial paper or short-term borrowings fact for these year-ends, and the two balance sheets of the corpus that cover such a year (FY2023 10-K for FY2022, FY2026 10-K for FY2026) have no short-term debt line. Not reported is not the same as zero. FY2019 is tagged 0; FY2023 to FY2025 are 0 / 6,693 / 0 |
| MSFT depreciation_amortization | FY2019, FY2020 (2) | no standard tag and no page in the corpus |
| GOOGL depreciation_amortization | FY2019, FY2020 (2) | no annual fact in companyfacts before FY2021 and no page in the corpus |

`revenue` is never NULL. `operating_cash_flow`, `capital_expenditures`, `share_repurchases`
and `dividends_paid` are never NULL.

## 8. Segment and regional revenue

companyfacts has no segment or regional breakdown, so these tables are hand-curated in
`scripts/curated_v2.py`: 62 + 67 + 12 rows, each with `source_file` and `source_page`. Only
years that a 10-K of the corpus prints are included. Each year is taken from the most
recent filing that prints it.

| Table | Company | Table in the filing | FY2021 | FY2022 | FY2023 | FY2024-FY2026 |
|---|---|---|---|---|---|---|
| segment_revenue | Apple | Note 2, net sales by product and service | FY2023 10-K p35 | FY2024 10-K p37 | FY2025 10-K p37 | FY2026 10-K p41 |
| geographic_revenue | Apple | Item 7, net sales by reportable segment | FY2023 10-K p23 | FY2024 10-K p24 | FY2025 10-K p24 | FY2026 10-K p28 |
| segment_revenue | Microsoft | segment note, current composition | not on this basis | not on this basis | FY2025 10-K p79 | FY2026 10-K p81 |
| geographic_revenue | Microsoft | segment note, United States and other countries | FY2023 10-K p81 | FY2024 10-K p92 | FY2025 10-K p80 | FY2026 10-K p81 |
| segment_revenue | Alphabet | segment note | FY2023 10-K p84 | FY2024 10-K p90 | FY2025 10-K p88 | FY2025 10-K p88 (to FY2025) |
| geographic_revenue | Alphabet | Note 2, revenues by geography | FY2023 10-K p62 | FY2024 10-K p66 | FY2025 10-K p62 | FY2025 10-K p62 (to FY2025) |
| segment_revenue_prior_basis | Microsoft | segment note, earlier composition | FY2023 10-K p81 | FY2024 10-K p91 | FY2024 10-K p91 | FY2024 10-K p91 (FY2024 only) |

Checks:

- Every number is on its cited page, printed in millions with thousands separators, and in
  brackets when negative (Alphabet's hedging row for 2025 is `(127)`).
- Every number is also compared with every other filing that prints the same year: 261
  page checks, all equal. No revenue figure in these tables changes between filings.
- **Reconciliation, tolerance zero.** For every company and year, the rows of each table
  sum to `income_statements.revenue` exactly. The one thing to know: Alphabet's rows include
  `Hedging gains (losses)`, in both tables, as in v1. It is a reconciling item, not a
  segment or region; without it Alphabet does not add up.
- FY2023 to FY2025 equal v1 exactly: same names, same values, 36 of 36 rows in each table.

### 8.1 Microsoft changed its segments in August 2024

The FY2025 10-K says (pages 5, 35 and 51): "In August 2024, we announced changes to the
composition of our segments." And on page 52: "Prior period segment information has been
recast to conform to the way we internally manage and monitor our business during fiscal
year 2025."

The segment names did not change; what is inside them did:

| USD millions | FY2023 current / earlier | FY2024 current / earlier |
|---|---|---|
| Productivity and Business Processes | 94,151 / 69,274 | 106,820 / 77,728 |
| Intelligent Cloud | 72,944 / 87,907 | 87,464 / 105,362 |
| More Personal Computing | 44,820 / 54,734 | 50,838 / 62,032 |
| Total | 211,915 / 211,915 | 245,122 / 245,122 |

- `segment_revenue` holds **only the current composition** for Microsoft: FY2023 (recast,
  from the FY2025 10-K) and FY2024 to FY2026 (from the FY2026 10-K). The FY2025 and FY2026
  10-Ks agree on FY2024 and FY2025.
- `segment_revenue_prior_basis` holds the earlier composition, FY2021 to FY2024, with a
  `basis_note` on every row. It exists so that FY2021 and FY2022 are not lost, and so that
  a question about the change (q_014) has both sides.
- The two must never be put in one trend. Because the names are identical, a join or a
  UNION would not look wrong. The table comment in the schema says this.

One limit, stated plainly: the task described the earlier table as "as originally
reported". For FY2023 and FY2024 that holds. FY2021 is as printed in the FY2023 10-K, and
FY2022 as printed in the FY2023 and FY2024 10-Ks (which agree). The FY2023 10-K says in its
segment note (page 80): "We have recast certain prior period amounts to conform to the way
we internally manage and monitor our business." So its FY2021 and FY2022 columns may
differ from what the FY2021 and FY2022 10-Ks first reported. Those filings are not in the
corpus, so this could not be checked.

### 8.2 Alphabet and Apple

**Alphabet.** The FY2023 10-K (page 84) says that "beginning in the first quarter of 2023
DeepMind is reported as part of Alphabet-level activities instead of within Other Bets"
and "Prior periods have been recast to conform to the current presentation." The same page
says Google DeepMind (with the Brain team, previously in Google Services) is reported in
Alphabet-level activities "prospectively beginning in the second quarter of 2023". The
FY2024 10-K (page 90) says general AI model development teams moved from Google Services to
Alphabet-level activities "prospectively beginning in the second quarter of 2024". The
FY2024 and FY2025 10-Ks contain no recast statement.

What was checked: segment revenue for 2022 and 2023 is identical in every filing that
prints it, and so is regional revenue. 2021 is printed only by the FY2023 10-K, that is,
after its recast. So all five years in `segment_revenue` are on the presentation of the
FY2023 10-K and later, and no second table is needed. What was not checked: segment
operating income, which these changes are about and which the database does not hold. The
two prospective changes mean Alphabet's segment profit is not on one basis across 2023 and
2024; a report that quotes segment margins from the filings should say so.

**Apple.** No change in the product lines or the reportable segments across the four
filings. Each filing has a general sentence (FY2026 10-K page 39: "Certain prior period
amounts in the consolidated financial statements and accompanying notes have been
reclassified to conform to the current period’s presentation."), but all 360 Apple page
checks are equal: no figure the database holds changes between filings.

## 9. v2 against v1

For FY2023 to FY2025, every v1 row exists in v2 with the same value in every v1 column
except `id`: 693 cells compared (companies 18, income statements 126, balance sheets 117,
segment revenue 216, regional revenue 216), 0 differences. v2 has no additional row in
those years. The DDL of `companies`, `income_statements` and `balance_sheets` is identical
to v1's. `segment_revenue` and `geographic_revenue` have v1's columns plus `source_file`
and `source_page`, and Microsoft's table comment.

## 10. Tests

`tests/test_data_v2.py`: **36 passed in about 2 seconds.** Network connections are refused
inside the module. It checks the v1 hashes, the corpus and manifest, the EDGAR confirmation,
the schema, row counts, year ranges, the exact set of NULLs, v2 against v1, free cash flow,
signs, the reconciliation, the two Microsoft bases, every curated number against its page,
all 916 stored page checks again, provenance, the Alphabet debt identity, Microsoft's
cash-flow recast line by line, the tag coverage that the field notes state, the sentences
quoted in this document, and a full rebuild compared row by row.

To see that the tests can fail, 19 single changes were applied to scratch copies of the
database (a figure off by one million, a wrong page, a swapped year, a flipped sign, a
deleted row, a prior-basis row copied into the current table, and so on). Each was caught
by at least one test; the unchanged copy passed. The two tests added last (the recast and
the tag coverage) read the PDFs and the extracts, not the database, and were not part of
that exercise.

Not covered by these tests: the full extraction (it takes minutes; its stored result is
checked against the PDF hashes instead), and anything that needs the network.

## 11. Discrepancies and open questions

1. **Microsoft depreciation, FY2023 to FY2024** changes presentation (7.5). Open: whether
   the report should show this column for Microsoft at all before FY2024.
2. **Microsoft prior-basis FY2021 and FY2022** may not be the originally reported figures
   (8.1). Not checkable from the corpus.
3. **`total_operating_expenses`, `total_debt` and `depreciation_amortization` are not
   comparable across the three companies** (7.3, 7.4). v1 has the first two issues as
   well. The agent's SQL notes should say it; the facts are in `data_sources.note`.
4. **XBRL-only years** (7.6) rest on the tags being used the same way in years the corpus
   cannot show. For the three places where that was visibly not so, the value is computed
   or NULL (7.2). There may be others that leave no trace in the numbers.
5. **Alphabet `LongTermDebt` FY2025 is 49,085**, against 12,000 a year earlier. It is on
   the FY2025 10-K, page 73, as "Total face value of long-term debt", so it is not an
   error; it is a large change that a report should explain from the filing.
6. **The EPS restatements** (factor 4 for Apple, 20 for Alphabet) are not explained by any
   filing of the corpus (7.1). The numbers are consistent; the cause is not documented here.
7. **`(In millions)` as boilerplate** in the Microsoft filings (section 6). Existing
   behaviour, not fixed here; D2's "none observed" needs a correction.
8. **Alphabet FY2026** is missing until about February 2027.
9. **Balance sheets for FY2021** are XBRL-only although FY2021 flows are confirmed,
   because a 10-K prints only two balance sheets.
10. **The v1 PDFs have no download record** (4.1).
11. **Alphabet's companyfacts has a `PaymentsOfDividends` fact of 47 (USD millions) for
    2015**, and 0 for 2013, 2014, 2016 and 2017. These years are outside the database and
    the fact was not looked into. The 0 stored for FY2019 to FY2021 rests on the FY2023
    10-K's sentence, which is about dividends on common or capital stock.
12. **What "companyfacts has no fact" means here.** It was checked in the snapshot of
    2026-12-22, for facts reported in 10-K filings. Company-specific elements are never in
    companyfacts, so a line a company tags with its own element looks untagged.

## 12. Problems hit

| # | Symptom | Root cause | Fix | Status |
|---|---|---|---|---|
| 1 | Browser-printed PDFs leave print times and `12/74` counters in 79% to 91% of chunks | The browser's print header and footer; the extractor keeps repeated lines without letters | Rendered the three filings with the Playwright flow; prints moved to `pdfs_alt/` | Fixed |
| 2 | Re-rendering a v1 filing gives different page numbers | Chromium 161 breaks pages a few lines differently from 145 | v1 PDFs are copied; new PDFs are committed and never re-rendered; the build checks cited pages | Mitigated |
| 3 | A statement line was not found on the statement's first page | Microsoft's statements run over a page break in the FY2023, FY2024 and FY2026 filings | Page map lists both pages | Fixed |
| 4 | Negative amounts did not parse | Microsoft prints `(44,477 )` | Token pattern allows the space | Fixed |
| 5 | A label such as "EMEA (1)" or "United States (a)" did not match the row name | The footnote mark is part of the label line in the text layer | `filing_pages.label_matches` ignores a trailing footnote mark | Fixed |
| 6 | `IndexError` reading Microsoft's FY2024 segment revenue from the FY2026 10-K, page 81 | From FY2025 the segment is a heading with a "Revenue" row under it, and the first heading is the last line of page 80, so the first "Revenue" row on page 81 has no heading above it | `filing_pages.nested_row`, reading the page with the tail of the previous page | Fixed |
| 7 | Regional figures read from the wrong column | Apple's and Alphabet's regional tables interleave a change or percentage column | Column step 2 for those tables | Fixed |
| 8 | No depreciation fact for Microsoft's cash flow line | Company-specific XBRL element, not in companyfacts; the us-gaap `Depreciation` fact is a rounded note figure | Six years read from the statements, with pages | Fixed; FY2019-FY2020 NULL |
| 9 | Older years changed meaning under the plain rule (Apple debt, Alphabet debt, Microsoft operating expenses) | For those years companyfacts has no fact under the tag used later, or the same tag carried a different amount in an older filing | Declared computed values with identity checks (7.2) | Fixed |
| 10 | Alphabet EPS fell from 49.59 to 2.96 between FY2019 and FY2020 | FY2019 was never restated to the later share basis | FY2019 stored as NULL | Fixed |
| 11 | Alphabet dividends missing for FY2019-FY2021 | companyfacts has no `PaymentsOfDividends` fact for FY2018-FY2021 | 0 from the FY2023 10-K's sentence, origin `filing-statement` | Fixed |
| 12 | A filing printed a different depreciation figure from the database | Microsoft's FY2026 recast of the cash flow statement | Latest presentation stored, older printings recorded as known differences | Documented |
| 13 | A test could not find "Future finance lease payments, net and other" on Alphabet's page 71 | The label wraps over two lines, so the figures attach to "other" | The test matches the table as running text | Fixed |
| 14 | Two notes in `curated_v2.py` stated causes that had not been read anywhere (a share split; what an older tag "also included") | Written from memory | Replaced with what the data shows (the ratios; "no fact for earlier years") | Fixed |
| 15 | Table comments were missing from the stored schema | SQLite does not keep a comment placed before `CREATE TABLE` | Comments moved inside the statements | Fixed |
| 16 | Alphabet shows only three 10-Ks on the submissions API | The "recent" block holds about 1,000 filings of any form | Enough for the corpus; noted in the JSON | Documented |
| 17 | The companyfacts snapshots are too large to track | 6.6 to 10.1 MB per company on disk | Compact tracked extract: 38 concepts, annual 10-K facts, one fact per line | Fixed |
| 18 | `(In millions)` is removed as boilerplate from some Microsoft text | It is on 30% of pages (section 6) | None: `app/tools/pdf_tool.py` is outside this task | Open |
| 19 | Field notes said a tag was used "only from" a given 10-K on, which a final check of the extracts contradicted | The first look covered FY2019 onward. Older filings carry `LongTermDebt` (Apple, year-ends 2012-2014), `OperatingExpenses` (Microsoft, FY2011-FY2015) and `PaymentsOfDividends` (Alphabet, 2013-2017) | Notes reworded to the years they are about; database rebuilt; `test_tag_coverage_stated_in_the_field_notes_matches_the_extracts` added | Fixed |
| 20 | A field note said the FY2026 10-K "moved" an amount between two cash flow lines, which the filing does not say | Inferred from two numbers | The two statements were compared line by line (33 lines, two differ, equal and opposite); note reworded; test added | Fixed |

## 13. Row counts

| Table | AAPL | MSFT | GOOGL | Total |
|---|---|---|---|---|
| companies | 1 | 1 | 1 | 3 |
| income_statements | 8 | 8 | 7 | 23 |
| balance_sheets | 8 | 8 | 7 | 23 |
| cash_flows | 8 | 8 | 7 | 23 |
| free_cash_flow (view) | 8 | 8 | 7 | 23 |
| segment_revenue | 30 | 12 | 20 | 62 |
| geographic_revenue | 30 | 12 | 25 | 67 |
| segment_revenue_prior_basis | 0 | 12 | 0 | 12 |
| data_sources | 25 | 26 | 25 | 76 |
| value_provenance | 184 | 184 | 161 | 529 |
| verified_values | 360 | 302 | 254 | 916 |

Fiscal years: Apple and Microsoft FY2019 to FY2026, Alphabet FY2019 to FY2025. Curated
tables: FY2021 to FY2026 (Apple, Microsoft regions), FY2023 to FY2026 (Microsoft segments,
current composition), FY2021 to FY2025 (Alphabet), FY2021 to FY2024 (Microsoft, earlier
composition).

## 14. What the code that uses v2 should know

- `app.coverage.read_coverage(data/v2/financials.db, data/v2/pdfs)` works on this data and
  gives: SQL years "2019-2026 (GOOGL 2019-2025)"; "the eleven 10-K filings (AAPL and MSFT:
  fiscal years 2023 to 2026; GOOGL: fiscal years 2023 to 2025)".
- `sql_tool.build_schema_doc` on v2 is 6,922 characters, about 1,610 tokens (cl100k_base),
  against 3,650 characters and about 860 tokens for v1. The three provenance tables and
  the table comments account for the increase. `run_sql` reads the view and the provenance
  tables without change.
- The v2 search index is not built. That step embeds 1,155 chunks and belongs to the build
  command, not to this task.
- Suggested additions to the SQL notes for v2: cash paid is positive; free cash flow is the
  view; Microsoft's two segment tables must not be mixed; `total_operating_expenses`
  includes cost of revenues for Alphabet; `depreciation_amortization` is three different
  lines; FY2019 to FY2020 values (and FY2021 balance sheets) are XBRL-only;
  `verified_values` gives the file and page for a number.
- A report can cite a page for an SQL number:
  `SELECT source_file, source_page, printed_label, printed_value FROM verified_values
  WHERE table_name = 'cash_flows' AND company_ticker = 'MSFT' AND field = 'capital_expenditures'
  AND fiscal_year = 2026` returns `MSFT_FY2026_10-K.pdf`, 51, "Additions to property and
  equipment", `(115,948)`.
- Questions that v1 must refuse become answerable on v2: Microsoft's FY2023 risk factors
  (the FY2023 10-K is in the corpus) and Apple's FY2021 revenue (income statements start in
  FY2019).

## 15. Decisions made here, for the decision log

`docs/decisions.md` was not edited. These are the choices that belong in it:

1. **FY2023 PDFs are the Playwright renders**, not the browser prints (section 5): 0 against
   174 to 327 print-artifact lines in chunks, and page numbers comparable with the other
   filings.
2. **PDFs are committed and never re-rendered**; v1 PDFs are copied (5.1). Page numbers are
   data.
3. **One selection rule, v1's, plus declared departures** (7.2). A value that would change
   meaning is computed with an identity check or stored as NULL. Nothing is silently
   different from the plain rule.
4. **Cash paid is positive; free cash flow = operating cash flow - capital expenditures.**
5. **Cash-flow tags are chosen per company from the statement and then tested on every
   page** (7.4). Microsoft's depreciation line is read from the filings.
6. **A recast line follows the most recent filing, and the earlier printings stay on
   record** (7.5).
7. **Microsoft's two segment compositions live in two tables** (8.1).
8. **Every stored value carries its provenance, and the build fails on any difference
   between a filing page and the database that is not listed.** 916 checks today.
9. **The database builds offline from tracked extracts**; the raw companyfacts JSON is not
   tracked.
10. **The SEC User-Agent comes from `SEC_USER_AGENT`**; no script or data file holds it.
