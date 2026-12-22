# Alphabet Inc. (GOOGL) — Financial Notes

Fiscal years in scope: FY2023, FY2024, FY2025. All fiscal years end 31 December (period_end 2023-12-31, 2024-12-31, 2025-12-31).
Source: SQL financial database only (annual rows, period_type = 'FY'). Amounts are raw USD in the database and are rescaled to USD billions in SQL with ROUND(x / 1e9, 1).
All growth rates, margins, shares, ratios and differences are computed in SQL. No outside knowledge used. No ratings, no forecasts.

## Data-availability notes (things not obtainable)

- `gross_profit` is NULL in `income_statements` for all three GOOGL fiscal years. Gross profit is therefore derived in SQL as (revenue - cost_of_revenue), and gross margin as 100 x (revenue - cost_of_revenue) / revenue. Derived values: FY2023 174.1 USD bn, FY2024 203.7 USD bn, FY2025 240.3 USD bn [E146].
- Segment and geographic revenue are available for FY2023 as well as FY2024-FY2025, so FY2023->FY2024 changes can be computed for both dimensions.
- GOOGL has a "Hedging gains (losses)" row in BOTH segment_revenue and geographic_revenue. It is a reconciliation item, not a business segment or a region, and is labelled as such below. Segment totals must not be added to geographic totals.
- Both dimensions reconcile exactly to consolidated revenue: segment rows sum - consolidated revenue = 0 USD and geographic rows sum - consolidated revenue = 0 USD in FY2023, FY2024 and FY2025 (4 segment rows, 5 geographic rows each year) [E157].
- Segment names are identical in FY2024 and FY2025 ("Google Services", "Google Cloud", "Other Bets", "Hedging gains (losses)"). No segment-definition change or re-presentation is indicated in the data, so no restatement caveat is required.
- Rounded segment rows do not always add to the rounded consolidated total (FY2024 rows sum to 349.9 USD bn vs consolidated 350.0 USD bn) purely because of one-decimal rounding; the unrounded rows reconcile exactly [E157].

## Table 1 — Revenue and growth

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2023 | 307.4 | n/a | 84.3 | 73.8 | n/a | 5.80 | [E146] |
| FY2024 | 350.0 | 13.9 | 112.4 | 100.1 | 35.7 | 8.04 | [E146] |
| FY2025 | 402.8 | 15.1 | 129.0 | 132.2 | 32.0 | 10.81 | [E146] |

FY2023 growth rates are n/a because no FY2022 row exists in the database (first year in scope).

## Table 2 — Revenue by segment

| Segment | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Google Services | 304.9 | 342.7 | 12.4 | 85.1 | [E148] |
| Google Cloud | 43.2 | 58.7 | 35.8 | 14.6 | [E148] |
| Other Bets | 1.6 | 1.5 | -6.7 | 0.4 | [E148] |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | [E148] |

Segment rows reconcile to consolidated revenue: FY2024 350.0 USD bn, FY2025 402.8 USD bn [E157]. Share is calculated on the sum of all rows including the reconciliation item, which equals consolidated revenue [E157].

## Table 3 — Revenue by region

| Region | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| United States | 170.4 | 194.2 | 14.0 | 48.2 | [E149] |
| EMEA | 102.1 | 117.2 | 14.7 | 29.1 | [E149] |
| APAC | 56.8 | 67.7 | 19.1 | 16.8 | [E149] |
| Other Americas | 20.4 | 23.9 | 17.1 | 5.9 | [E149] |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | [E149] |

## Table 4 — Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2023 | 56.6 | 27.4 | 24.0 | 14.8 | [E146] |
| FY2024 | 58.2 | 32.1 | 28.6 | 14.1 | [E146] |
| FY2025 | 59.7 | 32.0 | 32.8 | 15.2 | [E146] |

Gross margin is based on derived gross profit (revenue - cost_of_revenue) because `gross_profit` is NULL in the database [E146].

## Table 5 — Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2023 | 24.0 | 402.4 | 119.0 | 283.4 | 13.0 | 2.10 | 0.05 | [E147] |
| FY2024 | 23.5 | 450.3 | 125.2 | 325.1 | 12.0 | 1.84 | 0.04 | [E147] |
| FY2025 | 30.7 | 595.3 | 180.0 | 415.3 | 49.1 | 2.01 | 0.12 | [E147] |

Total debt is the `total_debt` field as recorded in the database; short-term debt is not itemised in the requested columns.

## Table 6 — Year-over-year changes (income statement, USD bn and %)

| Metric | FY2023 | FY2024 | FY2024 vs FY2023 (USD bn) | FY2024 growth (%) | FY2025 | FY2025 vs FY2024 (USD bn) | FY2025 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| Revenue | 307.4 | 350.0 | 42.6 | 13.9 | 402.8 | 52.8 | 15.1 | [E299] |
| Gross profit (derived) | 174.1 | 203.7 | 29.6 | 17.0 | 240.3 | 36.6 | 18.0 | [E299] |
| Operating income | 84.3 | 112.4 | 28.1 | 33.3 | 129.0 | 16.6 | 14.8 | [E299] |
| Net income | 73.8 | 100.1 | 26.3 | 35.7 | 132.2 | 32.1 | 32.0 | [E299] |
| R&D expense | n/a | n/a | 3.9 | 8.6 | n/a | 11.8 | 23.8 | [E299] |

