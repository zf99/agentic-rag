# Alphabet (GOOGL) — Financial Analysis, FY2019–FY2025

Source: local SQL database of annual financial statements only. Raw amounts in the database are USD; tables show USD billions (ROUND(x/1e9,1)) unless the header says otherwise. Every growth rate, share, margin and ratio is computed in SQL and rounded in SQL. Evidence ids in square brackets refer to the SQL result the figures come from.

## Scope and data notes

- Alphabet's fiscal year ends 31 December. The latest fiscal year in the data is **FY2025 (ended 2025-12-31)**; there is no FY2026 for Alphabet in the database. All tables cover FY2019–FY2025.
- Segment and regional revenue exist only for **FY2021–FY2025** (the segment_revenue and geographic_revenue tables start at FY2021). Revenue by segment/region is therefore n/a for FY2019–FY2020.
- **"Hedging gains (losses)" is a reconciliation item**, not a business segment or a region: it appears in both the segment and the region tables, it reconciles each dimension to consolidated revenue (segment sum incl. hedging = consolidated revenue in every year FY2021–FY2025 [E538]), and it is never added to business-segment totals or to regional totals. In FY2025 it is negative (-0.1 USD bn), which is why its share rounds to -0.0%.
- **Gross profit is NULL for Alphabet in every year** (Alphabet does not report a gross profit line). Gross margin is therefore computed as (revenue − cost_of_revenue) / revenue.
- **Diluted EPS FY2019 is NULL in the database**: the pre-FY2022 10-K per-share basis differs (a 1:20 split restated FY2020–FY2021) and the database left FY2019 NULL so that the EPS column is on one share basis. Shown as n/a.
- **Total debt for Alphabet is the total face value of its notes, including the current portion; it excludes finance leases and commercial paper** ([E409], data_sources). Apple's and Microsoft's figures are carrying values, so the ratio is not strictly comparable across companies.
- Cash line available in the database is **cash and cash equivalents only**; the database has no short-term investments line.
- **Earliest-year provenance**: income statements FY2019–FY2020, cash flows FY2019–FY2020 and balance sheets FY2019–FY2021 come from XBRL data only and are not printed in any 10-K of the corpus ([E411], value_provenance.pdf_check = 'xbrl-only'). Supplied 10-Ks cover FY2023–FY2025.
- Dividends: Alphabet paid no dividends in FY2019–FY2023; dividend payments begin in FY2024 (first paid June 2024) ([E409] data_sources; E193).
- The database has no revenue-by-segment or revenue-by-region rows for FY2019–FY2020, so no FY2021 growth rate can be computed for segments or regions.

---

## Table 1 — Revenue and growth

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2019 | 161.9 | n/a | 34.2 | 34.3 | n/a | n/a | E195 |
| FY2020 | 182.5 | 12.8 | 41.2 | 40.3 | 17.3 | 2.93 | E195 |
| FY2021 | 257.6 | 41.2 | 78.7 | 76.0 | 88.8 | 5.61 | E195 |
| FY2022 | 282.8 | 9.8 | 74.8 | 60.0 | -21.1 | 4.56 | E195 |
| FY2023 | 307.4 | 8.7 | 84.3 | 73.8 | 23.0 | 5.80 | E195 |
| FY2024 | 350.0 | 13.9 | 112.4 | 100.1 | 35.7 | 8.04 | E195 |
| FY2025 | 402.8 | 15.1 | 129.0 | 132.2 | 32.0 | 10.81 | E195 |

- Revenue growth = 100 x (revenue − revenue of the year before) / revenue of the year before. n/a for FY2019 (first fiscal year in the database).
- Net income growth = 100 x (net income − net income of the year before) / net income of the year before. n/a for FY2019.
- Diluted EPS FY2019 = n/a (NULL in the database; see scope notes). Diluted EPS shown to two decimals.

## Table 2 — Revenue by segment (FY2024 vs FY2025)

| Segment | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Google Services | 304.9 | 342.7 | 12.4 | 85.1 | E190 |
| Google Cloud | 43.2 | 58.7 | 35.8 | 14.6 | E190 |
| Other Bets | 1.6 | 1.5 | -6.7 | 0.4 | E190 |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | E190 |

- Growth = 100 x (FY2025 revenue − FY2024 revenue) / FY2024 revenue.
- Share of FY2025 revenue = segment revenue / consolidated revenue of FY2025 x 100 (denominator: consolidated revenue 402.8 USD bn, [E195]).
- "Hedging gains (losses)" is a reconciliation item, not a business segment; it is shown so that the segment rows reconcile to consolidated revenue (FY2025 segment sum including hedging = 402.8 USD bn = consolidated revenue, [E538]). Its share rounds to -0.0% because its FY2025 amount is slightly negative.
- Segment data starts at FY2021; FY2021–FY2025 levels are in Table 4.

## Table 3 — Revenue by region (FY2024 vs FY2025)

| Region | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| United States | 170.4 | 194.2 | 14.0 | 48.2 | E191 |
| EMEA | 102.1 | 117.2 | 14.7 | 29.1 | E191 |
| APAC | 56.8 | 67.7 | 19.1 | 16.8 | E191 |
| Other Americas | 20.4 | 23.9 | 17.1 | 5.9 | E191 |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | E191 |

