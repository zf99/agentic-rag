# Microsoft (MSFT) — Financial analysis, FY2019 to FY2026

All figures are computed in SQL from the local financial-statement database. Fiscal year ends 30 June.
Monetary amounts in USD billions (rounded to 1 decimal), percentages to 1 decimal, per-share amounts to 2 decimals.
Evidence ids refer to the logged SQL results.

## 1. Revenue and growth

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2019 | 125.8 | n/a | 43.0 | 39.2 | n/a | 5.06 | [E048] |
| FY2020 | 143.0 | 13.6 | 53.0 | 44.3 | 12.8 | 5.76 | [E048] |
| FY2021 | 168.1 | 17.5 | 69.9 | 61.3 | 38.4 | 8.05 | [E048] |
| FY2022 | 198.3 | 18.0 | 83.4 | 72.7 | 18.7 | 9.65 | [E048] |
| FY2023 | 211.9 | 6.9 | 88.5 | 72.4 | -0.5 | 9.68 | [E048] |
| FY2024 | 245.1 | 15.7 | 109.4 | 88.1 | 21.8 | 11.80 | [E048] |
| FY2025 | 281.7 | 14.9 | 128.5 | 101.8 | 15.5 | 13.64 | [E048] |
| FY2026 | 331.8 | 17.8 | 155.2 | 133.7 | 31.3 | 17.95 | [E048] |

- Revenue growth = 100 x (revenue - revenue of the year before) / revenue of the year before; n/a for FY2019, the first fiscal year in the database.
- Net income growth = 100 x (net income - net income of the year before) / net income of the year before; n/a for FY2019.
- Income statement values for FY2019 and FY2020 come from XBRL data only; no supplied 10-K prints them [E304].

## 2. Revenue by segment — current composition (FY2023-FY2026)

FY2025 against FY2026, one row per segment as named in the database.

| Segment | FY2025 (USD bn) | FY2026 (USD bn) | Growth (%) | Share of FY2026 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Productivity and Business Processes | 120.8 | 140.0 | 15.9 | 42.2 | [E062] |
| Intelligent Cloud | 106.3 | 137.8 | 29.7 | 41.5 | [E062] |
| More Personal Computing | 54.6 | 54.1 | -1.1 | 16.3 | [E062] |

- Growth = 100 x (FY2026 revenue - FY2025 revenue) / FY2025 revenue.
- Share of FY2026 revenue = 100 x segment revenue / total segment revenue of FY2026.
- Segment totals reconcile to consolidated revenue exactly in every year: FY2023 211.9, FY2024 245.1, FY2025 281.7, FY2026 331.8 USD bn [E283].
- This table uses `segment_revenue` only (current composition, FY2023 onward).

## 3. Revenue by region (FY2021-FY2026)

| Region | FY2025 (USD bn) | FY2026 (USD bn) | Growth (%) | Share of FY2026 revenue (%) | Evidence |
|---|---|---|---|---|---|
| United States | 144.5 | 170.8 | 18.2 | 51.5 | [E063] |
| Other countries | 137.2 | 161.0 | 17.4 | 48.5 | [E063] |

- Growth = 100 x (FY2026 revenue - FY2025 revenue) / FY2025 revenue.
- Share of FY2026 revenue = 100 x region revenue / total regional revenue of FY2026 (331.8 USD bn) [E063].
- Microsoft reports two geographic areas only: United States and Other countries.

## 4. Segment revenue history (USD bn, current composition)

| Segment | FY2023 | FY2024 | FY2024 growth (%) | FY2025 | FY2025 growth (%) | FY2026 | FY2026 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| Intelligent Cloud | 72.9 | 87.5 | 19.9 | 106.3 | 21.5 | 137.8 | 29.7 | [E062] |
| Productivity and Business Processes | 94.2 | 106.8 | 13.5 | 120.8 | 13.1 | 140.0 | 15.9 | [E062] |
| More Personal Computing | 44.8 | 50.8 | 13.4 | 54.6 | 7.5 | 54.1 | -1.1 | [E062] |

- Segment growth = 100 x (segment revenue - segment revenue of the year before) / segment revenue of the year before. FY2023 growth is n/a: the current composition starts in FY2023, so no earlier year exists in `segment_revenue`.
- This history is built from `segment_revenue` only and is NOT comparable with table 6.

## 5. Regional revenue history (USD bn, FY2021-FY2026)

