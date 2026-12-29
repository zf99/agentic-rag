# Fact check — /report.md

check_report: CLEAN (480 figures supported, 61 quotations verbatim, 76 evidence ids). No deterministic problems.
Semantic review done below; 4 PROBLEMS found.

- Deterministic checks (figures, quotations, SQL reruns, headings, wording) — check_report returned CLEAN. OK
- AAPL financial table (revenue, growth, op income, net income, NI growth, EPS) vs E042 — all rows match. OK (E042)
- AAPL segment table vs E040 and region table vs E043 — values, growth rates and shares all match. OK (E040, E043)
- AAPL balance-sheet table vs E044 — all rows match (current ratio, debt/equity included). OK (E044)
- MSFT financial table vs E037, segment table vs E039, region table vs E038, profitability vs E035, balance sheet vs E036 — all match. OK (E037, E039, E038, E035, E036)
- GOOGL financial table vs E028, segment table vs E029, region table vs E030, balance sheet vs E032 — all match. OK (E028, E029, E030, E032)
- Cross-company table vs E008 (revenue, growth, increase, net income, margins, R&D, current ratio, debt/equity) — all match E008. OK (E008)
- Summary bullets vs E042/E040/E037/E039/E035/E008/E028/E029 — company, fiscal year, metric and direction correct; "Apple largest by revenue", "MSFT highest margins", "GOOGL fastest growth / most net income / highest current ratio", "AAPL D/E 1.23 highest" all hold. OK (E008)
- Quotation-to-claim pairing (Apple AI/R&D/capex/commitments, MSFT AI/datacenters/cloud margin/investing cash flows, GOOGL AI/R&D/Gemini/TPU/capex/commitments/YouTube) — each sentence is supported by the quotation next to it; attributed drivers only, no analyst forecast/rating/price target. OK (E107, E266, E261, E112, E072, E077, E094, E061, E062, E247)
- Data limits (FY2023-FY2025, no FY2023 10-K, differing fiscal year ends, Apple "Americas" not US, GOOGL gross-profit line absent, hedging reconciliation item, MSFT two geographic lines) — stated. OK (E008)
- PROBLEM 1: Alphabet gross margin. "Gross margin ... slipped from 43.4% [E031] in FY2023 to 40.3% [E031] in FY2025" and the Gross margin column of the Alphabet profitability table (43.4 / 41.8 / 40.3) are cost of revenue as % of revenue, not gross margin. Correct gross margin = (revenue - cost of revenue)/revenue = 56.6% (FY2023), 58.2% (FY2024), 59.7% (FY2025), i.e. it EXPANDED each year ('rose'), and it matches the 59.7% in the cross-company table. Cause: E031's SQL subtracts cost of revenue twice when gross_profit is NULL. Fix evidence: E269. PROBLEM (E031, E269)
- PROBLEM 2: Cross-company text "Microsoft the lowest debt to equity at 0.13 [E008] alongside Alphabet's 0.12 [E008]" — Alphabet (0.12) is the lowest; Microsoft (0.13) is second. Ranking by E270: GOOGL 0.12, MSFT 0.13, AAPL 1.23. PROBLEM (E270, E008)
- PROBLEM 3: Apple "Margins improved in each of the three years" — gross (44.1->46.2->46.9) and operating (29.8->31.5->32.0) rose every year, but net margin fell from 25.3% in FY2023 to 24.0% in FY2024 before rising to 26.9% in FY2025 (consistent with the report's own "net income fell 3.4% in FY2024"). PROBLEM (E272, E041)
- PROBLEM 4: GOOGL "total debt rose from $13.0 billion [E032] in FY2023 to $12.0 billion [E032] in FY2024 and then $49.1 billion [E032] in FY2025" — debt FELL by $1.0 bn in FY2024 (13.0 -> 12.0) and only then rose. PROBLEM (E271, E032)
