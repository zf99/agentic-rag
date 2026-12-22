# Microsoft (MSFT) — Financial tables FY2019–FY2026

All figures from the financial-statement SQL database, in USD billions unless stated. Rounding done in SQL (money 1 dp, % 1 dp, ratios 2 dp, EPS 2 dp). Evidence id = the id of the query result each row came from.

Data provenance note: income statements FY2019–FY2020, cash flows FY2019–FY2020 and balance sheets FY2019–FY2021 come from XBRL data only (value_provenance.pdf_check = 'xbrl-only'); no 10-K in the corpus prints them. From FY2021 (balance sheet) / FY2021 (income statement, cash flow) onward values are printed in the 10-Ks of the corpus.

Short-term investments: not a field in this database (only cash and cash equivalents is stored), so n/a. The "Total debt" column is long-term debt including the current portion at carrying value; commercial paper is tracked separately in short_term_debt and is reported only for FY2023–FY2025 in the corpus (NULL for FY2020–FY2022 and FY2026 — not reported, not zero).

## 1. Revenue and growth (USD bn, except EPS in USD)

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2019 | 125.8 | n/a | 43.0 | 39.2 | n/a | 5.06 | [E069] |
| FY2020 | 143.0 | 13.6 | 53.0 | 44.3 | 12.8 | 5.76 | [E069] |
| FY2021 | 168.1 | 17.5 | 69.9 | 61.3 | 38.4 | 8.05 | [E069] |
| FY2022 | 198.3 | 18.0 | 83.4 | 72.7 | 18.7 | 9.65 | [E069] |
| FY2023 | 211.9 | 6.9 | 88.5 | 72.4 | -0.5 | 9.68 | [E069] |
| FY2024 | 245.1 | 15.7 | 109.4 | 88.1 | 21.8 | 11.8 | [E069] |
| FY2025 | 281.7 | 14.9 | 128.5 | 101.8 | 15.5 | 13.64 | [E069] |
| FY2026 | 331.8 | 17.8 | 155.2 | 133.7 | 31.3 | 17.95 | [E069] |

- Revenue growth = 100 × (revenue − revenue of the year before) / revenue of the year before. FY2019 is n/a: no prior year in the database.
- Net income growth = 100 × (net income − net income of the year before) / net income of the year before. FY2019 is n/a: no prior year in the database.
- Diluted EPS as returned by SQL at 2 dp (FY2024 shows 11.8, i.e. the stored value rounded to 11.80).

## 2. Revenue by segment — CURRENT composition (USD bn; announced August 2024)

| Segment | FY2025 (USD bn) | FY2026 (USD bn) | Growth (%) | Share of FY2026 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Intelligent Cloud | 106.3 | 137.8 | 29.7 | 41.5 | [E071] |
| More Personal Computing | 54.6 | 54.1 | -1.1 | 16.3 | [E071] |
| Productivity and Business Processes | 120.8 | 140.0 | 15.9 | 42.2 | [E071] |

- Growth = 100 × (FY2026 segment revenue − FY2025 segment revenue) / FY2025 segment revenue.
- Share = 100 × FY2026 segment revenue / total segment revenue FY2026 (total = 331.8, equal to consolidated revenue).
- Source: segment_revenue only (current composition; FY2023 is the recast figure from the FY2025 10-K, FY2024 onward from the FY2026 10-K). Segment sum reconciles to consolidated revenue for FY2023–FY2026 [E116].

## 3. Revenue by region (USD bn)

| Region | FY2025 (USD bn) | FY2026 (USD bn) | Growth (%) | Share of FY2026 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Other countries | 137.2 | 161.0 | 17.4 | 48.5 | [E070] |
| United States | 144.5 | 170.8 | 18.2 | 51.5 | [E070] |