- Growth = 100 x (FY2025 revenue − FY2024 revenue) / FY2024 revenue.
- Share of FY2025 revenue = region revenue / consolidated revenue of FY2025 x 100 (denominator: consolidated revenue 402.8 USD bn, [E195]).
- "Hedging gains (losses)" is a reconciliation item, not a region; regional rows including it reconcile to consolidated revenue in every year FY2021–FY2025 ([E538]).
- Region data starts at FY2021; FY2021–FY2025 levels are in Table 5.

## Table 4 — Segment revenue history (USD bn)

| Segment | FY2021 | FY2022 | FY2023 | FY2024 | FY2025 | Evidence |
|---|---|---|---|---|---|---|
| Google Services | 237.5 | 253.5 | 272.5 | 304.9 | 342.7 | E194 |
| Google Cloud | 19.2 | 26.3 | 33.1 | 43.2 | 58.7 | E194 |
| Other Bets | 0.8 | 1.1 | 1.5 | 1.6 | 1.5 | E194 |
| Hedging gains (losses) — reconciliation item | 0.1 | 2.0 | 0.2 | 0.2 | -0.1 | E194 |

Supplementary — segment growth and change by year:

| Segment | FY2022 growth (%) | FY2023 growth (%) | FY2024 growth (%) | FY2025 growth (%) | FY2025 change (USD bn) | Evidence |
|---|---|---|---|---|---|---|
| Google Services | 6.7 | 7.5 | 11.9 | 12.4 | 37.8 | E410 |
| Google Cloud | 36.8 | 25.9 | 30.6 | 35.8 | 15.5 | E410 |
| Other Bets | 41.8 | 43.0 | 7.9 | -6.7 | -0.1 | E410 |
| Hedging gains (losses) — reconciliation item | 1215.4 | -88.0 | -10.6 | -160.2 | -0.3 | E410 |

- Growth = 100 x (revenue − revenue of the year before) / revenue of the year before. Change = revenue − revenue of the year before.
- Segment revenue begins at FY2021, so no growth rate is available for FY2021 (n/a). Levels only: no derived columns in the first table.
- The "Hedging gains (losses)" growth rates are on a tiny, sign-changing base and are not meaningful as a business trend.

## Table 5 — Regional revenue history (USD bn)

| Region | FY2021 | FY2022 | FY2023 | FY2024 | FY2025 | Evidence |
|---|---|---|---|---|---|---|
| United States | 117.9 | 134.8 | 146.3 | 170.4 | 194.2 | E188 |
| EMEA | 79.1 | 82.1 | 91.0 | 102.1 | 117.2 | E188 |
| APAC | 46.1 | 47.0 | 51.5 | 56.8 | 67.7 | E188 |
| Other Americas | 14.4 | 17.0 | 18.3 | 20.4 | 23.9 | E188 |
| Hedging gains (losses) — reconciliation item | 0.1 | 2.0 | 0.2 | 0.2 | -0.1 | E188 |

Supplementary — regional growth by year:

| Region | FY2022 growth (%) | FY2023 growth (%) | FY2024 growth (%) | FY2025 growth (%) | Evidence |
|---|---|---|---|---|---|
| United States | 14.4 | 8.5 | 16.5 | 14.0 | E412 |
| EMEA | 3.7 | 10.9 | 12.2 | 14.7 | E412 |
| APAC | 2.0 | 9.5 | 10.3 | 19.1 | E412 |
| Other Americas | 17.9 | 7.9 | 11.5 | 17.1 | E412 |
| Hedging gains (losses) — reconciliation item | 1215.4 | -88.0 | -10.6 | -160.2 | E412 |

- Growth = 100 x (revenue − revenue of the year before) / revenue of the year before. Levels only in the first table: no derived columns.
- Region revenue begins at FY2021, so no growth rate is available for FY2021 (n/a).

## Table 6 — Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Net income (USD bn) | Evidence |
|---|---|---|---|---|---|---|
| FY2019 | 55.6 | 21.1 | 21.2 | 16.1 | 34.3 | E537 |
| FY2020 | 53.6 | 22.6 | 22.1 | 15.1 | 40.3 | E537 |
| FY2021 | 56.9 | 30.6 | 29.5 | 12.3 | 76.0 | E537 |
| FY2022 | 55.4 | 26.5 | 21.2 | 14.0 | 60.0 | E537 |
| FY2023 | 56.6 | 27.4 | 24.0 | 14.8 | 73.8 | E537 |
| FY2024 | 58.2 | 32.1 | 28.6 | 14.1 | 100.1 | E537 |
| FY2025 | 59.7 | 32.0 | 32.8 | 15.2 | 132.2 | E537 |

- Gross margin = 100 x (revenue − cost_of_revenue) / revenue. Alphabet reports **no gross_profit** (NULL in every year in the database), so the definition based on revenue less cost_of_revenue is used.
- Operating margin = 100 x operating_income / revenue.
- Net margin = 100 x net_income / revenue.
- R&D as % of revenue = 100 x research_and_development / revenue.
- Net income (USD bn) is the same figure as in Table 1 (E195); it is carried here with the profitability query's own id (E537).

