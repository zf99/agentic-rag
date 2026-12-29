# Apple (AAPL) — Financial analysis from the local SQL financial database

Fiscal years FY2019–FY2026. All monetary amounts are USD billions (USD bn) rounded to one decimal; percentages to one decimal; ratios to two decimals. Every growth rate, share, margin and ratio below is computed in SQL; nothing is estimated in prose.

Notes on availability and provenance:
- Income statements FY2019–FY2020, cash flows FY2019–FY2020 and balance sheets FY2019–FY2021 come from XBRL data only and are not printed in any 10-K of the corpus (value_provenance.pdf_check = 'xbrl-only') [E306].
- Segment and regional revenue are available for FY2021–FY2026 only; FY2019–FY2020 segment/region figures are n/a.
- The database carries `cash_and_equivalents` only; it does not hold a separate "cash and marketable securities" line, so the balance sheet shows cash and equivalents.
- Segment revenue sums to consolidated revenue in every year FY2021–FY2026 (difference 0.0 USD bn), and regional revenue does the same [E305].

## Revenue and growth

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2019 | 260.2 | n/a | 63.9 | 55.3 | n/a | 2.97 | [E145] |
| FY2020 | 274.5 | 5.5 | 66.3 | 57.4 | 3.9 | 3.28 | [E145] |
| FY2021 | 365.8 | 33.3 | 108.9 | 94.7 | 64.9 | 5.61 | [E145] |
| FY2022 | 394.3 | 7.8 | 119.4 | 99.8 | 5.4 | 6.11 | [E145] |
| FY2023 | 383.3 | -2.8 | 114.3 | 97.0 | -2.8 | 6.13 | [E145] |
| FY2024 | 391.0 | 2.0 | 123.2 | 93.7 | -3.4 | 6.08 | [E145] |
| FY2025 | 416.2 | 6.4 | 133.1 | 112.0 | 19.5 | 7.46 | [E145] |
| FY2026 | 478.8 | 15.1 | 158.1 | 132.2 | 18.0 | 8.98 | [E145] |

Formulas for derived columns:
- Revenue growth (%) = 100 x (revenue − revenue of the year before) / revenue of the year before. FY2019 is n/a (first fiscal year in the database).
- Net income growth (%) = 100 x (net income − net income of the year before) / net income of the year before. FY2019 is n/a (first fiscal year in the database).

## Revenue by segment

| Segment | FY2025 (USD bn) | FY2026 (USD bn) | Growth (%) | Share of FY2026 revenue (%) | Evidence |
|---|---|---|---|---|---|
| iPhone | 209.6 | 254.1 | 21.2 | 53.1 | [E290] |
| Services | 109.2 | 123.3 | 13.0 | 25.8 | [E290] |
| Mac | 33.7 | 37.9 | 12.5 | 7.9 | [E290] |
| Wearables, Home and Accessories | 35.7 | 35.6 | -0.3 | 7.4 | [E290] |
| iPad | 28.0 | 27.9 | -0.3 | 5.8 | [E290] |

Formulas for derived columns:
- Growth (%) = 100 x (FY2026 segment revenue − FY2025 segment revenue) / FY2025 segment revenue.
- Share of FY2026 revenue (%) = 100 x FY2026 segment revenue / consolidated revenue FY2026.
- The five segments sum to consolidated revenue of 478.8 USD bn in FY2026 (difference 0.0 USD bn) [E305].

## Revenue by region

| Region | FY2025 (USD bn) | FY2026 (USD bn) | Growth (%) | Share of FY2026 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Americas | 178.4 | 198.1 | 11.1 | 41.4 | [E289] |
| Europe | 111.0 | 127.6 | 14.9 | 26.6 | [E289] |
| Greater China | 64.4 | 82.4 | 28.0 | 17.2 | [E289] |
| Rest of Asia Pacific | 33.7 | 39.9 | 18.3 | 8.3 | [E289] |
| Japan | 28.7 | 30.9 | 7.7 | 6.5 | [E289] |

Formulas for derived columns:
- Growth (%) = 100 x (FY2026 regional revenue − FY2025 regional revenue) / FY2025 regional revenue.
- Share of FY2026 revenue (%) = 100 x FY2026 regional revenue / consolidated revenue FY2026.
- The five regions sum to consolidated revenue of 478.8 USD bn in FY2026 (difference 0.0 USD bn) [E305].
- Apple reports "Americas", which cannot be used to establish United States revenue.

## Segment revenue history