- Growth = 100 × (FY2026 region revenue − FY2025 region revenue) / FY2025 region revenue.
- Share = 100 × FY2026 region revenue / total regional revenue FY2026 (total = 331.8, equal to consolidated revenue).
- Regional sum reconciles to consolidated revenue for FY2021–FY2026 [E116].

## 4. Segment revenue history — CURRENT composition (USD bn)

| Segment | FY2023 | FY2024 | FY2025 | FY2026 | Evidence |
|---|---|---|---|---|---|
| Intelligent Cloud | 72.9 | 87.5 | 106.3 | 137.8 | [E071] |
| More Personal Computing | 44.8 | 50.8 | 54.6 | 54.1 | [E071] |
| Productivity and Business Processes | 94.2 | 106.8 | 120.8 | 140.0 | [E071] |

- Figures as reported on the current segment composition (segment_revenue). Segment totals: FY2023 211.9, FY2024 245.1, FY2025 281.7, FY2026 331.8 — each equal to consolidated revenue [E116].

## 5. Regional revenue history (USD bn)

| Region | FY2021 | FY2022 | FY2023 | FY2024 | FY2025 | FY2026 | Evidence |
|---|---|---|---|---|---|---|---|
| Other countries | 84.1 | 98.1 | 105.2 | 120.4 | 137.2 | 161.0 | [E070] |
| United States | 84.0 | 100.2 | 106.7 | 124.7 | 144.5 | 170.8 | [E070] |

- Figures from geographic_revenue. Regional totals: FY2021 168.1, FY2022 198.3, FY2023 211.9, FY2024 245.1, FY2025 281.7, FY2026 331.8 — each equal to consolidated revenue [E116].

## 6. Segment revenue before the August 2024 change (USD bn) — OLD composition, FY2021–FY2024

**Not comparable with Tables 2 and 4.** Same segment names, different contents (segment_revenue_prior_basis: composition of the FY2023 and FY2024 10-Ks, before the changes Microsoft announced in August 2024). Never put these figures into a trend or growth rate with the current-composition figures.

| Segment | FY2021 | FY2022 | FY2023 | FY2024 | Evidence |
|---|---|---|---|---|---|
| Intelligent Cloud | 59.7 | 75.0 | 87.9 | 105.4 | [E133] |
| More Personal Computing | 54.4 | 59.9 | 54.7 | 62.0 | [E133] |
| Productivity and Business Processes | 53.9 | 63.4 | 69.3 | 77.7 | [E133] |

- Figures from segment_revenue_prior_basis. Old-basis segment totals: FY2021 168.1, FY2022 198.3, FY2023 211.9, FY2024 245.1 — each equal to consolidated revenue [E134].
- For example, FY2024 Intelligent Cloud is 105.4 on the old basis [E133] versus 87.5 on the current basis [E071]; the difference is composition, not comparability.

## 7. Profitability (%) — ratios computed in SQL on the income statement of Table 1

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2019 | 65.9 | 34.1 | 31.2 | 13.4 | [E069] |
| FY2020 | 67.8 | 37.0 | 31.0 | 13.5 | [E069] |
| FY2021 | 68.9 | 41.6 | 36.5 | 12.3 | [E069] |
| FY2022 | 68.4 | 42.1 | 36.7 | 12.4 | [E069] |
| FY2023 | 68.9 | 41.8 | 34.1 | 12.8 | [E069] |
| FY2024 | 69.8 | 44.6 | 36.0 | 12.0 | [E069] |
| FY2025 | 68.8 | 45.6 | 36.1 | 11.5 | [E069] |
| FY2026 | 67.9 | 46.8 | 40.3 | 10.7 | [E069] |

- Gross margin = 100 × gross profit / revenue.
- Operating margin = 100 × operating income / revenue.
- Net margin = 100 × net income / revenue.
- R&D as % of revenue = 100 × research and development / revenue.
- Underlying dollar lines (revenue, operating income, net income) are in Table 1 [E069].

