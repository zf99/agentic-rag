# Alphabet (GOOGL) — financial tables from SQL (FY2023–FY2025)

Units: USD billions unless stated, rounded in SQL to 1 decimal (money), 1 decimal (percentages), 2 decimals (ratios, per-share).

## Revenue and growth

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2023 | 307.4 | n/a | 84.3 | 73.8 | n/a | 5.80 | [E037] |
| FY2024 | 350.0 | 13.9 | 112.4 | 100.1 | 35.7 | 8.04 | [E037] |
| FY2025 | 402.8 | 15.1 | 129.0 | 132.2 | 32.0 | 10.81 | [E037] |

- Revenue growth = 100 x (revenue - revenue of the year before) / revenue of the year before; n/a for FY2023, the first fiscal year in the database.
- Net income growth = 100 x (net income - net income of the year before) / net income of the year before; n/a for FY2023.
- Operating income, net income and diluted EPS are as reported; Diluted EPS = eps_diluted as reported in the database, rounded to 2 decimals.

## Revenue by segment

| Segment | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Google Services | 304.9 | 342.7 | 12.4 | 85.1 | [E036] |
| Google Cloud | 43.2 | 58.7 | 35.8 | 14.6 | [E036] |
| Other Bets | 1.6 | 1.5 | -6.7 | 0.4 | [E036] |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | [E036] |

- Growth = 100 x (FY2025 segment revenue - FY2024 segment revenue) / FY2024 segment revenue.
- Share of FY2025 revenue = 100 x FY2025 segment revenue / consolidated revenue of FY2025 (402.8 USD bn, [E037]).
- "Hedging gains (losses)" is a reconciliation item, not a business segment; it is shown so the segment rows reconcile to consolidated revenue.

## Revenue by region

| Region | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| United States | 170.4 | 194.2 | 14.0 | 48.2 | [E040] |
| EMEA | 102.1 | 117.2 | 14.7 | 29.1 | [E040] |
| APAC | 56.8 | 67.7 | 19.1 | 16.8 | [E040] |
| Other Americas | 20.4 | 23.9 | 17.1 | 5.9 | [E040] |
| Hedging gains (losses) — reconciliation item | 0.2 | -0.1 | -160.2 | -0.0 | [E040] |

- Growth = 100 x (FY2025 region revenue - FY2024 region revenue) / FY2024 region revenue.
- Share of FY2025 revenue = 100 x FY2025 region revenue / consolidated revenue of FY2025 (402.8 USD bn, [E037]).
- "Hedging gains (losses)" is a reconciliation item, not a geographic area; segment rows and region rows must not be added together.

## Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2023 | 56.6 | 27.4 | 24.0 | 14.8 | [E039] |
| FY2024 | 58.2 | 32.1 | 28.6 | 14.1 | [E039] |
| FY2025 | 59.7 | 32.0 | 32.8 | 15.2 | [E039] |

- Gross margin = (revenue - cost_of_revenue) / revenue, because Alphabet does not report gross_profit (gross_profit is NULL for all three fiscal years in the database).
- Operating margin = operating_income / revenue.
- Net margin = net_income / revenue.
- R&D as % of revenue = research_and_development / revenue.

## Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2023 | 24.0 | 402.4 | 119.0 | 283.4 | 13.0 | 2.10 | 0.05 | [E038] |
| FY2024 | 23.5 | 450.3 | 125.2 | 325.1 | 12.0 | 1.84 | 0.04 | [E038] |
| FY2025 | 30.7 | 595.3 | 180.0 | 415.3 | 49.1 | 2.01 | 0.12 | [E038] |

- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity.

## Query log
- [E036] segment revenue FY2024 vs FY2025
- [E037] revenue, operating income, net income, EPS and growth FY2023–FY2025
- [E038] balance sheet FY2023–FY2025
- [E039] profitability FY2023–FY2025
- [E040] geographic revenue FY2024 vs FY2025
