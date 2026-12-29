# Apple (AAPL) — financial tables (source: local SQLite database)

## Revenue and growth
| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2023 | 383.3 | n/a | 114.3 | 97.0 | n/a | 6.13 | [E033] |
| FY2024 | 391.0 | 2.0 | 123.2 | 93.7 | -3.4 | 6.08 | [E033] |
| FY2025 | 416.2 | 6.4 | 133.1 | 112.0 | 19.5 | 7.46 | [E033] |

- Revenue growth = 100 x (revenue - revenue of the year before) / revenue of the year before; n/a for FY2023 (first fiscal year in the database).
- Net income growth = 100 x (net income - net income of the year before) / net income of the year before; n/a for FY2023.
- Revenue, operating income and net income = reported amount / 1e9, rounded to 1 decimal; diluted EPS as reported, rounded to 2 decimals.

## Revenue by segment
| Segment | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| iPhone | 201.2 | 209.6 | 4.2 | 50.4 | [E036] |
| Services | 96.2 | 109.2 | 13.5 | 26.2 | [E036] |
| Wearables, Home and Accessories | 37.0 | 35.7 | -3.6 | 8.6 | [E036] |
| Mac | 30.0 | 33.7 | 12.4 | 8.1 | [E036] |
| iPad | 26.7 | 28.0 | 5.0 | 6.7 | [E036] |

- Growth = 100 x (FY2025 revenue - FY2024 revenue) / FY2024 revenue.
- Share of FY2025 revenue = 100 x FY2025 segment revenue / FY2025 consolidated revenue (416.2 USD bn [E033]).
- Rows ordered by FY2025 revenue, descending.

## Revenue by region
| Region | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Americas | 167.0 | 178.4 | 6.8 | 42.9 | [E032] |
| Europe | 101.3 | 111.0 | 9.6 | 26.7 | [E032] |
| Greater China | 67.0 | 64.4 | -3.8 | 15.5 | [E032] |
| Rest of Asia Pacific | 30.7 | 33.7 | 9.9 | 8.1 | [E032] |
| Japan | 25.1 | 28.7 | 14.6 | 6.9 | [E032] |

- Growth = 100 x (FY2025 revenue - FY2024 revenue) / FY2024 revenue.
- Share of FY2025 revenue = 100 x FY2025 region revenue / FY2025 consolidated revenue (416.2 USD bn [E033]).
- Rows ordered by FY2025 revenue, descending. Regions are as named in the database; Americas cannot establish United States revenue.

## Profitability
| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2023 | 44.1 | 29.8 | 25.3 | 7.8 | [E035] |
| FY2024 | 46.2 | 31.5 | 24.0 | 8.0 | [E035] |
| FY2025 | 46.9 | 32.0 | 26.9 | 8.3 | [E035] |

- Gross margin = gross_profit / revenue (Apple reports gross_profit).
- Operating margin = operating_income / revenue.
- Net margin = net_income / revenue.
- R&D as % of revenue = research_and_development / revenue.

## Balance sheet
| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2023 | 30.0 | 352.6 | 290.4 | 62.1 | 105.1 | 0.99 | 1.69 | [E034] |
| FY2024 | 29.9 | 365.0 | 308.0 | 57.0 | 96.7 | 0.87 | 1.70 | [E034] |
| FY2025 | 35.9 | 359.2 | 285.5 | 73.7 | 90.7 | 0.89 | 1.23 | [E034] |

- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity.
- Money amounts = reported amount / 1e9, rounded to 1 decimal; ratios rounded to 2 decimals.