Margin changes in percentage points (pp): gross margin +1.6 pp in FY2024 and +1.5 pp in FY2025; operating margin +4.7 pp in FY2024 and -0.1 pp in FY2025; net margin +4.6 pp in FY2024 and +4.2 pp in FY2025; R&D as % of revenue -0.7 pp in FY2024 and +1.1 pp in FY2025 [E256].

## Table 6b — Year-over-year changes (segments and regions, USD bn and %)

| Dimension | Item | FY2023 (USD bn) | FY2024 (USD bn) | FY2024 vs FY2023 (USD bn) | FY2024 growth (%) | FY2025 (USD bn) | FY2025 vs FY2024 (USD bn) | FY2025 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Segment | Google Services | 272.5 | 304.9 | 32.4 | 11.9 | 342.7 | 37.8 | 12.4 | [E253] |
| Segment | Google Cloud | 33.1 | 43.2 | 10.1 | 30.6 | 58.7 | 15.5 | 35.8 | [E253] |
| Segment | Other Bets | 1.5 | 1.6 | 0.1 | 7.9 | 1.5 | -0.1 | -6.7 | [E253] |
| Segment | Hedging gains (losses) — reconciliation item | 0.2 | 0.2 | -0.0 | -10.6 | -0.1 | -0.3 | -160.2 | [E253] |
| Region | United States | 146.3 | 170.4 | 24.2 | 16.5 | 194.2 | 23.8 | 14.0 | [E253] |
| Region | EMEA | 91.0 | 102.1 | 11.1 | 12.2 | 117.2 | 15.0 | 14.7 | [E253] |
| Region | APAC | 51.5 | 56.8 | 5.3 | 10.3 | 67.7 | 10.9 | 19.1 | [E253] |
| Region | Other Americas | 18.3 | 20.4 | 2.1 | 11.5 | 23.9 | 3.5 | 17.1 | [E253] |
| Region | Hedging gains (losses) — reconciliation item | 0.2 | 0.2 | -0.0 | -10.6 | -0.1 | -0.3 | -160.2 | [E253] |

FY2023 levels in this table are from [E224]; the FY2023 segment and region values above are reproduced in [E253] as the base of the LAG calculation.

## Table 6c — Year-over-year changes (balance sheet, USD bn and %)

| Metric | FY2024 vs FY2023 (USD bn) | FY2024 growth (%) | FY2025 vs FY2024 (USD bn) | FY2025 growth (%) | Evidence |
|---|---|---|---|---|---|
| Cash and equivalents | -0.6 | -2.4 | 7.2 | 30.9 | [E147] |
| Total assets | 47.9 | 11.9 | 145.0 | 32.2 | [E147] |
| Total liabilities | 6.2 | 5.2 | 54.8 | 43.8 | [E147] |
| Stockholders' equity | 41.7 | 14.7 | 90.2 | 27.7 | [E147] |
| Total debt | -1.0 | -7.7 | 37.1 | 309.0 | [E147] |

## Formulas

- YoY growth (%) = 100 x (value - value of the year before) / value of the year before, using LAG over fiscal_year (NULLIF guards zero denominators).
- Revenue growth (%) = 100 x (revenue - prior-year revenue) / prior-year revenue.
- Net income growth (%) = 100 x (net income - prior-year net income) / prior-year net income.
- Revenue / income change (USD bn) = (value - prior-year value) / 1e9.
- Gross profit (derived, USD bn) = (revenue - cost_of_revenue) / 1e9, because `gross_profit` is NULL in the database.
- Gross margin (%) = 100 x (revenue - cost_of_revenue) / revenue.
- Operating margin (%) = 100 x operating_income / revenue.
- Net margin (%) = 100 x net_income / revenue.
- R&D as % of revenue = 100 x research_and_development / revenue.
- Margin change (pp) = margin in year t minus margin in year t-1, both computed on unrounded values, then rounded to 1 decimal.
- Segment / region growth (%) = 100 x (FY2025 revenue - FY2024 revenue) / FY2024 revenue.
- Share of FY2025 revenue (%) = 100 x segment (or region) FY2025 revenue / sum of all FY2025 rows in that dimension; that sum equals consolidated revenue [E157].
- Current ratio = total_current_assets / total_current_liabilities (x, two decimals).
- Debt to equity = total_debt / stockholders_equity (x, two decimals).

## Evidence index

- E146 — income statement metrics, growth, margins and EPS, FY2023-FY2025.
- E147 — balance sheet levels, ratios and YoY changes, FY2023-FY2025.
- E148 — segment revenue FY2024 vs FY2025, growth and share.
- E149 — geographic revenue FY2024 vs FY2025, growth and share.
- E157 — reconciliation of segment and geographic rows to consolidated revenue (difference = 0 for FY2023-FY2025).
- E224 — FY2023 segment and geographic revenue levels.
- E253 — segment and geographic YoY dollar changes and growth, FY2024 and FY2025.
- E256 — margin percentage-point changes, operating income and R&D growth.
- E299 — income statement YoY dollar changes and growth (revenue, gross profit, operating income, net income, R&D).
