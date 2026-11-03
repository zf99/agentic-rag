-- Run from the project root:
-- sqlite3 -readonly -header -column data/financials.db < queries/dev_sql.sql
.bail on
.print 'q_008: Microsoft FY2025 US revenue percentage'
SELECT i.company_ticker, i.fiscal_year,
       g.revenue AS us_revenue_usd, i.revenue AS total_revenue_usd,
       ROUND(100.0 * g.revenue / NULLIF(i.revenue, 0), 1) AS us_revenue_pct
FROM income_statements AS i
JOIN geographic_revenue AS g
  ON g.company_ticker = i.company_ticker
 AND g.period_end = i.period_end AND g.period_type = i.period_type
WHERE i.company_ticker = 'MSFT' AND i.fiscal_year = 2025
  AND i.period_type = 'FY' AND g.region = 'United States';

.print 'q_011: Revenue growth ranking (first row is the answer)'
-- Compute LAG before selecting the latest year; otherwise the prior row is lost.
WITH annual AS (
    SELECT company_ticker, fiscal_year, revenue,
           LAG(fiscal_year) OVER w AS previous_fiscal_year,
           LAG(revenue) OVER w AS previous_revenue,
           ROW_NUMBER() OVER (
               PARTITION BY company_ticker ORDER BY fiscal_year DESC
           ) AS latest_rank
    FROM income_statements
    WHERE period_type = 'FY'
    WINDOW w AS (PARTITION BY company_ticker ORDER BY fiscal_year)
)
SELECT company_ticker, previous_fiscal_year, fiscal_year,
       previous_revenue, revenue,
       ROUND(100.0 * (revenue - previous_revenue)
             / NULLIF(previous_revenue, 0), 3) AS growth_pct
FROM annual
WHERE latest_rank = 1
ORDER BY 1.0 * (revenue - previous_revenue)
         / NULLIF(previous_revenue, 0) DESC, company_ticker;

.print 'q_018: Latest current ratio ranking (first row is the answer)'
WITH annual AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY company_ticker ORDER BY fiscal_year DESC
    ) AS latest_rank
    FROM balance_sheets
    WHERE period_type = 'FY'
)
SELECT company_ticker, fiscal_year,
       total_current_assets, total_current_liabilities,
       ROUND(1.0 * total_current_assets
             / NULLIF(total_current_liabilities, 0), 4) AS current_ratio
FROM annual
WHERE latest_rank = 1
ORDER BY 1.0 * total_current_assets
         / NULLIF(total_current_liabilities, 0) DESC, company_ticker;

.print 'q_022: Largest revenue increase, with segment contributions in USD'
WITH annual AS (
    SELECT *,
           LAG(fiscal_year) OVER w AS previous_fiscal_year,
           LAG(revenue) OVER w AS previous_revenue,
           ROW_NUMBER() OVER (
               PARTITION BY company_ticker ORDER BY fiscal_year DESC
           ) AS latest_rank
    FROM income_statements
    WHERE period_type = 'FY'
    WINDOW w AS (PARTITION BY company_ticker ORDER BY fiscal_year)
), winner AS (
    SELECT *, revenue - previous_revenue AS total_increase_usd
    FROM annual
    WHERE latest_rank = 1 AND previous_revenue IS NOT NULL
    ORDER BY total_increase_usd DESC, company_ticker
    LIMIT 1
), segments AS (
    -- Include segment names appearing in either year, so that missing
    -- comparatives remain visible instead of silently disappearing in a join.
    SELECT s.segment_name FROM segment_revenue s JOIN winner w
      ON s.company_ticker = w.company_ticker AND s.period_type = 'FY'
     AND s.fiscal_year IN (w.previous_fiscal_year, w.fiscal_year)
    GROUP BY s.segment_name
)
SELECT w.company_ticker, w.previous_fiscal_year, w.fiscal_year,
       w.previous_revenue, w.revenue, w.total_increase_usd,
       n.segment_name,
       CASE WHEN n.segment_name = 'Hedging gains (losses)'
            THEN 'reconciliation' ELSE 'business' END AS contribution_type,
       p.revenue AS segment_previous_usd, c.revenue AS segment_current_usd,
       c.revenue - p.revenue AS segment_increase_usd
FROM winner w CROSS JOIN segments n
LEFT JOIN segment_revenue p
  ON p.company_ticker = w.company_ticker AND p.period_type = 'FY'
 AND p.fiscal_year = w.previous_fiscal_year AND p.segment_name = n.segment_name
LEFT JOIN segment_revenue c
  ON c.company_ticker = w.company_ticker AND c.period_type = 'FY'
 AND c.fiscal_year = w.fiscal_year AND c.segment_name = n.segment_name
ORDER BY contribution_type, segment_increase_usd DESC;

.print 'Validation: absolute revenue growth for all three companies'
WITH annual AS (
    SELECT company_ticker, fiscal_year, revenue,
           LAG(revenue) OVER (
               PARTITION BY company_ticker ORDER BY fiscal_year
           ) AS previous_revenue,
           ROW_NUMBER() OVER (
               PARTITION BY company_ticker ORDER BY fiscal_year DESC
           ) AS latest_rank
    FROM income_statements WHERE period_type = 'FY'
)
SELECT company_ticker, fiscal_year, revenue - previous_revenue AS increase_usd
FROM annual WHERE latest_rank = 1 ORDER BY increase_usd DESC;

.print 'Validation: segment totals vs consolidated revenue (residual must be zero)'
SELECT i.company_ticker, i.fiscal_year, i.revenue AS consolidated_usd,
       SUM(CASE WHEN s.segment_name <> 'Hedging gains (losses)'
                THEN s.revenue ELSE 0 END) AS business_subtotal_usd,
       SUM(CASE WHEN s.segment_name = 'Hedging gains (losses)'
                THEN s.revenue ELSE 0 END) AS hedging_usd,
       SUM(s.revenue) AS including_hedging_usd,
       i.revenue - SUM(s.revenue) AS residual_usd
FROM income_statements i
JOIN segment_revenue s
  ON s.company_ticker = i.company_ticker
 AND s.period_end = i.period_end AND s.period_type = i.period_type
WHERE i.period_type = 'FY'
GROUP BY i.company_ticker, i.fiscal_year, i.period_end, i.revenue
ORDER BY i.company_ticker, i.fiscal_year;