| Region | FY2021 | FY2022 | FY2022 growth (%) | FY2023 | FY2023 growth (%) | FY2024 | FY2024 growth (%) | FY2025 | FY2025 growth (%) | FY2026 | FY2026 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| United States | 84.0 | 100.2 | 19.4 | 106.7 | 6.5 | 124.7 | 16.8 | 144.5 | 15.9 | 170.8 | 18.2 | [E234] |
| Other countries | 84.1 | 98.1 | 16.5 | 105.2 | 7.3 | 120.4 | 14.5 | 137.2 | 13.9 | 161.0 | 17.4 | [E234] |

- Regional growth = 100 x (region revenue - region revenue of the year before) / region revenue of the year before.

## 6. Segment revenue before the August 2024 change (USD bn, FY2021-FY2024)

**NOT COMPARABLE.** This table is built from `segment_revenue_prior_basis`, Microsoft's segment composition as reported before the changes announced in August 2024. The segment names are identical to those in tables 2 and 4 but the contents are different, so these figures must never be put into one row, one trend or one growth rate with the current-composition tables.

| Segment | FY2021 | FY2022 | FY2022 growth (%) | FY2023 | FY2023 growth (%) | FY2024 | FY2024 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| Intelligent Cloud | 59.7 | 75.0 | 25.6 | 87.9 | 17.2 | 105.4 | 19.9 | [E236] |
| Productivity and Business Processes | 53.9 | 63.4 | 17.6 | 69.3 | 9.3 | 77.7 | 12.1 | [E236] |
| More Personal Computing | 54.4 | 59.9 | 10.1 | 54.7 | -8.7 | 62.0 | 13.3 | [E236] |

- Segment growth = 100 x (segment revenue - segment revenue of the year before) / segment revenue of the year before.
- Basis note from the database: segment composition of the FY2023 and FY2024 10-Ks, the last two before the changes Microsoft announced in August 2024 (FY2021 as printed in the FY2023 10-K; FY2022-FY2024 as printed in the FY2024 10-K) [E235].
- Example of non-comparability: FY2023 Intelligent Cloud is 72.9 USD bn on the current composition [E062] but 87.9 USD bn on the prior composition [E236]. The two differ because the segments were redefined, not because revenue changed.

## 7. Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Net income (USD bn) | Evidence |
|---|---|---|---|---|---|---|
| FY2019 | 65.9 | 34.1 | 31.2 | 13.4 | 39.2 | [E050] / [E048] |
| FY2020 | 67.8 | 37.0 | 31.0 | 13.5 | 44.3 | [E050] / [E048] |
| FY2021 | 68.9 | 41.6 | 36.5 | 12.3 | 61.3 | [E050] / [E048] |
| FY2022 | 68.4 | 42.1 | 36.7 | 12.4 | 72.7 | [E050] / [E048] |
| FY2023 | 68.9 | 41.8 | 34.1 | 12.8 | 72.4 | [E050] / [E048] |
| FY2024 | 69.8 | 44.6 | 36.0 | 12.0 | 88.1 | [E050] / [E048] |
| FY2025 | 68.8 | 45.6 | 36.1 | 11.5 | 101.8 | [E050] / [E048] |
| FY2026 | 67.9 | 46.8 | 40.3 | 10.7 | 133.7 | [E050] / [E048] |

- Gross margin = gross_profit / revenue. Microsoft reports gross_profit directly, so no estimate is used.
- Operating margin = operating_income / revenue. Net margin = net_income / revenue.
- R&D as % of revenue = research_and_development / revenue.
- Income statement values for FY2019 and FY2020 come from XBRL data only [E304].

## 8. Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 11.4 | 286.6 | 184.2 | 102.3 | 72.2 | 2.53 | 0.71 | [E047] |
| FY2020 | 13.6 | 301.3 | 183.0 | 118.3 | 63.3 | 2.52 | 0.54 | [E047] |
| FY2021 | 14.2 | 333.8 | 191.8 | 142.0 | 58.1 | 2.08 | 0.41 | [E047] |
| FY2022 | 13.9 | 364.8 | 198.3 | 166.5 | 49.8 | 1.78 | 0.30 | [E047] |
| FY2023 | 34.7 | 412.0 | 205.8 | 206.2 | 47.2 | 1.77 | 0.23 | [E047] |
| FY2024 | 18.3 | 512.2 | 243.7 | 268.5 | 44.9 | 1.27 | 0.17 | [E047] |
| FY2025 | 30.2 | 619.0 | 275.5 | 343.5 | 43.2 | 1.35 | 0.13 | [E047] |
| FY2026 | 20.9 | 758.4 | 316.0 | 442.4 | 40.3 | 1.23 | 0.09 | [E047] |

- The database holds "cash and cash equivalents" only (no separate short-term investments line), so that is the cash figure shown.
- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity. Total debt is a carrying value for Microsoft.
- Balance sheet values for FY2019-FY2021 come from XBRL data only and are not printed in any supplied 10-K [E304].

