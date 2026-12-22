# Apple Inc. (AAPL) — Financial Analysis, FY2023–FY2025

Source: local SQL financial statement database only. All figures computed in SQL.
Money in USD billions (ROUND(x/1e9,1)); percentages (ROUND(...,1)); ratios (ROUND(...,2)); per-share (ROUND(...,2)).

## 1. Revenue and growth

| Fiscal year | Revenue (USD bn) | YoY growth (%) | Gross profit (USD bn) | Gross profit growth (%) | Operating income (USD bn) | Operating income growth (%) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | EPS growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FY2023 | 383.3 | n/a | 169.1 | n/a | 114.3 | n/a | 97.0 | n/a | 6.13 | n/a | [E019] |
| FY2024 | 391.0 | 2.0 | 180.7 | 6.8 | 123.2 | 7.8 | 93.7 | -3.4 | 6.08 | -0.8 | [E019] |
| FY2025 | 416.2 | 6.4 | 195.2 | 8.0 | 133.1 | 8.0 | 112.0 | 19.5 | 7.46 | 22.7 | [E019] |

Formulas:
- YoY growth (%) = 100 × (revenue − revenue of the year before) / revenue of the year before
- Gross profit growth (%) = 100 × (gross profit − gross profit of prior year) / gross profit of prior year
- Operating income growth (%) = 100 × (operating income − operating income of prior year) / operating income of prior year
- Net income growth (%) = 100 × (net income − net income of prior year) / net income of prior year
- EPS growth (%) = 100 × (diluted EPS − diluted EPS of prior year) / diluted EPS of prior year

## 2. Revenue by segment

Reported segment/product category names (exact, as in database): **iPhone, Services, Wearables, Home and Accessories, Mac, iPad**.
Segment definitions are consistent across FY2023–FY2025 (same five categories each year); segment totals reconcile exactly to consolidated revenue each year. No restatement or category change was observed.

| Segment | FY2023 (USD bn) | FY2023 share (%) | FY2024 (USD bn) | FY2024 share (%) | FY2025 (USD bn) | FY2025 share (%) | FY2025 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| iPhone | 200.6 | 52.3 | 201.2 | 51.4 | 209.6 | 50.4 | 4.2 | [E021] [E024] |
| Services | 85.2 | 22.2 | 96.2 | 24.6 | 109.2 | 26.2 | 13.5 | [E021] [E024] |
| Wearables, Home and Accessories | 39.8 | 10.4 | 37.0 | 9.5 | 35.7 | 8.6 | -3.6 | [E021] [E024] |
| Mac | 29.4 | 7.7 | 30.0 | 7.7 | 33.7 | 8.1 | 12.4 | [E021] [E024] |
| iPad | 28.3 | 7.4 | 26.7 | 6.8 | 28.0 | 6.7 | 5.0 | [E021] [E024] |

Formulas:
- Share of total (%) = 100 × segment revenue / consolidated revenue (same fiscal year)
- FY2025 growth (%) = 100 × (FY2025 segment revenue − FY2024 segment revenue) / FY2024 segment revenue

## 3. Revenue by region

Reported region names (exact, as in database): **Americas, Europe, Greater China, Rest of Asia Pacific, Japan**.
Region totals reconcile exactly to consolidated revenue each year. Note: AAPL reports "Americas" (not United States separately); US-only revenue cannot be established from this database.

| Region | FY2023 (USD bn) | FY2023 share (%) | FY2024 (USD bn) | FY2024 share (%) | FY2025 (USD bn) | FY2025 share (%) | FY2025 growth (%) | Evidence |
|---|---|---|---|---|---|---|---|---|
| Americas | 162.6 | 42.4 | 167.0 | 42.7 | 178.4 | 42.9 | 6.8 | [E020] [E025] |
| Europe | 94.3 | 24.6 | 101.3 | 25.9 | 111.0 | 26.7 | 9.6 | [E020] [E025] |
| Greater China | 72.6 | 18.9 | 67.0 | 17.1 | 64.4 | 15.5 | -3.8 | [E020] [E025] |
| Rest of Asia Pacific | 29.6 | 7.7 | 30.7 | 7.8 | 33.7 | 8.1 | 9.9 | [E020] [E025] |
| Japan | 24.3 | 6.3 | 25.1 | 6.4 | 28.7 | 6.9 | 14.6 | [E020] [E025] |

Formulas:
- Share of total (%) = 100 × region revenue / consolidated revenue (same fiscal year)
- FY2025 growth (%) = 100 × (FY2025 region revenue − FY2024 region revenue) / FY2024 region revenue

## 4. Profitability

| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue (%) | Operating expenses as % of revenue (%) | Diluted EPS (USD) | Evidence |
|---|---|---|---|---|---|---|---|
| FY2023 | 44.1 | 29.8 | 25.3 | 7.8 | 14.3 | 6.13 | [E017] |
| FY2024 | 46.2 | 31.5 | 24.0 | 8.0 | 14.7 | 6.08 | [E017] |
| FY2025 | 46.9 | 32.0 | 26.9 | 8.3 | 14.9 | 7.46 | [E017] |

Formulas:
- Gross margin (%) = 100 × gross profit / revenue
- Operating margin (%) = 100 × operating income / revenue
- Net margin (%) = 100 × net income / revenue
- R&D as % of revenue (%) = 100 × research and development / revenue
- Operating expenses as % of revenue (%) = 100 × total operating expenses / revenue

## 5. Balance sheet

| Fiscal year | Cash and equivalents (USD bn) | Total current assets (USD bn) | Total assets (USD bn) | Total current liabilities (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Short-term debt (USD bn) | Current ratio | Debt to equity | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FY2023 | 30.0 | 143.6 | 352.6 | 145.3 | 290.4 | 62.1 | 105.1 | 6.0 | 0.99 | 1.69 | [E018] |
| FY2024 | 29.9 | 153.0 | 365.0 | 176.4 | 308.0 | 57.0 | 96.7 | 10.0 | 0.87 | 1.70 | [E018] |
| FY2025 | 35.9 | 148.0 | 359.2 | 165.6 | 285.5 | 73.7 | 90.7 | 8.0 | 0.89 | 1.23 | [E018] |

Formulas:
- Current ratio = total current assets / total current liabilities
- Debt to equity = total debt / stockholders' equity

## Notes on data availability / definitions
- Segment names are consistent across FY2023–FY2025 (iPhone, Services, Wearables, Home and Accessories, Mac, iPad); no category change or restatement observed.
- Region names are consistent across FY2023–FY2025 (Americas, Europe, Greater China, Rest of Asia Pacific, Japan). AAPL reports "Americas," so US-only revenue is not available.
- YoY growth for FY2023 is shown as "n/a" because the prior fiscal year (FY2022) is not in the database.
- All requested figures were obtained; none were missing.
