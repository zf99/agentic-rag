# Alphabet (GOOGL) — financial tables (dataset v1)

All figures from SQL results E028, E037, E038, E025, E027. Money in USD billions (ROUND(x/1e9,1)); percentages and ratios rounded in SQL. Fiscal years end 2023-12-31, 2024-12-31, 2025-12-31 (period_end, E028).

## Revenue and growth

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2023 | 307.4 | n/a | 84.3 | 73.8 | n/a | 5.80 | [E028] |
| FY2024 | 350.0 | 13.9 | 112.4 | 100.1 | 35.7 | 8.04 | [E028] |
| FY2025 | 402.8 | 15.1 | 129.0 | 132.2 | 32.0 | 10.81 | [E028] |

- Revenue growth (%) = 100 x (revenue - revenue of the year before) / revenue of the year before; n/a for FY2023, the first fiscal year in the database.
- Net income growth (%) = 100 x (net income - net income of the year before) / net income of the year before; n/a for FY2023.

## Revenue by segment

| Segment | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Google Services | 304.9 | 342.7 | 12.4 | 85.1 | [E037] |
| Google Cloud | 43.2 | 58.7 | 35.8 | 14.6 | [E037] |
| Other Bets | 1.6 | 1.5 | -6.7 | 0.4 | [E037] |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | [E037] |

- Growth (%) = 100 x (FY2025 - FY2024) / FY2024.
- Share of FY2025 revenue (%) = 100 x segment FY2025 revenue / consolidated FY2025 revenue of 402.8 bn [E028].
- "Hedging gains (losses)" is a reconciliation item, not a business segment; the segment rows plus this item reconcile to consolidated revenue.

## Revenue by region

| Region | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| United States | 170.4 | 194.2 | 14.0 | 48.2 | [E038] |
| EMEA | 102.1 | 117.2 | 14.7 | 29.1 | [E038] |
| APAC | 56.8 | 67.7 | 19.1 | 16.8 | [E038] |
| Other Americas | 20.4 | 23.9 | 17.1 | 5.9 | [E038] |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | [E038] |

- Growth (%) = 100 x (FY2025 - FY2024) / FY2024.
- Share of FY2025 revenue (%) = 100 x region FY2025 revenue / consolidated FY2025 revenue of 402.8 bn [E028].
- "Hedging gains (losses)" is a reconciliation item, not a region; never added to segment totals.

## Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2023 | 56.6 | 27.4 | 24.0 | 14.8 | [E025] |
| FY2024 | 58.2 | 32.1 | 28.6 | 14.1 | [E025] |
| FY2025 | 59.7 | 32.0 | 32.8 | 15.2 | [E025] |

- Gross margin (%) = 100 x (revenue - cost_of_revenue) / revenue. Alphabet does not report gross_profit (gross_profit is NULL in the database), so the alternative definition is used.
- Operating margin (%) = 100 x operating_income / revenue.
- Net margin (%) = 100 x net_income / revenue.
- R&D as % of revenue = 100 x research_and_development / revenue.

## Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2023 | 24.0 | 402.4 | 119.0 | 283.4 | 13.0 | 2.10 | 0.05 | [E027] |
| FY2024 | 23.5 | 450.3 | 125.2 | 325.1 | 12.0 | 1.84 | 0.04 | [E027] |
| FY2025 | 30.7 | 595.3 | 180.0 | 415.3 | 49.1 | 2.01 | 0.12 | [E027] |

- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity.
