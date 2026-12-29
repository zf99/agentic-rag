# Apple Inc. (AAPL) — Financial Notes

Source: internal SQL financial database only (no outside sources). Fiscal years FY2023, FY2024, FY2025, annual statements (`period_type = 'FY'`). Fiscal year end: September (companies table, [E003]). Period end dates: FY2023 = 2023-09-30, FY2024 = 2024-09-28, FY2025 = 2025-09-27 ([E004]). Amounts are raw USD in the database and are presented below in USD billions, rounded in SQL.

---

## 1. Revenue and growth (FY2023–FY2025)

| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2023 | 383.3 | n/a | 114.3 | 97.0 | n/a | 6.13 | [E042] |
| FY2024 | 391.0 | 2.0 | 123.2 | 93.7 | -3.4 | 6.08 | [E042] |
| FY2025 | 416.2 | 6.4 | 133.1 | 112.0 | 19.5 | 7.46 | [E042] |

Formulas:
- Revenue growth (%) = 100 x (revenue - revenue of the year before) / revenue of the year before.
- Net income growth (%) = 100 x (net income - net income of the year before) / net income of the year before.
- FY2023 growth rates are n/a: the database covers FY2023–FY2025 only, so no FY2022 comparative exists.

Unrounded source values (raw USD, [E004]): revenue 383,285,000,000 / 391,035,000,000 / 416,161,000,000; operating income 114,301,000,000 / 123,216,000,000 / 133,050,000,000; net income 96,995,000,000 / 93,736,000,000 / 112,010,000,000; diluted EPS 6.13 / 6.08 / 7.46.

Diluted EPS change ([E153]): FY2024 -0.05 USD (-0.8%); FY2025 +1.38 USD (+22.7%).

---

## 2. Revenue by segment (FY2024 vs FY2025)

| Segment | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| iPhone | 201.2 | 209.6 | 4.2 | 50.4 | [E043] |
| Services | 96.2 | 109.2 | 13.5 | 26.2 | [E043] |
| Wearables, Home and Accessories | 37.0 | 35.7 | -3.6 | 8.6 | [E043] |
| Mac | 30.0 | 33.7 | 12.4 | 8.1 | [E043] |
| iPad | 26.7 | 28.0 | 5.0 | 6.7 | [E043] |

Formulas:
- Growth (%) = 100 x (FY2025 segment revenue - FY2024 segment revenue) / FY2024 segment revenue.
- Share of FY2025 revenue (%) = 100 x FY2025 segment revenue / total of all segment revenue in FY2025.

Reconciliation ([E040]): segment totals equal consolidated revenue in both years — FY2024 391.0 = 391.0; FY2025 416.2 = 416.2 (USD bn). No reconciliation or "other" line exists for AAPL in the segment table.

Segment-definition caveat: the same five segment names (iPhone; Services; Wearables, Home and Accessories; Mac; iPad) are present in FY2023, FY2024 and FY2025 ([E005]), so no segment redefinition is visible in the database between the two comparison years. AAPL's segments are product/service categories, not geographic divisions.

---

## 3. Revenue by region (FY2024 vs FY2025)

| Region | FY2024 (USD bn) | FY2025 (USD bn) | Growth (%) | Share of FY2025 revenue (%) | Evidence |
|---|---|---|---|---|---|
| Americas | 167.0 | 178.4 | 6.8 | 42.9 | [E044] |
| Europe | 101.3 | 111.0 | 9.6 | 26.7 | [E044] |
| Greater China | 67.0 | 64.4 | -3.8 | 15.5 | [E044] |
| Rest of Asia Pacific | 30.7 | 33.7 | 9.9 | 8.1 | [E044] |
| Japan | 25.1 | 28.7 | 14.6 | 6.9 | [E044] |

Formulas:
- Growth (%) = 100 x (FY2025 region revenue - FY2024 region revenue) / FY2024 region revenue.
- Share of FY2025 revenue (%) = 100 x FY2025 region revenue / total of all region revenue in FY2025.

Reconciliation ([E039]): region totals equal consolidated revenue in both years — FY2024 391.0 = 391.0; FY2025 416.2 = 416.2 (USD bn).

Caveat: AAPL reports "Americas", which is broader than the United States; the database does not break out US-only revenue for AAPL, so US revenue cannot be established. Segment totals and regional totals must not be added together (both dimensions already sum to consolidated revenue).

---

## 4. Profitability (FY2023–FY2025)

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |
|---|---|---|---|---|---|
| FY2023 | 44.1 | 29.8 | 25.3 | 7.8 | [E038] |
| FY2024 | 46.2 | 31.5 | 24.0 | 8.0 | [E038] |
| FY2025 | 46.9 | 32.0 | 26.9 | 8.3 | [E038] |

Formula: each ratio = 100 x (gross profit | operating income | net income | research and development) / revenue.

Supporting levels (USD bn, [E038] / [E004]):
- Gross profit: FY2023 169.1; FY2024 180.7; FY2025 195.2.
- Operating income: FY2023 114.3; FY2024 123.2; FY2025 133.1.
- Net income: FY2023 97.0; FY2024 93.7; FY2025 112.0.
- R&D expense: FY2023 29.9; FY2024 31.4; FY2025 34.5 ([E141]).

Margin changes in percentage points ([E139]): FY2024 gross +2.1 pp, operating +1.7 pp, net -1.3 pp, R&D +0.2 pp; FY2025 gross +0.7 pp, operating +0.5 pp, net +2.9 pp, R&D +0.3 pp.

---

## 5. Balance sheet (FY2023–FY2025)

| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|
| FY2023 | 30.0 | 352.6 | 290.4 | 62.1 | 105.1 | 0.99 | 1.69 | [E041] |
| FY2024 | 29.9 | 365.0 | 308.0 | 57.0 | 96.7 | 0.87 | 1.70 | [E041] |
| FY2025 | 35.9 | 359.2 | 285.5 | 73.7 | 90.7 | 0.89 | 1.23 | [E041] |

Formulas:
- Current ratio = total current assets / total current liabilities.
- Debt to equity = total debt / stockholders' equity.

Also in the data: short-term debt FY2023 6.0, FY2024 10.0, FY2025 8.0 USD bn; accounts receivable FY2023 29.5, FY2024 33.4, FY2025 39.8 USD bn ([E002] and [E140]).

---

## 6. Year-over-year changes

### Flow items (USD bn and %, [E141])

| Item | Fiscal year | Prior (USD bn) | Current (USD bn) | Change (USD bn) | Change (%) |
|---|---|---|---|---|---|
| Revenue | FY2024 | 383.3 | 391.0 | 7.8 | 2.0 |
| Revenue | FY2025 | 391.0 | 416.2 | 25.1 | 6.4 |
| Gross profit | FY2024 | 169.1 | 180.7 | 11.5 | 6.8 |
| Gross profit | FY2025 | 180.7 | 195.2 | 14.5 | 8.0 |
| Operating income | FY2024 | 114.3 | 123.2 | 8.9 | 7.8 |
| Operating income | FY2025 | 123.2 | 133.1 | 9.8 | 8.0 |
| Net income | FY2024 | 97.0 | 93.7 | -3.3 | -3.4 |
| Net income | FY2025 | 93.7 | 112.0 | 18.3 | 19.5 |
| R&D expense | FY2024 | 29.9 | 31.4 | 1.5 | 4.9 |
| R&D expense | FY2025 | 31.4 | 34.5 | 3.2 | 10.1 |
| Segment: iPhone | FY2024 | 200.6 | 201.2 | 0.6 | 0.3 |
| Segment: iPhone | FY2025 | 201.2 | 209.6 | 8.4 | 4.2 |
| Segment: Services | FY2024 | 85.2 | 96.2 | 11.0 | 12.9 |
| Segment: Services | FY2025 | 96.2 | 109.2 | 13.0 | 13.5 |
| Segment: Wearables, Home and Accessories | FY2024 | 39.8 | 37.0 | -2.8 | -7.1 |
| Segment: Wearables, Home and Accessories | FY2025 | 37.0 | 35.7 | -1.3 | -3.6 |
| Segment: Mac | FY2024 | 29.4 | 30.0 | 0.6 | 2.1 |
| Segment: Mac | FY2025 | 30.0 | 33.7 | 3.7 | 12.4 |
| Segment: iPad | FY2024 | 28.3 | 26.7 | -1.6 | -5.7 |
| Segment: iPad | FY2025 | 26.7 | 28.0 | 1.3 | 5.0 |

Formula: Change (USD bn) = current - prior; Change (%) = 100 x (current - prior) / prior.

### Balance sheet items (USD bn and %, [E140])

| Item | Fiscal year | Prior (USD bn) | Current (USD bn) | Change (USD bn) | Change (%) |
|---|---|---|---|---|---|
| Cash and equivalents | FY2024 | 30.0 | 29.9 | -0.0 | -0.1 |
| Cash and equivalents | FY2025 | 29.9 | 35.9 | 6.0 | 20.0 |
| Total assets | FY2024 | 352.6 | 365.0 | 12.4 | 3.5 |
| Total assets | FY2025 | 365.0 | 359.2 | -5.7 | -1.6 |
| Total liabilities | FY2024 | 290.4 | 308.0 | 17.6 | 6.1 |
| Total liabilities | FY2025 | 308.0 | 285.5 | -22.5 | -7.3 |
| Stockholders' equity | FY2024 | 62.1 | 57.0 | -5.2 | -8.4 |
| Stockholders' equity | FY2025 | 57.0 | 73.7 | 16.8 | 29.5 |
| Total debt | FY2024 | 105.1 | 96.7 | -8.4 | -8.0 |
| Total debt | FY2025 | 96.7 | 90.7 | -6.0 | -6.2 |
| Accounts receivable | FY2024 | 29.5 | 33.4 | 3.9 | 13.2 |
| Accounts receivable | FY2025 | 33.4 | 39.8 | 6.4 | 19.1 |

### Margin changes (percentage points, [E139])

| Fiscal year | Gross margin change (pp) | Operating margin change (pp) | Net margin change (pp) | R&D % change (pp) |
|---|---|---|---|---|
| FY2024 | 2.1 | 1.7 | -1.3 | 0.2 |
| FY2025 | 0.7 | 0.5 | 2.9 | 0.3 |

Formula: change in pp = current-year ratio (%) - prior-year ratio (%).

### Diluted EPS change ([E153])

FY2024: 6.08 vs 6.13, change -0.05 USD (-0.8%). FY2025: 7.46 vs 6.08, change +1.38 USD (+22.7%).

---

## 7. Items requested but not obtainable from the database

- FY2022 figures and therefore FY2023 growth rates (revenue, net income, EPS) are n/a — the database covers FY2023–FY2025 only.
- United States-only revenue for AAPL: not available; AAPL geography is reported as Americas, Europe, Greater China, Japan, Rest of Asia Pacific ([E001]).
- Segment-level operating income, margins or profit: not in the database (segment data is revenue only).
- Free cash flow, dividends, buybacks, headcount, backlog: not in the database.
- Item 1A risk factors: narrative disclosures, out of scope for this task (handled by another agent).

No ratings, forecasts or investment views are expressed in these notes.