| Segment | FY2021 (USD bn) | FY2022 (USD bn) | FY2023 (USD bn) | FY2024 (USD bn) | FY2025 (USD bn) | FY2026 (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|
| iPhone | 192.0 | 205.5 | 200.6 | 201.2 | 209.6 | 254.1 | [E285] |
| Services | 68.4 | 78.1 | 85.2 | 96.2 | 109.2 | 123.3 | [E285] |
| Mac | 35.2 | 40.2 | 29.4 | 30.0 | 33.7 | 37.9 | [E285] |
| Wearables, Home and Accessories | 38.4 | 41.2 | 39.8 | 37.0 | 35.7 | 35.6 | [E285] |
| iPad | 31.9 | 29.3 | 28.3 | 26.7 | 28.0 | 27.9 | [E285] |

No derived columns; figures are as-reported segment revenue. Growth for the latest year is in "Revenue by segment".

## Regional revenue history

| Region | FY2021 (USD bn) | FY2022 (USD bn) | FY2023 (USD bn) | FY2024 (USD bn) | FY2025 (USD bn) | FY2026 (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|
| Americas | 153.3 | 169.7 | 162.6 | 167.0 | 178.4 | 198.1 | [E287] |
| Europe | 89.3 | 95.1 | 94.3 | 101.3 | 111.0 | 127.6 | [E287] |
| Greater China | 68.4 | 74.2 | 72.6 | 67.0 | 64.4 | 82.4 | [E287] |
| Rest of Asia Pacific | 26.4 | 29.4 | 29.6 | 30.7 | 33.7 | 39.9 | [E287] |
| Japan | 28.5 | 26.0 | 24.3 | 25.1 | 28.7 | 30.9 | [E287] |

No derived columns; figures are as-reported regional revenue. Growth for the latest year is in "Revenue by region".

## Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2019 | 37.8 | 24.6 | 21.2 | 6.2 | [E145] |
| FY2020 | 38.2 | 24.1 | 20.9 | 6.8 | [E145] |
| FY2021 | 41.8 | 29.8 | 25.9 | 6.0 | [E145] |
| FY2022 | 43.3 | 30.3 | 25.3 | 6.7 | [E145] |
| FY2023 | 44.1 | 29.8 | 25.3 | 7.8 | [E145] |
| FY2024 | 46.2 | 31.5 | 24.0 | 8.0 | [E145] |
| FY2025 | 46.9 | 32.0 | 26.9 | 8.3 | [E145] |
| FY2026 | 48.8 | 33.0 | 27.6 | 9.6 | [E145] |

Formulas for derived columns:
- Gross margin (%) = gross_profit / revenue (Apple reports gross_profit).
- Operating margin (%) = operating_income / revenue.
- Net margin (%) = net_income / revenue.
- R&D as % of revenue = research_and_development / revenue.
- Net income (USD bn) is reported in the "Revenue and growth" table (FY2026: 132.2 USD bn [E145]).

## Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 48.8 | 338.5 | 248.0 | 90.5 | 102.1 | 1.54 | 1.13 | [E144] |
| FY2020 | 38.0 | 323.9 | 258.5 | 65.3 | 107.4 | 1.36 | 1.64 | [E144] |
| FY2021 | 34.9 | 351.0 | 287.9 | 63.1 | 118.7 | 1.07 | 1.88 | [E144] |
| FY2022 | 23.6 | 352.8 | 302.1 | 50.7 | 110.1 | 0.88 | 2.17 | [E144] |
| FY2023 | 30.0 | 352.6 | 290.4 | 62.1 | 105.1 | 0.99 | 1.69 | [E144] |
| FY2024 | 29.9 | 365.0 | 308.0 | 57.0 | 96.7 | 0.87 | 1.70 | [E144] |
| FY2025 | 35.9 | 359.2 | 285.5 | 73.7 | 90.7 | 0.89 | 1.23 | [E144] |
| FY2026 | 36.3 | 404.5 | 292.5 | 112.1 | 78.1 | 1.02 | 0.70 | [E144] |

Formulas for derived columns:
- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity.
- Cash and equivalents, total assets, total liabilities, stockholders' equity and total debt are as-reported values.

## Cash flow and capital expenditure

| Fiscal year | Operating cash flow (USD bn) | Capital expenditures (USD bn) | Free cash flow (USD bn) | CapEx as % of revenue | FCF margin (%) | Share repurchases (USD bn) | Dividends paid (USD bn) | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2019 | 69.4 | 10.5 | 58.9 | 4.0 | 22.6 | 66.9 | 14.1 | [E286] |
| FY2020 | 80.7 | 7.3 | 73.4 | 2.7 | 26.7 | 72.4 | 14.1 | [E286] |
| FY2021 | 104.0 | 11.1 | 93.0 | 3.0 | 25.4 | 86.0 | 14.5 | [E286] |
| FY2022 | 122.2 | 10.7 | 111.4 | 2.7 | 28.3 | 89.4 | 14.8 | [E286] |
| FY2023 | 110.5 | 11.0 | 99.6 | 2.9 | 26.0 | 77.5 | 15.0 | [E286] |
| FY2024 | 118.3 | 9.4 | 108.8 | 2.4 | 27.8 | 94.9 | 15.2 | [E286] |
| FY2025 | 111.5 | 12.7 | 98.8 | 3.1 | 23.7 | 90.7 | 15.4 | [E286] |
| FY2026 | 145.1 | 9.0 | 136.1 | 1.9 | 28.4 | 86.4 | 15.7 | [E286] |

Formulas for derived columns:
- Free cash flow = operating_cash_flow − capital_expenditures.
- CapEx as % of revenue = capital_expenditures / revenue.
- FCF margin (%) = free cash flow / revenue.
- Share repurchases and dividends paid are cash paid, stored as positive numbers.
- Capital expenditure as a share of revenue in the latest year (FY2026) = 1.9% [E286].

## Year-over-year movers, FY2024–FY2026

| Metric | FY2024 | FY2025 | Change FY2024→FY2025 | FY2026 | Change FY2025→FY2026 | Evidence |
|---|---|---|---|---|---|---|
| Revenue (USD bn) | 391.0 | 416.2 | 25.1 | 478.8 | 62.7 | [E288] |
| Operating income (USD bn) | 123.2 | 133.1 | 9.8 | 158.1 | 25.0 | [E288] |
| Net income (USD bn) | 93.7 | 112.0 | 18.3 | 132.2 | 20.2 | [E288] |
| Diluted EPS (USD) | 6.08 | 7.46 | 1.38 | 8.98 | 1.52 | [E514] |
| Gross margin (%) | 46.2 | 46.9 | 0.7 pt | 48.8 | 1.9 pt | [E514] |
| Operating margin (%) | 31.5 | 32.0 | 0.5 pt | 33.0 | 1.0 pt | [E514] |
| Net margin (%) | 24.0 | 26.9 | 2.9 pt | 27.6 | 0.7 pt | [E514] |
| Operating cash flow (USD bn) | 118.3 | 111.5 | -6.8 | 145.1 | 33.6 | [E288] |
| Capital expenditures (USD bn) | 9.4 | 12.7 | 3.3 | 9.0 | -3.7 | [E288] |
| Free cash flow (USD bn) | 108.8 | 98.8 | -10.0 | 136.1 | 37.3 | [E288] |
| Share repurchases (USD bn) | 94.9 | 90.7 | -4.2 | 86.4 | -4.3 | [E288] |
| Dividends paid (USD bn) | 15.2 | 15.4 | 0.2 | 15.7 | 0.3 | [E288] |
| Total assets (USD bn) | 365.0 | 359.2 | -5.7 | 404.5 | 45.3 | [E517] |
| Stockholders' equity (USD bn) | 57.0 | 73.7 | 16.8 | 112.1 | 38.4 | [E517] |
| Total debt (USD bn) | 96.7 | 90.7 | -6.0 | 78.1 | -12.6 | [E517] |

Formulas for derived columns:
- Change = this year − the year before (USD bn, USD for EPS, percentage points for margins).

### Segment movers (USD bn)

| Segment | FY2024 | FY2025 | Change FY2024→FY2025 | FY2026 | Change FY2025→FY2026 | Evidence |
|---|---|---|---|---|---|---|
| iPhone | 201.2 | 209.6 | 8.4 | 254.1 | 44.5 | [E516] |
| Services | 96.2 | 109.2 | 13.0 | 123.3 | 14.1 | [E516] |
| Mac | 30.0 | 33.7 | 3.7 | 37.9 | 4.2 | [E516] |
| iPad | 26.7 | 28.0 | 1.3 | 27.9 | -0.1 | [E516] |
| Wearables, Home and Accessories | 37.0 | 35.7 | -1.3 | 35.6 | -0.1 | [E516] |

### Regional movers (USD bn)

| Region | FY2024 | FY2025 | Change FY2024→FY2025 | FY2026 | Change FY2025→FY2026 | Evidence |
|---|---|---|---|---|---|---|
| Americas | 167.0 | 178.4 | 11.3 | 198.1 | 19.7 | [E515] |
| Greater China | 67.0 | 64.4 | -2.6 | 82.4 | 18.0 | [E515] |
| Europe | 101.3 | 111.0 | 9.7 | 127.6 | 16.6 | [E515] |
| Rest of Asia Pacific | 30.7 | 33.7 | 3.0 | 39.9 | 6.2 | [E515] |
| Japan | 25.1 | 28.7 | 3.7 | 30.9 | 2.2 | [E515] |

## Machine-readable figure list

Format: value | metric | fiscal year | evidence id

260.2 | Revenue (USD bn) | FY2019 | [E145]
n/a | Revenue growth (%) | FY2019 | [E145]
63.9 | Operating income (USD bn) | FY2019 | [E145]
55.3 | Net income (USD bn) | FY2019 | [E145]
n/a | Net income growth (%) | FY2019 | [E145]
2.97 | Diluted EPS (USD) | FY2019 | [E145]
274.5 | Revenue (USD bn) | FY2020 | [E145]
5.5 | Revenue growth (%) | FY2020 | [E145]
66.3 | Operating income (USD bn) | FY2020 | [E145]
57.4 | Net income (USD bn) | FY2020 | [E145]
3.9 | Net income growth (%) | FY2020 | [E145]
3.28 | Diluted EPS (USD) | FY2020 | [E145]
365.8 | Revenue (USD bn) | FY2021 | [E145]
33.3 | Revenue growth (%) | FY2021 | [E145]
108.9 | Operating income (USD bn) | FY2021 | [E145]
94.7 | Net income (USD bn) | FY2021 | [E145]
64.9 | Net income growth (%) | FY2021 | [E145]
5.61 | Diluted EPS (USD) | FY2021 | [E145]
394.3 | Revenue (USD bn) | FY2022 | [E145]
7.8 | Revenue growth (%) | FY2022 | [E145]
119.4 | Operating income (USD bn) | FY2022 | [E145]
99.8 | Net income (USD bn) | FY2022 | [E145]
5.4 | Net income growth (%) | FY2022 | [E145]
6.11 | Diluted EPS (USD) | FY2022 | [E145]
383.3 | Revenue (USD bn) | FY2023 | [E145]
-2.8 | Revenue growth (%) | FY2023 | [E145]
114.3 | Operating income (USD bn) | FY2023 | [E145]
97.0 | Net income (USD bn) | FY2023 | [E145]
-2.8 | Net income growth (%) | FY2023 | [E145]
6.13 | Diluted EPS (USD) | FY2023 | [E145]
391.0 | Revenue (USD bn) | FY2024 | [E145]
2.0 | Revenue growth (%) | FY2024 | [E145]
123.2 | Operating income (USD bn) | FY2024 | [E145]
93.7 | Net income (USD bn) | FY2024 | [E145]
-3.4 | Net income growth (%) | FY2024 | [E145]
6.08 | Diluted EPS (USD) | FY2024 | [E145]
416.2 | Revenue (USD bn) | FY2025 | [E145]
6.4 | Revenue growth (%) | FY2025 | [E145]
133.1 | Operating income (USD bn) | FY2025 | [E145]
112.0 | Net income (USD bn) | FY2025 | [E145]
19.5 | Net income growth (%) | FY2025 | [E145]
7.46 | Diluted EPS (USD) | FY2025 | [E145]
478.8 | Revenue (USD bn) | FY2026 | [E145]
15.1 | Revenue growth (%) | FY2026 | [E145]
158.1 | Operating income (USD bn) | FY2026 | [E145]
132.2 | Net income (USD bn) | FY2026 | [E145]
18.0 | Net income growth (%) | FY2026 | [E145]
8.98 | Diluted EPS (USD) | FY2026 | [E145]
209.6 | iPhone revenue (USD bn) | FY2025 | [E290]
254.1 | iPhone revenue (USD bn) | FY2026 | [E290]
21.2 | iPhone growth (%) | FY2026 | [E290]
53.1 | iPhone share of FY2026 revenue (%) | FY2026 | [E290]
109.2 | Services revenue (USD bn) | FY2025 | [E290]
123.3 | Services revenue (USD bn) | FY2026 | [E290]
13.0 | Services growth (%) | FY2026 | [E290]
25.8 | Services share of FY2026 revenue (%) | FY2026 | [E290]
33.7 | Mac revenue (USD bn) | FY2025 | [E290]
37.9 | Mac revenue (USD bn) | FY2026 | [E290]
12.5 | Mac growth (%) | FY2026 | [E290]
7.9 | Mac share of FY2026 revenue (%) | FY2026 | [E290]
35.7 | Wearables, Home and Accessories revenue (USD bn) | FY2025 | [E290]
35.6 | Wearables, Home and Accessories revenue (USD bn) | FY2026 | [E290]
-0.3 | Wearables, Home and Accessories growth (%) | FY2026 | [E290]
7.4 | Wearables, Home and Accessories share of FY2026 revenue (%) | FY2026 | [E290]
28.0 | iPad revenue (USD bn) | FY2025 | [E290]
27.9 | iPad revenue (USD bn) | FY2026 | [E290]
-0.3 | iPad growth (%) | FY2026 | [E290]
5.8 | iPad share of FY2026 revenue (%) | FY2026 | [E290]
178.4 | Americas revenue (USD bn) | FY2025 | [E289]
198.1 | Americas revenue (USD bn) | FY2026 | [E289]
11.1 | Americas growth (%) | FY2026 | [E289]
41.4 | Americas share of FY2026 revenue (%) | FY2026 | [E289]
111.0 | Europe revenue (USD bn) | FY2025 | [E289]
127.6 | Europe revenue (USD bn) | FY2026 | [E289]
14.9 | Europe growth (%) | FY2026 | [E289]
26.6 | Europe share of FY2026 revenue (%) | FY2026 | [E289]
64.4 | Greater China revenue (USD bn) | FY2025 | [E289]
82.4 | Greater China revenue (USD bn) | FY2026 | [E289]
28.0 | Greater China growth (%) | FY2026 | [E289]
17.2 | Greater China share of FY2026 revenue (%) | FY2026 | [E289]
33.7 | Rest of Asia Pacific revenue (USD bn) | FY2025 | [E289]
39.9 | Rest of Asia Pacific revenue (USD bn) | FY2026 | [E289]
18.3 | Rest of Asia Pacific growth (%) | FY2026 | [E289]
8.3 | Rest of Asia Pacific share of FY2026 revenue (%) | FY2026 | [E289]
28.7 | Japan revenue (USD bn) | FY2025 | [E289]
30.9 | Japan revenue (USD bn) | FY2026 | [E289]
7.7 | Japan growth (%) | FY2026 | [E289]
6.5 | Japan share of FY2026 revenue (%) | FY2026 | [E289]
192.0 | iPhone revenue (USD bn) | FY2021 | [E285]
205.5 | iPhone revenue (USD bn) | FY2022 | [E285]
200.6 | iPhone revenue (USD bn) | FY2023 | [E285]
201.2 | iPhone revenue (USD bn) | FY2024 | [E285]
209.6 | iPhone revenue (USD bn) | FY2025 | [E285]
254.1 | iPhone revenue (USD bn) | FY2026 | [E285]
68.4 | Services revenue (USD bn) | FY2021 | [E285]
78.1 | Services revenue (USD bn) | FY2022 | [E285]
85.2 | Services revenue (USD bn) | FY2023 | [E285]
96.2 | Services revenue (USD bn) | FY2024 | [E285]
109.2 | Services revenue (USD bn) | FY2025 | [E285]
123.3 | Services revenue (USD bn) | FY2026 | [E285]
35.2 | Mac revenue (USD bn) | FY2021 | [E285]
40.2 | Mac revenue (USD bn) | FY2022 | [E285]
29.4 | Mac revenue (USD bn) | FY2023 | [E285]
30.0 | Mac revenue (USD bn) | FY2024 | [E285]
33.7 | Mac revenue (USD bn) | FY2025 | [E285]
37.9 | Mac revenue (USD bn) | FY2026 | [E285]
38.4 | Wearables, Home and Accessories revenue (USD bn) | FY2021 | [E285]
41.2 | Wearables, Home and Accessories revenue (USD bn) | FY2022 | [E285]
39.8 | Wearables, Home and Accessories revenue (USD bn) | FY2023 | [E285]
37.0 | Wearables, Home and Accessories revenue (USD bn) | FY2024 | [E285]
35.7 | Wearables, Home and Accessories revenue (USD bn) | FY2025 | [E285]
35.6 | Wearables, Home and Accessories revenue (USD bn) | FY2026 | [E285]
31.9 | iPad revenue (USD bn) | FY2021 | [E285]
29.3 | iPad revenue (USD bn) | FY2022 | [E285]
28.3 | iPad revenue (USD bn) | FY2023 | [E285]
26.7 | iPad revenue (USD bn) | FY2024 | [E285]
28.0 | iPad revenue (USD bn) | FY2025 | [E285]
27.9 | iPad revenue (USD bn) | FY2026 | [E285]
153.3 | Americas revenue (USD bn) | FY2021 | [E287]
169.7 | Americas revenue (USD bn) | FY2022 | [E287]
162.6 | Americas revenue (USD bn) | FY2023 | [E287]
167.0 | Americas revenue (USD bn) | FY2024 | [E287]
178.4 | Americas revenue (USD bn) | FY2025 | [E287]
198.1 | Americas revenue (USD bn) | FY2026 | [E287]
89.3 | Europe revenue (USD bn) | FY2021 | [E287]
95.1 | Europe revenue (USD bn) | FY2022 | [E287]
94.3 | Europe revenue (USD bn) | FY2023 | [E287]
101.3 | Europe revenue (USD bn) | FY2024 | [E287]
111.0 | Europe revenue (USD bn) | FY2025 | [E287]
127.6 | Europe revenue (USD bn) | FY2026 | [E287]
68.4 | Greater China revenue (USD bn) | FY2021 | [E287]
74.2 | Greater China revenue (USD bn) | FY2022 | [E287]
72.6 | Greater China revenue (USD bn) | FY2023 | [E287]
67.0 | Greater China revenue (USD bn) | FY2024 | [E287]
64.4 | Greater China revenue (USD bn) | FY2025 | [E287]
82.4 | Greater China revenue (USD bn) | FY2026 | [E287]
26.4 | Rest of Asia Pacific revenue (USD bn) | FY2021 | [E287]
29.4 | Rest of Asia Pacific revenue (USD bn) | FY2022 | [E287]
29.6 | Rest of Asia Pacific revenue (USD bn) | FY2023 | [E287]
30.7 | Rest of Asia Pacific revenue (USD bn) | FY2024 | [E287]
33.7 | Rest of Asia Pacific revenue (USD bn) | FY2025 | [E287]
39.9 | Rest of Asia Pacific revenue (USD bn) | FY2026 | [E287]
28.5 | Japan revenue (USD bn) | FY2021 | [E287]
26.0 | Japan revenue (USD bn) | FY2022 | [E287]
24.3 | Japan revenue (USD bn) | FY2023 | [E287]
25.1 | Japan revenue (USD bn) | FY2024 | [E287]
28.7 | Japan revenue (USD bn) | FY2025 | [E287]
30.9 | Japan revenue (USD bn) | FY2026 | [E287]
37.8 | Gross margin (%) | FY2019 | [E145]
24.6 | Operating margin (%) | FY2019 | [E145]
21.2 | Net margin (%) | FY2019 | [E145]
6.2 | R&D as % of revenue | FY2019 | [E145]
38.2 | Gross margin (%) | FY2020 | [E145]
24.1 | Operating margin (%) | FY2020 | [E145]
20.9 | Net margin (%) | FY2020 | [E145]
6.8 | R&D as % of revenue | FY2020 | [E145]
41.8 | Gross margin (%) | FY2021 | [E145]
29.8 | Operating margin (%) | FY2021 | [E145]
25.9 | Net margin (%) | FY2021 | [E145]
6.0 | R&D as % of revenue | FY2021 | [E145]
43.3 | Gross margin (%) | FY2022 | [E145]
30.3 | Operating margin (%) | FY2022 | [E145]
25.3 | Net margin (%) | FY2022 | [E145]
6.7 | R&D as % of revenue | FY2022 | [E145]
44.1 | Gross margin (%) | FY2023 | [E145]
29.8 | Operating margin (%) | FY2023 | [E145]
25.3 | Net margin (%) | FY2023 | [E145]
7.8 | R&D as % of revenue | FY2023 | [E145]
46.2 | Gross margin (%) | FY2024 | [E145]
31.5 | Operating margin (%) | FY2024 | [E145]
24.0 | Net margin (%) | FY2024 | [E145]
8.0 | R&D as % of revenue | FY2024 | [E145]
46.9 | Gross margin (%) | FY2025 | [E145]
32.0 | Operating margin (%) | FY2025 | [E145]
26.9 | Net margin (%) | FY2025 | [E145]
8.3 | R&D as % of revenue | FY2025 | [E145]
48.8 | Gross margin (%) | FY2026 | [E145]
33.0 | Operating margin (%) | FY2026 | [E145]
27.6 | Net margin (%) | FY2026 | [E145]
9.6 | R&D as % of revenue | FY2026 | [E145]
48.8 | Cash and equivalents (USD bn) | FY2019 | [E144]
338.5 | Total assets (USD bn) | FY2019 | [E144]
248.0 | Total liabilities (USD bn) | FY2019 | [E144]
90.5 | Stockholders' equity (USD bn) | FY2019 | [E144]
102.1 | Total debt (USD bn) | FY2019 | [E144]
1.54 | Current ratio | FY2019 | [E144]
1.13 | Debt to equity | FY2019 | [E144]
38.0 | Cash and equivalents (USD bn) | FY2020 | [E144]
323.9 | Total assets (USD bn) | FY2020 | [E144]
258.5 | Total liabilities (USD bn) | FY2020 | [E144]
65.3 | Stockholders' equity (USD bn) | FY2020 | [E144]
107.4 | Total debt (USD bn) | FY2020 | [E144]
1.36 | Current ratio | FY2020 | [E144]
1.64 | Debt to equity | FY2020 | [E144]
34.9 | Cash and equivalents (USD bn) | FY2021 | [E144]
351.0 | Total assets (USD bn) | FY2021 | [E144]
287.9 | Total liabilities (USD bn) | FY2021 | [E144]
63.1 | Stockholders' equity (USD bn) | FY2021 | [E144]
118.7 | Total debt (USD bn) | FY2021 | [E144]
1.07 | Current ratio | FY2021 | [E144]
1.88 | Debt to equity | FY2021 | [E144]
23.6 | Cash and equivalents (USD bn) | FY2022 | [E144]
352.8 | Total assets (USD bn) | FY2022 | [E144]
302.1 | Total liabilities (USD bn) | FY2022 | [E144]
50.7 | Stockholders' equity (USD bn) | FY2022 | [E144]
110.1 | Total debt (USD bn) | FY2022 | [E144]
0.88 | Current ratio | FY2022 | [E144]
2.17 | Debt to equity | FY2022 | [E144]
30.0 | Cash and equivalents (USD bn) | FY2023 | [E144]
352.6 | Total assets (USD bn) | FY2023 | [E144]
290.4 | Total liabilities (USD bn) | FY2023 | [E144]
62.1 | Stockholders' equity (USD bn) | FY2023 | [E144]
105.1 | Total debt (USD bn) | FY2023 | [E144]
0.99 | Current ratio | FY2023 | [E144]
1.69 | Debt to equity | FY2023 | [E144]
29.9 | Cash and equivalents (USD bn) | FY2024 | [E144]
365.0 | Total assets (USD bn) | FY2024 | [E144]
308.0 | Total liabilities (USD bn) | FY2024 | [E144]
57.0 | Stockholders' equity (USD bn) | FY2024 | [E144]
96.7 | Total debt (USD bn) | FY2024 | [E144]
0.87 | Current ratio | FY2024 | [E144]
1.70 | Debt to equity | FY2024 | [E144]
35.9 | Cash and equivalents (USD bn) | FY2025 | [E144]
359.2 | Total assets (USD bn) | FY2025 | [E144]
285.5 | Total liabilities (USD bn) | FY2025 | [E144]
73.7 | Stockholders' equity (USD bn) | FY2025 | [E144]
90.7 | Total debt (USD bn) | FY2025 | [E144]
0.89 | Current ratio | FY2025 | [E144]
1.23 | Debt to equity | FY2025 | [E144]
36.3 | Cash and equivalents (USD bn) | FY2026 | [E144]
404.5 | Total assets (USD bn) | FY2026 | [E144]
292.5 | Total liabilities (USD bn) | FY2026 | [E144]
112.1 | Stockholders' equity (USD bn) | FY2026 | [E144]
78.1 | Total debt (USD bn) | FY2026 | [E144]
1.02 | Current ratio | FY2026 | [E144]
0.70 | Debt to equity | FY2026 | [E144]
69.4 | Operating cash flow (USD bn) | FY2019 | [E286]
10.5 | Capital expenditures (USD bn) | FY2019 | [E286]
58.9 | Free cash flow (USD bn) | FY2019 | [E286]
4.0 | CapEx as % of revenue | FY2019 | [E286]
22.6 | FCF margin (%) | FY2019 | [E286]
66.9 | Share repurchases (USD bn) | FY2019 | [E286]
14.1 | Dividends paid (USD bn) | FY2019 | [E286]
80.7 | Operating cash flow (USD bn) | FY2020 | [E286]
7.3 | Capital expenditures (USD bn) | FY2020 | [E286]
73.4 | Free cash flow (USD bn) | FY2020 | [E286]
2.7 | CapEx as % of revenue | FY2020 | [E286]
26.7 | FCF margin (%) | FY2020 | [E286]
72.4 | Share repurchases (USD bn) | FY2020 | [E286]
14.1 | Dividends paid (USD bn) | FY2020 | [E286]
104.0 | Operating cash flow (USD bn) | FY2021 | [E286]
11.1 | Capital expenditures (USD bn) | FY2021 | [E286]
93.0 | Free cash flow (USD bn) | FY2021 | [E286]
3.0 | CapEx as % of revenue | FY2021 | [E286]
25.4 | FCF margin (%) | FY2021 | [E286]
86.0 | Share repurchases (USD bn) | FY2021 | [E286]
14.5 | Dividends paid (USD bn) | FY2021 | [E286]
122.2 | Operating cash flow (USD bn) | FY2022 | [E286]
10.7 | Capital expenditures (USD bn) | FY2022 | [E286]
111.4 | Free cash flow (USD bn) | FY2022 | [E286]
2.7 | CapEx as % of revenue | FY2022 | [E286]
28.3 | FCF margin (%) | FY2022 | [E286]
89.4 | Share repurchases (USD bn) | FY2022 | [E286]
14.8 | Dividends paid (USD bn) | FY2022 | [E286]
110.5 | Operating cash flow (USD bn) | FY2023 | [E286]
11.0 | Capital expenditures (USD bn) | FY2023 | [E286]
99.6 | Free cash flow (USD bn) | FY2023 | [E286]
2.9 | CapEx as % of revenue | FY2023 | [E286]
26.0 | FCF margin (%) | FY2023 | [E286]
77.5 | Share repurchases (USD bn) | FY2023 | [E286]
15.0 | Dividends paid (USD bn) | FY2023 | [E286]
118.3 | Operating cash flow (USD bn) | FY2024 | [E286]
9.4 | Capital expenditures (USD bn) | FY2024 | [E286]
108.8 | Free cash flow (USD bn) | FY2024 | [E286]
2.4 | CapEx as % of revenue | FY2024 | [E286]
27.8 | FCF margin (%) | FY2024 | [E286]
94.9 | Share repurchases (USD bn) | FY2024 | [E286]
15.2 | Dividends paid (USD bn) | FY2024 | [E286]
111.5 | Operating cash flow (USD bn) | FY2025 | [E286]
12.7 | Capital expenditures (USD bn) | FY2025 | [E286]
98.8 | Free cash flow (USD bn) | FY2025 | [E286]
3.1 | CapEx as % of revenue | FY2025 | [E286]
23.7 | FCF margin (%) | FY2025 | [E286]
90.7 | Share repurchases (USD bn) | FY2025 | [E286]
15.4 | Dividends paid (USD bn) | FY2025 | [E286]
145.1 | Operating cash flow (USD bn) | FY2026 | [E286]
9.0 | Capital expenditures (USD bn) | FY2026 | [E286]
136.1 | Free cash flow (USD bn) | FY2026 | [E286]
1.9 | CapEx as % of revenue | FY2026 | [E286]
28.4 | FCF margin (%) | FY2026 | [E286]
86.4 | Share repurchases (USD bn) | FY2026 | [E286]
15.7 | Dividends paid (USD bn) | FY2026 | [E286]
25.1 | Revenue change FY2024→FY2025 (USD bn) | FY2025 | [E288]
62.7 | Revenue change FY2025→FY2026 (USD bn) | FY2026 | [E288]
9.8 | Operating income change FY2024→FY2025 (USD bn) | FY2025 | [E288]
25.0 | Operating income change FY2025→FY2026 (USD bn) | FY2026 | [E288]
18.3 | Net income change FY2024→FY2025 (USD bn) | FY2025 | [E288]
20.2 | Net income change FY2025→FY2026 (USD bn) | FY2026 | [E288]
-6.8 | Operating cash flow change FY2024→FY2025 (USD bn) | FY2025 | [E288]
33.6 | Operating cash flow change FY2025→FY2026 (USD bn) | FY2026 | [E288]
-10.0 | Free cash flow change FY2024→FY2025 (USD bn) | FY2025 | [E288]
37.3 | Free cash flow change FY2025→FY2026 (USD bn) | FY2026 | [E288]
3.3 | Capital expenditures change FY2024→FY2025 (USD bn) | FY2025 | [E288]
-3.7 | Capital expenditures change FY2025→FY2026 (USD bn) | FY2026 | [E288]
-4.2 | Share repurchases change FY2024→FY2025 (USD bn) | FY2025 | [E288]
-4.3 | Share repurchases change FY2025→FY2026 (USD bn) | FY2026 | [E288]
0.2 | Dividends paid change FY2024→FY2025 (USD bn) | FY2025 | [E288]
0.3 | Dividends paid change FY2025→FY2026 (USD bn) | FY2026 | [E288]
0.7 | Gross margin change (pt) | FY2025 | [E514]
1.9 | Gross margin change (pt) | FY2026 | [E514]
0.5 | Operating margin change (pt) | FY2025 | [E514]
1.0 | Operating margin change (pt) | FY2026 | [E514]
2.9 | Net margin change (pt) | FY2025 | [E514]
0.7 | Net margin change (pt) | FY2026 | [E514]
1.38 | Diluted EPS change (USD) | FY2025 | [E514]
1.52 | Diluted EPS change (USD) | FY2026 | [E514]
-5.7 | Total assets change (USD bn) | FY2025 | [E517]
45.3 | Total assets change (USD bn) | FY2026 | [E517]
16.8 | Stockholders' equity change (USD bn) | FY2025 | [E517]
38.4 | Stockholders' equity change (USD bn) | FY2026 | [E517]
-6.0 | Total debt change (USD bn) | FY2025 | [E517]
-12.6 | Total debt change (USD bn) | FY2026 | [E517]
8.4 | iPhone revenue change FY2024→FY2025 (USD bn) | FY2025 | [E516]
44.5 | iPhone revenue change FY2025→FY2026 (USD bn) | FY2026 | [E516]
13.0 | Services revenue change FY2024→FY2025 (USD bn) | FY2025 | [E516]
14.1 | Services revenue change FY2025→FY2026 (USD bn) | FY2026 | [E516]
3.7 | Mac revenue change FY2024→FY2025 (USD bn) | FY2025 | [E516]
4.2 | Mac revenue change FY2025→FY2026 (USD bn) | FY2026 | [E516]
1.3 | iPad revenue change FY2024→FY2025 (USD bn) | FY2025 | [E516]
-0.1 | iPad revenue change FY2025→FY2026 (USD bn) | FY2026 | [E516]
-1.3 | Wearables, Home and Accessories revenue change FY2024→FY2025 (USD bn) | FY2025 | [E516]
-0.1 | Wearables, Home and Accessories revenue change FY2025→FY2026 (USD bn) | FY2026 | [E516]
11.3 | Americas revenue change FY2024→FY2025 (USD bn) | FY2025 | [E515]
19.7 | Americas revenue change FY2025→FY2026 (USD bn) | FY2026 | [E515]
-2.6 | Greater China revenue change FY2024→FY2025 (USD bn) | FY2025 | [E515]
18.0 | Greater China revenue change FY2025→FY2026 (USD bn) | FY2026 | [E515]
9.7 | Europe revenue change FY2024→FY2025 (USD bn) | FY2025 | [E515]
16.6 | Europe revenue change FY2025→FY2026 (USD bn) | FY2026 | [E515]
3.0 | Rest of Asia Pacific revenue change FY2024→FY2025 (USD bn) | FY2025 | [E515]
6.2 | Rest of Asia Pacific revenue change FY2025→FY2026 (USD bn) | FY2026 | [E515]
3.7 | Japan revenue change FY2024→FY2025 (USD bn) | FY2025 | [E515]
2.2 | Japan revenue change FY2025→FY2026 (USD bn) | FY2026 | [E515]
