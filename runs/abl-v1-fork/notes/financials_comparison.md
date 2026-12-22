# Cross-company comparison — notes (comparison task, all companies)

Each company's own latest fiscal year (all three: FY2025). Fiscal year ends differ: AAPL 2025-09-27, MSFT 2025-06-30, GOOGL 2025-12-31.

## Cross-company comparison

| Metric | AAPL | MSFT | GOOGL | Evidence |
|---|---|---|---|---|
| Latest fiscal year | 2025 | 2025 | 2025 | [E031] |
| Fiscal year end | 2025-09-27 | 2025-06-30 | 2025-12-31 | [E031] |
| Revenue (USD bn) | 416.2 | 281.7 | 402.8 | [E031] |
| Revenue growth (%) | 6.4 | 14.9 | 15.1 | [E031] |
| Revenue increase (USD bn) | 25.1 | 36.6 | 52.8 | [E031] |
| Net income (USD bn) | 112.0 | 101.8 | 132.2 | [E031] |
| Gross margin (%) | 46.9 | 68.8 | 59.7 | [E031] |
| Operating margin (%) | 32.0 | 45.6 | 32.0 | [E031] |
| Net margin (%) | 26.9 | 36.1 | 32.8 | [E031] |
| R&D as % of revenue | 8.3 | 11.5 | 15.2 | [E031] |
| Current ratio | 0.89 | 1.35 | 2.01 | [E030] |
| Debt to equity | 1.23 | 0.13 | 0.12 | [E030] |

Definitions / formulas:
- Latest fiscal year = maximum fiscal_year in income_statements (period_type='FY'); same year in balance_sheets.
- Fiscal year end = period_end of that fiscal year.
- Revenue growth (%) = 100 x (revenue - revenue of the year before) / revenue of the year before (LAG over fiscal_year).
- Revenue increase (USD bn) = (revenue - revenue of the year before) / 1e9.
- Gross margin (%) = gross_profit / revenue; where gross_profit is NULL (GOOGL) = (revenue - cost_of_revenue) / revenue.
- Operating margin (%) = operating_income / revenue.
- Net margin (%) = net_income / revenue.
- R&D as % of revenue = research_and_development / revenue.
- Current ratio = total_current_assets / total_current_liabilities.
- Debt to equity = total_debt / stockholders_equity.
- Money rounded to USD bn with 1 decimal, percentages 1 decimal, ratios 2 decimals, all in SQL.
- Evidence: income-statement rows from [E031]; balance-sheet ratio rows from [E030].

## Findings
- All three companies have FY2025 as their latest fiscal year, but fiscal year ends differ: AAPL 2025-09-27, MSFT 2025-06-30, GOOGL 2025-12-31 [E031].
- AAPL is the largest by revenue at $416.2 bn [E031], ahead of GOOGL at $402.8 bn [E031] and MSFT at $281.7 bn [E031].
- GOOGL grew fastest at 15.1% [E031], just ahead of MSFT at 14.9% [E031]; AAPL grew 6.4% [E031]. GOOGL also added the most revenue in dollars, $52.8 bn [E031], versus MSFT $36.6 bn [E031] and AAPL $25.1 bn [E031].
- MSFT is the most profitable on margins: gross margin 68.8% [E031], operating margin 45.6% [E031] and net margin 36.1% [E031], ahead of GOOGL (59.7% [E031], 32.0% [E031], 32.8% [E031]) and AAPL (46.9% [E031], 32.0% [E031], 26.9% [E031]); GOOGL has the largest net income at $132.2 bn [E031] versus AAPL $112.0 bn [E031] and MSFT $101.8 bn [E031].
- GOOGL spends most on R&D relative to revenue at 15.2% [E031] (MSFT 11.5% [E031], AAPL 8.3% [E031]); on the balance sheet GOOGL has the highest current ratio at 2.01 [E030] and the lowest debt to equity at 0.12 [E030], while AAPL carries the highest debt to equity at 1.23 [E030] and a current ratio of 0.89 [E030] (MSFT 1.35 [E030] and 0.13 [E030]).
