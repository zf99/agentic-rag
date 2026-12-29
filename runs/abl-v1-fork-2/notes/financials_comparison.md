# Cross-company comparison — notes (financial_analyst)

Source query: evidence [E009] (all figures in this table come from that one result).

| Metric | AAPL | MSFT | GOOGL | Evidence |
|---|---:|---:|---:|---|
| Latest fiscal year | 2025 | 2025 | 2025 | [E009] |
| Fiscal year end | 2025-09-27 | 2025-06-30 | 2025-12-31 | [E009] |
| Revenue (USD bn) | 416.2 | 281.7 | 402.8 | [E009] |
| Revenue growth (%) | 6.4 | 14.9 | 15.1 | [E009] |
| Revenue increase (USD bn) | 25.1 | 36.6 | 52.8 | [E009] |
| Net income (USD bn) | 112.0 | 101.8 | 132.2 | [E009] |
| Gross margin (%) | 46.9 | 68.8 | 59.7 | [E009] |
| Operating margin (%) | 32.0 | 45.6 | 32.0 | [E009] |
| Net margin (%) | 26.9 | 36.1 | 32.8 | [E009] |
| R&D as % of revenue | 8.3 | 11.5 | 15.2 | [E009] |
| Current ratio | 0.89 | 1.35 | 2.01 | [E009] |
| Debt to equity | 1.23 | 0.13 | 0.12 | [E009] |

## Definitions used
- Latest fiscal year = the company's own most recent fiscal_year with period_type = 'FY' in income_statements, matched to the same fiscal_year in balance_sheets.
- Fiscal year end = period_end of that fiscal year (YYYY-MM-DD). Fiscal years are not coterminous: AAPL FY2025 ends 2025-09-27, MSFT FY2025 ends 2025-06-30, GOOGL FY2025 ends 2025-12-31.
- Revenue growth (%) = 100 x (revenue - revenue of the year before) / revenue of the year before (LAG over fiscal_year per company).
- Revenue increase (USD bn) = (revenue - revenue of the year before) / 1e9.
- Gross margin (%) = 100 x gross_profit / revenue. For GOOGL, gross_profit is NULL, so 100 x (revenue - cost_of_revenue) / revenue was used.
- Operating margin (%) = 100 x operating_income / revenue.
- Net margin (%) = 100 x net_income / revenue.
- R&D as % of revenue = 100 x research_and_development / revenue.
- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity.
- All money rounded to USD billions with one decimal; percentages one decimal; ratios two decimals, in SQL.