## Table 7 — Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 18.5 | 275.9 | 74.5 | 201.4 | 4.0 | 3.37 | 0.02 | E192 |
| FY2020 | 26.5 | 319.6 | 97.1 | 222.5 | 14.0 | 3.07 | 0.06 | E192 |
| FY2021 | 20.9 | 359.3 | 107.6 | 251.6 | 13.0 | 2.93 | 0.05 | E192 |
| FY2022 | 21.9 | 365.3 | 109.1 | 256.1 | 13.0 | 2.38 | 0.05 | E192 |
| FY2023 | 24.0 | 402.4 | 119.0 | 283.4 | 13.0 | 2.10 | 0.05 | E192 |
| FY2024 | 23.5 | 450.3 | 125.2 | 325.1 | 12.0 | 1.84 | 0.04 | E192 |
| FY2025 | 30.7 | 595.3 | 180.0 | 415.3 | 49.1 | 2.01 | 0.12 | E192 |

- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity. For Alphabet, total_debt is the total face value of its notes including the current portion (excludes finance leases and commercial paper; [E409]).
- Cash and equivalents is cash and cash equivalents only; the database has no short-term investments line.
- FY2019–FY2021 balance sheet values are XBRL-only (not printed in any supplied 10-K; [E411]).

## Table 8 — Cash flow and capital expenditure