## 9. Cash flow and capital expenditure

| Fiscal year | Operating cash flow (USD bn) | Capital expenditures (USD bn) | Free cash flow (USD bn) | CapEx as % of revenue | FCF margin (%) | Share repurchases (USD bn) | Dividends paid (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 52.2 | 13.9 | 38.3 | 11.1 | 30.4 | 19.5 | 13.8 | [E049] |
| FY2020 | 60.7 | 15.4 | 45.2 | 10.8 | 31.6 | 23.0 | 15.1 | [E049] |
| FY2021 | 76.7 | 20.6 | 56.1 | 12.3 | 33.4 | 27.4 | 16.5 | [E049] |
| FY2022 | 89.0 | 23.9 | 65.1 | 12.0 | 32.9 | 32.7 | 18.1 | [E049] |
| FY2023 | 87.6 | 28.1 | 59.5 | 13.3 | 28.1 | 22.2 | 19.8 | [E049] |
| FY2024 | 118.5 | 44.5 | 74.1 | 18.1 | 30.2 | 17.3 | 21.8 | [E049] |
| FY2025 | 136.2 | 64.6 | 71.6 | 22.9 | 25.4 | 18.4 | 24.1 | [E049] |
| FY2026 | 182.9 | 115.9 | 67.0 | 34.9 | 20.2 | 22.3 | 26.4 | [E049] |

- Free cash flow = operating_cash_flow - capital_expenditures (view `free_cash_flow`).
- CapEx as % of revenue = capital_expenditures / revenue; FCF margin = free cash flow / revenue.
- Share repurchases and dividends paid are cash paid, stored positive.
- Cash flow values for FY2019 and FY2020 come from XBRL data only [E304].

## 10. Main year-over-year movers, FY2024 to FY2026

| Item | FY2024 | FY2025 | FY2026 | FY2025 change | FY2026 change | Evidence |
|---|---|---|---|---|---|---|
| Revenue (USD bn) | 245.1 | 281.7 | 331.8 | +36.6 / +14.9% | +50.1 / +17.8% | [E237] |
| Operating income (USD bn) | 109.4 | 128.5 | 155.2 | +19.1 / +17.4% | +26.7 / +20.8% | [E237] |
| Net income (USD bn) | 88.1 | 101.8 | 133.7 | +13.7 / +15.5% | +31.9 / +31.3% | [E237] |
| R&D (USD bn) | 29.5 | 32.5 | 35.6 | +3.0 / +10.1% | +3.1 / +9.5% | [E237] |
| Operating cash flow (USD bn) | 118.5 | 136.2 | 182.9 | +17.6 | +46.8 | [E237] |
| Capital expenditures (USD bn) | 44.5 | 64.6 | 115.9 | +20.1 / +45.1% | +51.4 / +79.6% | [E237] |
| Free cash flow (USD bn) | 74.1 | 71.6 | 67.0 | -2.5 / -3.3% | -4.6 / -6.5% | [E282] |
| Share repurchases (USD bn) | 17.3 | 18.4 | 22.3 | — | — | [E237] |
| Dividends paid (USD bn) | 21.8 | 24.1 | 26.4 | — | — | [E237] |
| Intelligent Cloud revenue (USD bn) | 87.5 | 106.3 | 137.8 | +18.8 / +21.5% | +31.5 / +29.7% | [E237] / [E062] |
| Productivity and Business Processes revenue (USD bn) | 106.8 | 120.8 | 140.0 | +14.0 / +13.1% | +19.2 / +15.9% | [E062] |
| More Personal Computing revenue (USD bn) | 50.8 | 54.6 | 54.1 | +3.8 / +7.5% | -0.6 / -1.1% | [E062] |

Contribution to total revenue increase by segment:

| Fiscal year | Segment | Increase (USD bn) | Share of total increase (%) | Evidence |
|---|---|---|---|---|
| FY2025 | Intelligent Cloud | 18.8 | 51.4 | [E303] |
| FY2025 | Productivity and Business Processes | 14.0 | 38.2 | [E303] |
| FY2025 | More Personal Computing | 3.8 | 10.4 | [E303] |
| FY2026 | Intelligent Cloud | 31.5 | 62.9 | [E303] |
| FY2026 | Productivity and Business Processes | 19.2 | 38.3 | [E303] |
| FY2026 | More Personal Computing | -0.6 | -1.2 | [E303] |

- Change = this year's value minus the year before; percentage change = 100 x change / value of the year before.
- Share of total increase = 100 x segment increase / sum of all segment increases in that fiscal year.
