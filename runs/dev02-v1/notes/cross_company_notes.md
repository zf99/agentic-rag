# Cross-company comparison notes — AAPL, MSFT, GOOGL

Source: SQL database only (financial statements, FY2023–FY2025, `period_type='FY'`). No outside data.
All amounts in USD billions (raw USD / 1e9), rounded in SQL to 1 decimal; percentages to 1 decimal; ratios to 2 decimals.
Every value below is a literal value in the query result whose evidence id is given.

## 1. Cross-company comparison table (each company's latest fiscal year)

| Metric | AAPL | MSFT | GOOGL | Evidence |
|---|---|---|---|---|
| Latest fiscal year | 2025 | 2025 | 2025 | [E255] |
| Fiscal year end | September | June | December | [E255] |
| Revenue (USD bn) | 416.2 | 281.7 | 402.8 | [E255] |
| Revenue growth (%) | 6.4 | 14.9 | 15.1 | [E255] |
| Revenue increase (USD bn) | 25.1 | 36.6 | 52.8 | [E255] |
| Net income (USD bn) | 112.0 | 101.8 | 132.2 | [E255] |
| Gross margin (%) | 46.9 | 68.8 | 59.7 | [E255] |
| Operating margin (%) | 32.0 | 45.6 | 32.0 | [E255] |
| Net margin (%) | 26.9 | 36.1 | 32.8 | [E255] |
| R&D as % of revenue | 8.3 | 11.5 | 15.2 | [E255] |
| Current ratio | 0.89 | 1.35 | 2.01 | [E255] |
| Debt to equity | 1.23 | 0.13 | 0.12 | [E255] |

Fiscal year labels are each company's own FY2025; period ends are 2025-09-27 (AAPL), 2025-06-30 (MSFT), 2025-12-31 (GOOGL) [E059].

## 2. Metric-by-metric detail (metric, company, fiscal year, value, evidence)

### Latest fiscal year and fiscal year end
- Latest fiscal year, AAPL, 2025 — [E255] (period_end 2025-09-27 [E059])
- Latest fiscal year, MSFT, 2025 — [E255] (period_end 2025-06-30 [E059])
- Latest fiscal year, GOOGL, 2025 — [E255] (period_end 2025-12-31 [E059])
- Fiscal year end, AAPL, September — [E255], [E056]
- Fiscal year end, MSFT, June — [E255], [E056]
- Fiscal year end, GOOGL, December — [E255], [E056]

### Revenue (USD bn)
- Revenue, AAPL, FY2023, 383.3 — [E154], [E059]
- Revenue, AAPL, FY2024, 391.0 — [E154], [E270], [E059]
- Revenue, AAPL, FY2025, 416.2 — [E255], [E154], [E059]
- Revenue, MSFT, FY2023, 211.9 — [E154], [E059]
- Revenue, MSFT, FY2024, 245.1 — [E154], [E270], [E059]
- Revenue, MSFT, FY2025, 281.7 — [E255], [E154], [E059]
- Revenue, GOOGL, FY2023, 307.4 — [E154], [E059]
- Revenue, GOOGL, FY2024, 350.0 — [E154], [E270], [E059]
- Revenue, GOOGL, FY2025, 402.8 — [E255], [E154], [E059]

### Revenue growth (%) — FY2025 (FY2024 → FY2025)
- AAPL, FY2025, 6.4 — [E255], [E154], [E059]
- MSFT, FY2025, 14.9 — [E255], [E154], [E059]
- GOOGL, FY2025, 15.1 — [E255], [E154], [E059]

### Revenue growth (%) — FY2024 (FY2023 → FY2024)
- AAPL, FY2024, 2.0 — [E270], [E154], [E059]
- MSFT, FY2024, 15.7 — [E270], [E154], [E059]
- GOOGL, FY2024, 13.9 — [E270], [E154], [E059]

### Absolute revenue increase (USD bn), FY2024 → FY2025
- AAPL, FY2025, 25.1 — [E255], [E154], [E059]
- MSFT, FY2025, 36.6 — [E255], [E154], [E059]
- GOOGL, FY2025, 52.8 — [E255], [E154], [E059]