| Fiscal year | Operating cash flow (USD bn) | Capital expenditures (USD bn) | Free cash flow (USD bn) | CapEx as % of revenue | FCF margin (%) | Share repurchases (USD bn) | Dividends paid (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 54.5 | 23.5 | 31.0 | 14.5 | 19.1 | 18.4 | 0.0 | E193 |
| FY2020 | 65.1 | 22.3 | 42.8 | 12.2 | 23.5 | 31.1 | 0.0 | E193 |
| FY2021 | 91.7 | 24.6 | 67.0 | 9.6 | 26.0 | 50.3 | 0.0 | E193 |
| FY2022 | 91.5 | 31.5 | 60.0 | 11.1 | 21.2 | 59.3 | 0.0 | E193 |
| FY2023 | 101.7 | 32.3 | 69.5 | 10.5 | 22.6 | 61.5 | 0.0 | E193 |
| FY2024 | 125.3 | 52.5 | 72.8 | 15.0 | 20.8 | 62.2 | 7.4 | E193 |
| FY2025 | 164.7 | 91.4 | 73.3 | 22.7 | 18.2 | 45.7 | 10.0 | E193 |

- Free cash flow = operating_cash_flow − capital_expenditures.
- CapEx as % of revenue = 100 x capital_expenditures / revenue.
- FCF margin = 100 x free cash flow / revenue.
- Capital expenditures, share repurchases and dividends paid are cash paid (stored as positive numbers in the database).
- Dividends paid are 0.0 in FY2019–FY2023 (no dividend was paid; first dividend paid June 2024, [E409]).
- FY2019–FY2020 cash flow values are XBRL-only (not printed in any supplied 10-K; [E411]).

## Table 9 — Main year-over-year movers, FY2023 → FY2024 → FY2025

Units are in the metric name. "Change" is the USD bn difference for money rows, percentage points for margin rows and ratio points for ratio rows. "Growth" is 100 x change / prior-year value (money rows only; n/a for margins and ratios).

| Metric | FY2023 | FY2024 | FY2025 | Change FY2024 vs FY2023 | Change FY2025 vs FY2024 | Growth FY2024 (%) | Growth FY2025 (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| Revenue (USD bn) | 307.4 | 350.0 | 402.8 | 42.6 | 52.8 | 13.9 | 15.1 | E539 |
| Operating income (USD bn) | 84.3 | 112.4 | 129.0 | 28.1 | 16.6 | 33.3 | 14.8 | E539 |
| Net income (USD bn) | 73.8 | 100.1 | 132.2 | 26.3 | 32.1 | 35.7 | 32.0 | E539 |
| Operating cash flow (USD bn) | 101.7 | 125.3 | 164.7 | 23.6 | 39.4 | 23.1 | 31.5 | E539 |
| Capital expenditures (USD bn) | 32.3 | 52.5 | 91.4 | 20.3 | 38.9 | 62.9 | 74.1 | E539 |
| Free cash flow (USD bn) | 69.5 | 72.8 | 73.3 | 3.3 | 0.5 | 4.7 | 0.7 | E539 |
| Share repurchases (USD bn) | 61.5 | 62.2 | 45.7 | 0.7 | -16.5 | 1.2 | -26.5 | E539 |
| Dividends paid (USD bn) | 0.0 | 7.4 | 10.0 | 7.4 | 2.7 | n/a | 36.5 | E539 |
| Total assets (USD bn) | 402.4 | 450.3 | 595.3 | 47.9 | 145.0 | 11.9 | 32.2 | E539 |
| Total liabilities (USD bn) | 119.0 | 125.2 | 180.0 | 6.2 | 54.8 | 5.2 | 43.8 | E539 |
| Total debt (USD bn) | 13.0 | 12.0 | 49.1 | -1.0 | 37.1 | -7.7 | 309.0 | E539 |
| Cash and equivalents (USD bn) | 24.0 | 23.5 | 30.7 | -0.6 | 7.2 | -2.4 | 30.9 | E539 |
| Stockholders' equity (USD bn) | 283.4 | 325.1 | 415.3 | 41.7 | 90.2 | 14.7 | 27.7 | E539 |
| Gross margin (%) | 56.6 | 58.2 | 59.7 | 1.6 | 1.5 | n/a | n/a | E539 |
| Operating margin (%) | 27.4 | 32.1 | 32.0 | 4.7 | -0.1 | n/a | n/a | E539 |
| Net margin (%) | 24.0 | 28.6 | 32.8 | 4.6 | 4.2 | n/a | n/a | E539 |
| Current ratio | 2.10 | 1.84 | 2.01 | -0.26 | 0.17 | n/a | n/a | E539 |
| Debt to equity | 0.05 | 0.04 | 0.12 | -0.01 | 0.08 | n/a | n/a | E539 |

Segment movers over the same two years (growth; change in USD bn for FY2025):

| Segment | Growth FY2024 (%) | Growth FY2025 (%) | FY2025 change (USD bn) | Evidence |
|---|---|---|---|---|
| Google Cloud | 30.6 | 35.8 | 15.5 | E410 |
| Google Services | 11.9 | 12.4 | 37.8 | E410 |
| Other Bets | 7.9 | -6.7 | -0.1 | E410 |
| Hedging gains (losses) — reconciliation item | -10.6 | -160.2 | -0.3 | E410 |

Regional movers over the same two years:

| Region | Growth FY2024 (%) | Growth FY2025 (%) | Evidence |
|---|---|---|---|
| APAC | 10.3 | 19.1 | E412 |
| Other Americas | 11.5 | 17.1 | E412 |
| EMEA | 12.2 | 14.7 | E412 |
| United States | 16.5 | 14.0 | E412 |
| Hedging gains (losses) — reconciliation item | -10.6 | -160.2 | E412 |

- Change = value FY − value of the year before. Growth = 100 x change / value of the year before.
- Dividends paid had no FY2023 base (0.0), so FY2024 growth is n/a.

---

## Findings

- **Google Cloud was the fastest-growing segment**, up 35.8% in FY2025 to 58.7 USD bn [E190] after 30.6% in FY2024 [E410], versus 12.4% growth for Google Services to 342.7 USD bn [E190], which is still 85.1% of FY2025 revenue [E190]; Other Bets declined 6.7% to 1.5 USD bn [E190]. Group revenue rose 15.1% to 402.8 USD bn in FY2025 [E195], the strongest rate since FY2021's 41.2% [E195].
- By region, **APAC grew fastest in FY2025 at 19.1%** to 67.7 USD bn [E191] (after 10.3% in FY2024 [E412]), while the United States remains the largest region at 194.2 USD bn, 48.2% of revenue, up 14.0% [E191].
- **Margins expanded through FY2024 and were broadly flat in FY2025**: gross margin rose 1.6 points in FY2024 to 58.2% and another 1.5 points to 59.7% in FY2025 [E539]; operating margin jumped 4.7 points to 32.1% in FY2024 but slipped 0.1 point to 32.0% in FY2025 [E539]; net margin kept rising, up 4.2 points to 32.8% in FY2025 [E539], with net income up 32.0% to 132.2 USD bn [E195]. R&D rose to 15.2% of revenue in FY2025 from 14.1% in FY2024 [E537], and diluted EPS reached 10.81 [E195].
- **The balance sheet expanded sharply in FY2025**: total assets rose 32.2% (+145.0 USD bn) to 595.3 USD bn [E539] and stockholders' equity 27.7% (+90.2 USD bn) to 415.3 USD bn [E539], while **total debt jumped from 12.0 to 49.1 USD bn (+37.1 USD bn, +309.0%)**, lifting debt to equity from 0.04 to 0.12 [E539] and total liabilities 43.8% to 180.0 USD bn [E539]; cash and equivalents rose 30.9% to 30.7 USD bn and the current ratio recovered from 1.84 to 2.01 [E539].
- **Cash generation kept pace but free cash flow stalled because of capital expenditure**: operating cash flow grew 31.5% to 164.7 USD bn in FY2025 [E539] while capital expenditures grew 74.1% to 91.4 USD bn [E539] (62.9% growth in FY2024 [E539]), taking CapEx from 10.5% of revenue in FY2023 to 15.0% in FY2024 and 22.7% in FY2025 [E193]; free cash flow was 73.3 USD bn, up only 0.5 USD bn, and the FCF margin fell 2.6 points to 18.2% [E193].
- **Capital returns shifted**: share repurchases fell 26.5% (-16.5 USD bn) to 45.7 USD bn in FY2025 [E539], while dividends paid rose from 7.4 to 10.0 USD bn [E539] after the first dividend in FY2024 [E409].

---

## Machine-readable list

Format: value | metric | fiscal year | evidence id

161.9 | Revenue (USD bn) | FY2019 | E195
n/a | Revenue growth (%) | FY2019 | E195
34.2 | Operating income (USD bn) | FY2019 | E195
34.3 | Net income (USD bn) | FY2019 | E195
n/a | Net income growth (%) | FY2019 | E195
n/a | Diluted EPS (USD) | FY2019 | E195
182.5 | Revenue (USD bn) | FY2020 | E195
12.8 | Revenue growth (%) | FY2020 | E195
41.2 | Operating income (USD bn) | FY2020 | E195
40.3 | Net income (USD bn) | FY2020 | E195
17.3 | Net income growth (%) | FY2020 | E195
2.93 | Diluted EPS (USD) | FY2020 | E195
257.6 | Revenue (USD bn) | FY2021 | E195
41.2 | Revenue growth (%) | FY2021 | E195
78.7 | Operating income (USD bn) | FY2021 | E195
76.0 | Net income (USD bn) | FY2021 | E195
88.8 | Net income growth (%) | FY2021 | E195
5.61 | Diluted EPS (USD) | FY2021 | E195
282.8 | Revenue (USD bn) | FY2022 | E195
9.8 | Revenue growth (%) | FY2022 | E195
74.8 | Operating income (USD bn) | FY2022 | E195
60.0 | Net income (USD bn) | FY2022 | E195
-21.1 | Net income growth (%) | FY2022 | E195
4.56 | Diluted EPS (USD) | FY2022 | E195
307.4 | Revenue (USD bn) | FY2023 | E195
8.7 | Revenue growth (%) | FY2023 | E195
84.3 | Operating income (USD bn) | FY2023 | E195
73.8 | Net income (USD bn) | FY2023 | E195
23.0 | Net income growth (%) | FY2023 | E195
5.80 | Diluted EPS (USD) | FY2023 | E195
350.0 | Revenue (USD bn) | FY2024 | E195
13.9 | Revenue growth (%) | FY2024 | E195
112.4 | Operating income (USD bn) | FY2024 | E195
100.1 | Net income (USD bn) | FY2024 | E195
35.7 | Net income growth (%) | FY2024 | E195
8.04 | Diluted EPS (USD) | FY2024 | E195
402.8 | Revenue (USD bn) | FY2025 | E195
15.1 | Revenue growth (%) | FY2025 | E195
129.0 | Operating income (USD bn) | FY2025 | E195
132.2 | Net income (USD bn) | FY2025 | E195
32.0 | Net income growth (%) | FY2025 | E195
10.81 | Diluted EPS (USD) | FY2025 | E195
304.9 | Google Services revenue (USD bn) | FY2024 | E190
342.7 | Google Services revenue (USD bn) | FY2025 | E190
12.4 | Google Services growth (%) | FY2025 | E190
85.1 | Google Services share of FY2025 revenue (%) | FY2025 | E190
43.2 | Google Cloud revenue (USD bn) | FY2024 | E190
58.7 | Google Cloud revenue (USD bn) | FY2025 | E190
35.8 | Google Cloud growth (%) | FY2025 | E190
14.6 | Google Cloud share of FY2025 revenue (%) | FY2025 | E190
1.6 | Other Bets revenue (USD bn) | FY2024 | E190
1.5 | Other Bets revenue (USD bn) | FY2025 | E190
-6.7 | Other Bets growth (%) | FY2025 | E190
0.4 | Other Bets share of FY2025 revenue (%) | FY2025 | E190
0.2 | Hedging gains (losses) reconciliation item (USD bn) | FY2024 | E190
-0.1 | Hedging gains (losses) reconciliation item (USD bn) | FY2025 | E190
-160.2 | Hedging gains (losses) growth (%) | FY2025 | E190
-0.0 | Hedging gains (losses) share of FY2025 revenue (%) | FY2025 | E190
170.4 | United States revenue (USD bn) | FY2024 | E191
194.2 | United States revenue (USD bn) | FY2025 | E191
14.0 | United States growth (%) | FY2025 | E191
48.2 | United States share of FY2025 revenue (%) | FY2025 | E191
102.1 | EMEA revenue (USD bn) | FY2024 | E191
117.2 | EMEA revenue (USD bn) | FY2025 | E191
14.7 | EMEA growth (%) | FY2025 | E191
29.1 | EMEA share of FY2025 revenue (%) | FY2025 | E191
56.8 | APAC revenue (USD bn) | FY2024 | E191
67.7 | APAC revenue (USD bn) | FY2025 | E191
19.1 | APAC growth (%) | FY2025 | E191
16.8 | APAC share of FY2025 revenue (%) | FY2025 | E191
20.4 | Other Americas revenue (USD bn) | FY2024 | E191
23.9 | Other Americas revenue (USD bn) | FY2025 | E191
17.1 | Other Americas growth (%) | FY2025 | E191
5.9 | Other Americas share of FY2025 revenue (%) | FY2025 | E191
237.5 | Google Services revenue (USD bn) | FY2021 | E194
253.5 | Google Services revenue (USD bn) | FY2022 | E194
272.5 | Google Services revenue (USD bn) | FY2023 | E194
19.2 | Google Cloud revenue (USD bn) | FY2021 | E194
26.3 | Google Cloud revenue (USD bn) | FY2022 | E194
33.1 | Google Cloud revenue (USD bn) | FY2023 | E194
0.8 | Other Bets revenue (USD bn) | FY2021 | E194
1.1 | Other Bets revenue (USD bn) | FY2022 | E194
1.5 | Other Bets revenue (USD bn) | FY2023 | E194
0.1 | Hedging gains (losses) reconciliation item (USD bn) | FY2021 | E194
2.0 | Hedging gains (losses) reconciliation item (USD bn) | FY2022 | E194
0.2 | Hedging gains (losses) reconciliation item (USD bn) | FY2023 | E194
36.8 | Google Cloud growth (%) | FY2022 | E410
25.9 | Google Cloud growth (%) | FY2023 | E410
30.6 | Google Cloud growth (%) | FY2024 | E410
6.7 | Google Services growth (%) | FY2022 | E410
7.5 | Google Services growth (%) | FY2023 | E410
11.9 | Google Services growth (%) | FY2024 | E410
41.8 | Other Bets growth (%) | FY2022 | E410
43.0 | Other Bets growth (%) | FY2023 | E410
7.9 | Other Bets growth (%) | FY2024 | E410
37.8 | Google Services FY2025 revenue change (USD bn) | FY2025 | E410
15.5 | Google Cloud FY2025 revenue change (USD bn) | FY2025 | E410
-0.1 | Other Bets FY2025 revenue change (USD bn) | FY2025 | E410
117.9 | United States revenue (USD bn) | FY2021 | E188
134.8 | United States revenue (USD bn) | FY2022 | E188
146.3 | United States revenue (USD bn) | FY2023 | E188
79.1 | EMEA revenue (USD bn) | FY2021 | E188
82.1 | EMEA revenue (USD bn) | FY2022 | E188
91.0 | EMEA revenue (USD bn) | FY2023 | E188
46.1 | APAC revenue (USD bn) | FY2021 | E188
47.0 | APAC revenue (USD bn) | FY2022 | E188
51.5 | APAC revenue (USD bn) | FY2023 | E188
14.4 | Other Americas revenue (USD bn) | FY2021 | E188
17.0 | Other Americas revenue (USD bn) | FY2022 | E188
18.3 | Other Americas revenue (USD bn) | FY2023 | E188
0.1 | Hedging gains (losses) reconciliation item (USD bn) | FY2021 | E188
2.0 | Hedging gains (losses) reconciliation item (USD bn) | FY2022 | E188
0.2 | Hedging gains (losses) reconciliation item (USD bn) | FY2023 | E188
14.4 | United States growth (%) | FY2022 | E412
8.5 | United States growth (%) | FY2023 | E412
16.5 | United States growth (%) | FY2024 | E412
3.7 | EMEA growth (%) | FY2022 | E412
10.9 | EMEA growth (%) | FY2023 | E412
12.2 | EMEA growth (%) | FY2024 | E412
2.0 | APAC growth (%) | FY2022 | E412
9.5 | APAC growth (%) | FY2023 | E412
10.3 | APAC growth (%) | FY2024 | E412
17.9 | Other Americas growth (%) | FY2022 | E412
7.9 | Other Americas growth (%) | FY2023 | E412
11.5 | Other Americas growth (%) | FY2024 | E412
55.6 | Gross margin (%) | FY2019 | E537
21.1 | Operating margin (%) | FY2019 | E537
21.2 | Net margin (%) | FY2019 | E537
16.1 | R&D as % of revenue | FY2019 | E537
34.3 | Net income (USD bn) | FY2019 | E537
53.6 | Gross margin (%) | FY2020 | E537
22.6 | Operating margin (%) | FY2020 | E537
22.1 | Net margin (%) | FY2020 | E537
15.1 | R&D as % of revenue | FY2020 | E537
40.3 | Net income (USD bn) | FY2020 | E537
56.9 | Gross margin (%) | FY2021 | E537
30.6 | Operating margin (%) | FY2021 | E537
29.5 | Net margin (%) | FY2021 | E537
12.3 | R&D as % of revenue | FY2021 | E537
76.0 | Net income (USD bn) | FY2021 | E537
55.4 | Gross margin (%) | FY2022 | E537
26.5 | Operating margin (%) | FY2022 | E537
21.2 | Net margin (%) | FY2022 | E537
14.0 | R&D as % of revenue | FY2022 | E537
60.0 | Net income (USD bn) | FY2022 | E537
56.6 | Gross margin (%) | FY2023 | E537
27.4 | Operating margin (%) | FY2023 | E537
24.0 | Net margin (%) | FY2023 | E537
14.8 | R&D as % of revenue | FY2023 | E537
73.8 | Net income (USD bn) | FY2023 | E537
58.2 | Gross margin (%) | FY2024 | E537
32.1 | Operating margin (%) | FY2024 | E537
28.6 | Net margin (%) | FY2024 | E537
14.1 | R&D as % of revenue | FY2024 | E537
100.1 | Net income (USD bn) | FY2024 | E537
59.7 | Gross margin (%) | FY2025 | E537
32.0 | Operating margin (%) | FY2025 | E537
32.8 | Net margin (%) | FY2025 | E537
15.2 | R&D as % of revenue | FY2025 | E537
132.2 | Net income (USD bn) | FY2025 | E537
18.5 | Cash and equivalents (USD bn) | FY2019 | E192
275.9 | Total assets (USD bn) | FY2019 | E192
74.5 | Total liabilities (USD bn) | FY2019 | E192
201.4 | Stockholders' equity (USD bn) | FY2019 | E192
4.0 | Total debt (USD bn) | FY2019 | E192
3.37 | Current ratio | FY2019 | E192
0.02 | Debt to equity | FY2019 | E192
26.5 | Cash and equivalents (USD bn) | FY2020 | E192
319.6 | Total assets (USD bn) | FY2020 | E192
97.1 | Total liabilities (USD bn) | FY2020 | E192
222.5 | Stockholders' equity (USD bn) | FY2020 | E192
14.0 | Total debt (USD bn) | FY2020 | E192
3.07 | Current ratio | FY2020 | E192
0.06 | Debt to equity | FY2020 | E192
20.9 | Cash and equivalents (USD bn) | FY2021 | E192
359.3 | Total assets (USD bn) | FY2021 | E192
107.6 | Total liabilities (USD bn) | FY2021 | E192
251.6 | Stockholders' equity (USD bn) | FY2021 | E192
13.0 | Total debt (USD bn) | FY2021 | E192
2.93 | Current ratio | FY2021 | E192
0.05 | Debt to equity | FY2021 | E192
21.9 | Cash and equivalents (USD bn) | FY2022 | E192
365.3 | Total assets (USD bn) | FY2022 | E192
109.1 | Total liabilities (USD bn) | FY2022 | E192
256.1 | Stockholders' equity (USD bn) | FY2022 | E192
13.0 | Total debt (USD bn) | FY2022 | E192
2.38 | Current ratio | FY2022 | E192
0.05 | Debt to equity | FY2022 | E192
24.0 | Cash and equivalents (USD bn) | FY2023 | E192
402.4 | Total assets (USD bn) | FY2023 | E192
119.0 | Total liabilities (USD bn) | FY2023 | E192
283.4 | Stockholders' equity (USD bn) | FY2023 | E192
13.0 | Total debt (USD bn) | FY2023 | E192
2.10 | Current ratio | FY2023 | E192
0.05 | Debt to equity | FY2023 | E192
23.5 | Cash and equivalents (USD bn) | FY2024 | E192
450.3 | Total assets (USD bn) | FY2024 | E192
125.2 | Total liabilities (USD bn) | FY2024 | E192
325.1 | Stockholders' equity (USD bn) | FY2024 | E192
12.0 | Total debt (USD bn) | FY2024 | E192
1.84 | Current ratio | FY2024 | E192
0.04 | Debt to equity | FY2024 | E192
30.7 | Cash and equivalents (USD bn) | FY2025 | E192
595.3 | Total assets (USD bn) | FY2025 | E192
180.0 | Total liabilities (USD bn) | FY2025 | E192
415.3 | Stockholders' equity (USD bn) | FY2025 | E192
49.1 | Total debt (USD bn) | FY2025 | E192
2.01 | Current ratio | FY2025 | E192
0.12 | Debt to equity | FY2025 | E192
54.5 | Operating cash flow (USD bn) | FY2019 | E193
23.5 | Capital expenditures (USD bn) | FY2019 | E193
31.0 | Free cash flow (USD bn) | FY2019 | E193
14.5 | CapEx as % of revenue | FY2019 | E193
19.1 | FCF margin (%) | FY2019 | E193
18.4 | Share repurchases (USD bn) | FY2019 | E193
0.0 | Dividends paid (USD bn) | FY2019 | E193
65.1 | Operating cash flow (USD bn) | FY2020 | E193
22.3 | Capital expenditures (USD bn) | FY2020 | E193
42.8 | Free cash flow (USD bn) | FY2020 | E193
12.2 | CapEx as % of revenue | FY2020 | E193
23.5 | FCF margin (%) | FY2020 | E193
31.1 | Share repurchases (USD bn) | FY2020 | E193
0.0 | Dividends paid (USD bn) | FY2020 | E193
91.7 | Operating cash flow (USD bn) | FY2021 | E193
24.6 | Capital expenditures (USD bn) | FY2021 | E193
67.0 | Free cash flow (USD bn) | FY2021 | E193
9.6 | CapEx as % of revenue | FY2021 | E193
26.0 | FCF margin (%) | FY2021 | E193
50.3 | Share repurchases (USD bn) | FY2021 | E193
0.0 | Dividends paid (USD bn) | FY2021 | E193
91.5 | Operating cash flow (USD bn) | FY2022 | E193
31.5 | Capital expenditures (USD bn) | FY2022 | E193
60.0 | Free cash flow (USD bn) | FY2022 | E193
11.1 | CapEx as % of revenue | FY2022 | E193
21.2 | FCF margin (%) | FY2022 | E193
59.3 | Share repurchases (USD bn) | FY2022 | E193
0.0 | Dividends paid (USD bn) | FY2022 | E193
101.7 | Operating cash flow (USD bn) | FY2023 | E193
32.3 | Capital expenditures (USD bn) | FY2023 | E193
69.5 | Free cash flow (USD bn) | FY2023 | E193
10.5 | CapEx as % of revenue | FY2023 | E193
22.6 | FCF margin (%) | FY2023 | E193
61.5 | Share repurchases (USD bn) | FY2023 | E193
0.0 | Dividends paid (USD bn) | FY2023 | E193
125.3 | Operating cash flow (USD bn) | FY2024 | E193
52.5 | Capital expenditures (USD bn) | FY2024 | E193
72.8 | Free cash flow (USD bn) | FY2024 | E193
15.0 | CapEx as % of revenue | FY2024 | E193
20.8 | FCF margin (%) | FY2024 | E193
62.2 | Share repurchases (USD bn) | FY2024 | E193
7.4 | Dividends paid (USD bn) | FY2024 | E193
164.7 | Operating cash flow (USD bn) | FY2025 | E193
91.4 | Capital expenditures (USD bn) | FY2025 | E193
73.3 | Free cash flow (USD bn) | FY2025 | E193
22.7 | CapEx as % of revenue | FY2025 | E193
18.2 | FCF margin (%) | FY2025 | E193
45.7 | Share repurchases (USD bn) | FY2025 | E193
10.0 | Dividends paid (USD bn) | FY2025 | E193
42.6 | Revenue change (USD bn) | FY2024 | E539
52.8 | Revenue change (USD bn) | FY2025 | E539
28.1 | Operating income change (USD bn) | FY2024 | E539
16.6 | Operating income change (USD bn) | FY2025 | E539
26.3 | Net income change (USD bn) | FY2024 | E539
32.1 | Net income change (USD bn) | FY2025 | E539
23.6 | Operating cash flow change (USD bn) | FY2024 | E539
39.4 | Operating cash flow change (USD bn) | FY2025 | E539
20.3 | Capital expenditures change (USD bn) | FY2024 | E539
38.9 | Capital expenditures change (USD bn) | FY2025 | E539
3.3 | Free cash flow change (USD bn) | FY2024 | E539
0.5 | Free cash flow change (USD bn) | FY2025 | E539
0.7 | Share repurchases change (USD bn) | FY2024 | E539
-16.5 | Share repurchases change (USD bn) | FY2025 | E539
7.4 | Dividends paid change (USD bn) | FY2024 | E539
2.7 | Dividends paid change (USD bn) | FY2025 | E539
47.9 | Total assets change (USD bn) | FY2024 | E539
145.0 | Total assets change (USD bn) | FY2025 | E539
6.2 | Total liabilities change (USD bn) | FY2024 | E539
54.8 | Total liabilities change (USD bn) | FY2025 | E539
-1.0 | Total debt change (USD bn) | FY2024 | E539
37.1 | Total debt change (USD bn) | FY2025 | E539
309.0 | Total debt growth (%) | FY2025 | E539
-0.6 | Cash and equivalents change (USD bn) | FY2024 | E539
7.2 | Cash and equivalents change (USD bn) | FY2025 | E539
41.7 | Stockholders' equity change (USD bn) | FY2024 | E539
90.2 | Stockholders' equity change (USD bn) | FY2025 | E539
33.3 | Operating income growth (%) | FY2024 | E539
14.8 | Operating income growth (%) | FY2025 | E539
23.1 | Operating cash flow growth (%) | FY2024 | E539
31.5 | Operating cash flow growth (%) | FY2025 | E539
62.9 | Capital expenditures growth (%) | FY2024 | E539
74.1 | Capital expenditures growth (%) | FY2025 | E539
4.7 | Free cash flow growth (%) | FY2024 | E539
0.7 | Free cash flow growth (%) | FY2025 | E539
1.2 | Share repurchases growth (%) | FY2024 | E539
-26.5 | Share repurchases growth (%) | FY2025 | E539
36.5 | Dividends paid growth (%) | FY2025 | E539
11.9 | Total assets growth (%) | FY2024 | E539
32.2 | Total assets growth (%) | FY2025 | E539
5.2 | Total liabilities growth (%) | FY2024 | E539
43.8 | Total liabilities growth (%) | FY2025 | E539
14.7 | Stockholders' equity growth (%) | FY2024 | E539
27.7 | Stockholders' equity growth (%) | FY2025 | E539
1.6 | Gross margin change (pp) | FY2024 | E539
1.5 | Gross margin change (pp) | FY2025 | E539
4.7 | Operating margin change (pp) | FY2024 | E539
-0.1 | Operating margin change (pp) | FY2025 | E539
4.6 | Net margin change (pp) | FY2024 | E539
4.2 | Net margin change (pp) | FY2025 | E539
-0.26 | Current ratio change | FY2024 | E539
0.17 | Current ratio change | FY2025 | E539
-0.01 | Debt to equity change | FY2024 | E539
0.08 | Debt to equity change | FY2025 | E539
