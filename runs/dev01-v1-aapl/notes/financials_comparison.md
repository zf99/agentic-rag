# Cross-company comparison — all companies in the local SQL financial database

Source: local SQL financial statement database only (tables `income_statements`, `balance_sheets`, `companies`).
No outside data used. All ratios are computed in SQL; no figure is hand-calculated.
Prepared for: cross-company comparison task (request stated an AAPL-only scope; the database actually holds three companies — see Scope note).

## Scope actually present in the database

| Ticker | Company | Sector | FY end | FY rows (income stmt) | First FY | Last FY | Balance sheet FY rows |
|---|---|---|---|---|---|---|---|
| AAPL | Apple Inc. | Technology | September | 3 | 2023 | 2025 | 3 |
| GOOGL | Alphabet Inc. | Technology | December | 3 | 2023 | 2025 | 3 |
| MSFT | Microsoft Corporation | Technology | June | 3 | 2023 | 2025 | 3 |

[E114]

**Scope note (important):** the request described the scope as "Apple (AAPL) only, FY2023–FY2025". The query on the `companies` table returns **three** companies (AAPL, GOOGL, MSFT), each with annual (`period_type='FY'`) income statement and balance sheet rows for FY2023, FY2024 and FY2025 [E114]. Because more than one company is present, the comparison below covers all three and a genuine peer ranking is possible. The database covers FY2023–FY2025 only; FY2023 is the earliest year available, so YoY growth for FY2023 cannot be computed (no FY2022 row) and is not shown.

Period ends differ by company and are shown for traceability — AAPL FY2025 ends 2025-09-27, MSFT FY2025 ends 2025-06-30, GOOGL FY2025 ends 2025-12-31 [E118]. Comparison is by each company's own fiscal-year label, not by calendar period.

## Cross-company comparison (each company's latest fiscal year)

| Company | Latest fiscal year | Revenue (USD bn) | Revenue growth (%) | Net income (USD bn) | Net margin (%) | Operating margin (%) | Gross margin (%) | Total assets (USD bn) | Stockholders' equity (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| Apple (AAPL) | 2025 | 416.2 | 6.4 | 112.0 | 26.9 | 32.0 | 46.9 | 359.2 | 73.7 | [E118] |
| Alphabet (GOOGL) | 2025 | 402.8 | 15.1 | 132.2 | 32.8 | 32.0 | 59.7 | 595.3 | 415.3 | [E118] |
| Microsoft (MSFT) | 2025 | 281.7 | 14.9 | 101.8 | 36.1 | 45.6 | 68.8 | 619.0 | 343.5 | [E118] |

### Supporting detail from the same query [E118]

| Company | Latest FY | YoY revenue increase (USD bn) | Total debt (USD bn) | Total debt / equity | Current ratio |
|---|---|---|---|---|---|
| AAPL | 2025 | 25.1 | 90.7 | 1.23 | 0.89 |
| GOOGL | 2025 | 52.8 | 49.1 | 0.12 | 2.01 |
| MSFT | 2025 | 36.6 | 43.2 | 0.13 | 1.35 |

## Rankings (latest fiscal year)

| Ranking | Company | Value | Unit | Evidence |
|---|---|---|---|---|
| Largest by revenue | AAPL | 416.2 | USD bn revenue | [E120] |
| Fastest-growing (YoY revenue growth) | GOOGL | 15.1 | percent | [E120] |
| Largest revenue increase in dollars | GOOGL | 52.8 | USD bn | [E120] |
| Highest net margin | MSFT | 36.1 | percent | [E120] |
| Highest operating margin | MSFT | 45.6 | percent | [E120] |
| Smallest by revenue | MSFT | 281.7 | USD bn revenue | [E120] |

## Growth over the full available window, FY2023 → FY2025

| Company | First FY | Last FY | Revenue FY2023 (USD bn) | Revenue FY2025 (USD bn) | Growth FY2023–FY2025 (%) | Evidence |
|---|---|---|---|---|---|---|
| AAPL | 2023 | 2025 | 383.3 | 416.2 | 8.6 | [E119] |
| GOOGL | 2023 | 2025 | 307.4 | 402.8 | 31.0 | [E119] |
| MSFT | 2023 | 2025 | 211.9 | 281.7 | 32.9 | [E119] |