## 8. Balance sheet (USD bn, except ratios)

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 11.4 | 286.6 | 184.2 | 102.3 | 72.2 | 2.53 | 0.71 | [E066] |
| FY2020 | 13.6 | 301.3 | 183.0 | 118.3 | 63.3 | 2.52 | 0.54 | [E066] |
| FY2021 | 14.2 | 333.8 | 191.8 | 142.0 | 58.1 | 2.08 | 0.41 | [E066] |
| FY2022 | 13.9 | 364.8 | 198.3 | 166.5 | 49.8 | 1.78 | 0.3 | [E066] |
| FY2023 | 34.7 | 412.0 | 205.8 | 206.2 | 47.2 | 1.77 | 0.23 | [E066] |
| FY2024 | 18.3 | 512.2 | 243.7 | 268.5 | 44.9 | 1.27 | 0.17 | [E066] |
| FY2025 | 30.2 | 619.0 | 275.5 | 343.5 | 43.2 | 1.35 | 0.13 | [E066] |
| FY2026 | 20.9 | 758.4 | 316.0 | 442.4 | 40.3 | 1.23 | 0.09 | [E066] |

- Current ratio = total current assets / total current liabilities.
- Debt to equity = total debt / stockholders' equity.
- Short-term investments: n/a — not a field in the database. Total debt = long-term debt including current portion at carrying value; commercial paper (short_term_debt) is separate and reported only for FY2023–FY2025 [E072], [E115].
- Balance sheets FY2019–FY2021 come from XBRL data, not printed in any 10-K of the corpus.

## 9. Cash flow and capital expenditure (USD bn, except percentages)

| Fiscal year | Operating cash flow (USD bn) | Capital expenditures (USD bn) | Free cash flow (USD bn) | CapEx as % of revenue | FCF margin (%) | Share repurchases (USD bn) | Dividends paid (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 52.2 | 13.9 | 38.3 | 11.1 | 30.4 | 19.5 | 13.8 | [E068] |
| FY2020 | 60.7 | 15.4 | 45.2 | 10.8 | 31.6 | 23.0 | 15.1 | [E068] |
| FY2021 | 76.7 | 20.6 | 56.1 | 12.3 | 33.4 | 27.4 | 16.5 | [E068] |
| FY2022 | 89.0 | 23.9 | 65.1 | 12.0 | 32.9 | 32.7 | 18.1 | [E068] |
| FY2023 | 87.6 | 28.1 | 59.5 | 13.3 | 28.1 | 22.2 | 19.8 | [E068] |
| FY2024 | 118.5 | 44.5 | 74.1 | 18.1 | 30.2 | 17.3 | 21.8 | [E068] |
| FY2025 | 136.2 | 64.6 | 71.6 | 22.9 | 25.4 | 18.4 | 24.1 | [E068] |
| FY2026 | 182.9 | 115.9 | 67.0 | 34.9 | 20.2 | 22.3 | 26.4 | [E068] |

- Capital expenditures = additions to property and equipment (cash paid, stored positive).
- Free cash flow = operating cash flow − capital expenditures.
- CapEx as % of revenue = 100 × capital expenditures / revenue.
- FCF margin = 100 × free cash flow / revenue.
- Share repurchases and dividends paid are cash paid, stored positive (common stock repurchased; common stock cash dividends paid).
- Cash flows FY2019–FY2020 come from XBRL data, not printed in any 10-K of the corpus.

## Reconciliation checks

- Segment revenue (current composition) sum = consolidated revenue: FY2023 211.9, FY2024 245.1, FY2025 281.7, FY2026 331.8 [E116].
- Regional revenue sum = consolidated revenue: FY2021 168.1, FY2022 198.3, FY2023 211.9, FY2024 245.1, FY2025 281.7, FY2026 331.8 [E116].
- Pre-August 2024 segment sum = consolidated revenue: FY2021 168.1, FY2022 198.3, FY2023 211.9, FY2024 245.1 [E134].