### Net income (USD bn)
- AAPL, FY2023, 97.0; FY2024, 93.7; FY2025, 112.0 — [E059]; FY2025 also [E255], [E154]
- MSFT, FY2023, 72.4; FY2024, 88.1; FY2025, 101.8 — [E059]; FY2025 also [E255], [E154]
- GOOGL, FY2023, 73.8; FY2024, 100.1; FY2025, 132.2 — [E059]; FY2025 also [E255], [E154]

### Net income growth (%)
- AAPL: FY2024 −3.4; FY2025 19.5 — [E059]; FY2025 also [E270], [E154]
- MSFT: FY2024 21.8; FY2025 15.5 — [E059]; FY2025 also [E270], [E154]
- GOOGL: FY2024 35.7; FY2025 32.0 — [E059]; FY2025 also [E270], [E154]

### Gross margin (%) — FY2025
- AAPL, 46.9 — [E255], [E254]
- MSFT, 68.8 — [E255], [E254]
- GOOGL, 59.7 — [E255], [E254] — derived: GOOGL `gross_profit` is NULL in the database, so gross margin = 100 × (revenue − cost_of_revenue) / revenue; flagged as "reported_gross_profit_missing__margin_from_revenue_minus_cost_of_revenue" in [E254]. Cost of revenue FY2025 = 162,535,000,000 [E196]. AAPL and MSFT use reported `gross_profit` [E254].
- Gross margin history: AAPL 44.1 (FY2023) / 46.2 / 46.9; MSFT 68.9 / 69.8 / 68.8; GOOGL 56.6 / 58.2 / 59.7 — [E254]

### Operating margin (%) — FY2025
- AAPL, 32.0 — [E255], [E059]
- MSFT, 45.6 — [E255], [E059]
- GOOGL, 32.0 — [E255], [E059]
- Operating margin history: AAPL 29.8 / 31.5 / 32.0; MSFT 41.8 / 44.6 / 45.6; GOOGL 27.4 / 32.1 / 32.0 (FY2023/24/25) — [E059]

### Net margin (%) — FY2025
- AAPL, 26.9 — [E255], [E059]
- MSFT, 36.1 — [E255], [E059]
- GOOGL, 32.8 — [E255], [E059]
- Net margin history: AAPL 25.3 / 24.0 / 26.9; MSFT 34.1 / 36.0 / 36.1; GOOGL 24.0 / 28.6 / 32.8 — [E059]

### R&D as % of revenue — FY2025
- AAPL, 8.3 — [E255], [E059]
- MSFT, 11.5 — [E255], [E059]
- GOOGL, 15.2 — [E255], [E059]
- History: AAPL 7.8 / 8.0 / 8.3; MSFT 12.8 / 12.0 / 11.5; GOOGL 14.8 / 14.1 / 15.2 — [E059]

### Diluted EPS (USD), FY2025
- AAPL, 7.46 — [E270], [E154], [E059]
- MSFT, 13.64 — [E270], [E154], [E059]
- GOOGL, 10.81 — [E270], [E154], [E059]

### Current ratio, FY2025
- AAPL, 0.89 — [E255], [E057]
- MSFT, 1.35 — [E255], [E057]
- GOOGL, 2.01 — [E255], [E057]

### Debt to equity, FY2025
- AAPL, 1.23 — [E255], [E057]
- MSFT, 0.13 — [E255], [E057]
- GOOGL, 0.12 — [E255], [E057]

### Balance sheet scale, FY2025 (USD bn)
- Total assets: AAPL 359.2; MSFT 619.0; GOOGL 595.3 — [E270], [E057]
- Stockholders' equity: AAPL 73.7; MSFT 343.5; GOOGL 415.3 — [E270], [E057]
- Cash and equivalents: AAPL 35.9; MSFT 30.2; GOOGL 30.7 — [E270], [E057]
- Total debt: AAPL 90.7; MSFT 43.2; GOOGL 49.1 — [E270], [E057]

## 3. Segment detail, FY2024 vs FY2025 (USD bn, growth %, share of FY2025 total) — [E155]

Segment totals reconcile exactly to consolidated revenue in FY2025: AAPL 416.2, MSFT 281.7, GOOGL 402.8 — [E155].

AAPL (product categories):
| Segment | FY2024 | FY2025 | Growth (%) | Share of FY2025 (%) |
|---|---|---|---|---|
| iPhone | 201.2 | 209.6 | 4.2 | 50.4 |
| Services | 96.2 | 109.2 | 13.5 | 26.2 |
| Wearables, Home and Accessories | 37.0 | 35.7 | −3.6 | 8.6 |
| Mac | 30.0 | 33.7 | 12.4 | 8.1 |
| iPad | 26.7 | 28.0 | 5.0 | 6.7 |