## Tie check on operating margin

AAPL and GOOGL both display 32.0% operating margin at one decimal [E118]. On unrounded values MSFT 45.622 > GOOGL 32.0326 > AAPL 31.9708 [E121], so GOOGL ranks above AAPL. The ranking in the table above is by unrounded value; display rounding creates the apparent tie.

## Formulas (as executed in SQL)

- Revenue growth (%) = 100 × (revenue − revenue of the year before) / revenue of the year before, with revenue of the year before taken from `LAG(revenue) OVER (PARTITION BY company_ticker ORDER BY fiscal_year)` [E118].
- Revenue increase (USD bn) = (revenue − revenue of the year before) / 1e9 [E118].
- Net margin (%) = 100 × net_income / revenue [E118].
- Operating margin (%) = 100 × operating_income / revenue [E118].
- Gross margin (%) = 100 × gross profit / revenue, where gross profit = `COALESCE(gross_profit, revenue − cost_of_revenue)`; for GOOGL the database stores `gross_profit` as NULL, so the derived value revenue − cost_of_revenue was used [E115] [E118].
- Total debt to equity = total_debt / stockholders_equity [E118].
- Current ratio = total_current_assets / total_current_liabilities [E118].
- Growth FY2023–FY2025 (%) = 100 × (FY2025 revenue − FY2023 revenue) / FY2023 revenue [E119].
- All monetary values divided by 1e9 and rounded to 1 decimal; percentages to 1 decimal; ratios to 2 decimals.

## Data caveats and items not obtainable

1. **GOOGL gross profit is NULL in the database for FY2023, FY2024 and FY2025** [E115]. GOOGL's gross margin of 59.7% [E118] is therefore a derived figure: 100 × (revenue − cost_of_revenue) / revenue, using reported `cost_of_revenue` (GOOGL FY2025: revenue 402,836,000,000; cost_of_revenue 162,535,000,000) [E115]. It is not a reported gross profit line.
2. **FY2023 YoY growth is n/a** for all three companies: FY2022 rows are not in the database, so no prior-year base exists.
3. **Fiscal years are not calendar-aligned** — MSFT FY2025 ends June 2025, AAPL FY2025 ends September 2025, GOOGL FY2025 ends December 2025 [E118]. Differences in growth and margins partly reflect different 12-month windows.
4. **Coverage cannot be extended beyond FY2023–FY2025** from this database; no forecast or estimate is made.
5. Segment/geographic detail was not part of this request and is not included here.

## Findings (data only, no forecast, no investment view)

- **Largest by revenue:** Apple at 416.2 USD bn in FY2025 [E118], ahead of Alphabet at 402.8 USD bn [E118] and Microsoft at 281.7 USD bn [E118]; Apple is the largest by a margin of 13.4 USD bn over Alphabet and Microsoft is the smallest of the three [E120].
- **Fastest-growing:** Alphabet at 15.1% YoY [E120], narrowly ahead of Microsoft at 14.9% [E120]; Apple grew 6.4% [E118].
- **Largest dollar increase in revenue:** Alphabet added 52.8 USD bn [E120], versus 36.6 USD bn for Microsoft and 25.1 USD bn for Apple [E118] — Alphabet added more dollars than Apple despite Apple having the larger revenue base.
- **Most profitable:** Microsoft on both margins — net margin 36.1% [E120] and operating margin 45.6% [E120]; Alphabet had the highest net margin after Microsoft at 32.8% [E118], and Alphabet's 32.0% operating margin ties Apple's 32.0% on display but ranks above it unrounded (32.0326 vs 31.9708) [E121].
- **Balance sheet:** Microsoft carries the largest asset base at 619.0 USD bn [E118] with equity of 343.5 USD bn [E118], while Alphabet's equity is 415.3 USD bn [E118] and Apple's 73.7 USD bn [E118]. Apple is the only one of the three with total debt above equity (debt/equity 1.23 [E118]) and the only one with a current ratio below 1 (0.89 [E118]).