MSFT:
| Segment | FY2024 | FY2025 | Growth (%) | Share of FY2025 (%) |
|---|---|---|---|---|
| Productivity and Business Processes | 106.8 | 120.8 | 13.1 | 42.9 |
| Intelligent Cloud | 87.5 | 106.3 | 21.5 | 37.7 |
| More Personal Computing | 50.8 | 54.6 | 7.5 | 19.4 |

GOOGL:
| Segment | FY2024 | FY2025 | Growth (%) | Share of FY2025 (%) |
|---|---|---|---|---|
| Google Services | 304.9 | 342.7 | 12.4 | 85.1 |
| Google Cloud | 43.2 | 58.7 | 35.8 | 14.6 |
| Other Bets | 1.6 | 1.5 | −6.7 | 0.4 |
| Hedging gains (losses) | 0.2 | −0.1 | −160.2 | −0.0 |

Note: "Hedging gains (losses)" for GOOGL is a reconciliation item, not a business segment; it is included only to reconcile to consolidated revenue. It is not comparable with a business segment.

## 4. Regional detail, FY2024 vs FY2025 (USD bn) — [E058]

- AAPL: Americas 167.0 → 178.4; Europe 101.3 → 111.0; Greater China 67.0 → 64.4; Japan 25.1 → 28.7; Rest of Asia Pacific 30.7 → 33.7
- MSFT: United States 124.7 → 144.5; Other countries 120.4 → 137.2
- GOOGL: United States 170.4 → 194.2; EMEA 102.1 → 117.2; APAC 56.8 → 67.7; Other Americas 20.4 → 23.9; Hedging gains (losses) 0.2 → −0.1

## 5. Formulas

- Revenue growth (%) = 100 × (revenue − revenue of prior fiscal year) / revenue of prior fiscal year
- Revenue increase (USD bn) = (revenue − revenue of prior fiscal year) / 1e9
- Net income growth (%) = 100 × (net income − net income of prior fiscal year) / net income of prior fiscal year
- Gross margin (%) = 100 × gross profit / revenue; for GOOGL, gross profit is NULL in the database, so gross profit = revenue − cost_of_revenue
- Operating margin (%) = 100 × operating income / revenue
- Net margin (%) = 100 × net income / revenue
- R&D as % of revenue = 100 × research and development / revenue
- Current ratio = total current assets / total current liabilities
- Debt to equity = total debt / stockholders' equity
- Share of FY2025 revenue (%) = 100 × segment (or region) revenue / sum of all segment (or region) rows for that company and year
- Margin basis and rounding: all ratios and growth rates rounded to 1 decimal, ratios to 2 decimals, in SQL.

## 6. What could not be obtained / caveats (all stated from the database, nothing estimated)

- GOOGL `gross_profit` is NULL for FY2023, FY2024 and FY2025 in the income_statements table [E196]; gross margin for GOOGL is therefore computed as (revenue − cost_of_revenue)/revenue and flagged as such [E254]. All other GOOGL and all AAPL/MSFT gross margins use reported gross profit.
- FY2023 growth rates are n/a: the database starts at FY2023, so there is no FY2022 prior year for a growth calculation [E059].
- Fiscal years are not calendar-aligned: AAPL ends in September, MSFT in June, GOOGL in December [E056], [E255]. "Latest fiscal year" is FY2025 for all three, but the period ends differ by up to six months (2025-09-27, 2025-06-30, 2025-12-31) [E059].
- Segment definitions differ across companies and are not like-for-like: AAPL reports product categories (iPhone, Services, Mac, iPad, Wearables, Home and Accessories), MSFT reports business segments, GOOGL reports Google Services / Google Cloud / Other Bets plus a hedging reconciliation item [E055], [E155].
- Geographic definitions differ and do not support a common US-revenue comparison: AAPL reports Americas (which cannot establish United States revenue), MSFT reports only United States / Other countries, GOOGL reports United States / EMEA / APAC / Other Americas [E058]. MSFT's regional split has only two rows, so a three-way regional comparison is limited.
- Segment totals must never be added to geographic totals; and GOOGL's hedging line is a reconciliation item, not a segment or region [E155], [E058].
- No ratings, price targets or forecasts are included.
