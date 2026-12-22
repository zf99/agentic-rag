# Fact check of /report.md

## Deterministic checks
- check_report: CLEAN (1175 figures supported, 44 quotations verbatim, 100 evidence ids).

## Figures and tables re-derived independently
- Cross-company latest-year table (revenue, growth, margins, current ratio, debt/equity, capex, capex %, FCF, FCF margin) vs E321 — OK.
- Cross-company FY2019 base table (multiples, capex multiples, FCF) vs E320 — OK.
- Latest-year revenue increase: AAPL 62.673 -> 62.7, MSFT 50.115 -> 50.1, GOOGL 52.818 -> 52.8 (E515) — OK.
- AAPL tables (E160, E165, E162, E167, E161, E163, E159, E166) — OK, every cell matches.
- MSFT tables (E190, E192, E193, E186, E194, E191, E187, E188, E189) — OK; prior-basis segment table kept separate, no trend/growth across the Aug-2024 change.
- GOOGL tables (E113, E111, E112, E110, E168, E195) — OK; Hedging row labelled as reconciliation item and stated to sum to consolidated revenue.
- Annual total return table and earnings-release table vs E048, E046, E047 — OK; orderings stated in sentences match.
- Earnings-release timings: all 96 regular releases are after_close (E516), so "one-day move after the release" = next trading day — OK.

## Summary and comparison sentences (metric / year / direction)
- Summary bullets on revenue, growth, margins ranking, capex, FCF, FY2019 multiples, 2025 and 2026-to-cutoff returns, release-day moves vs all trading days — OK (E321, E320, E048, E046).
- Company sections: growth, margins, balance sheet, cash-flow sentences all agree with the report's own tables — OK.
- Segment/region commentary for AAPL, MSFT, GOOGL checked against E127, E424, E292, E071, E269, E144–E147, E095, E376, E375, E380, E282, E280, E080, E081, E102, E398, E101, E055, E334, E057, E352, E353, E452, E459, E457, E510 — OK.
- Management/AI bullets and risk quotes checked against E122, E068, E408, E090, E422, E063, E265, E252, E148, E092, E336, E093, E094, E169, E171, E370, E134, E311, E075, E403, E107, E105, E170, E106, E304, E393, E397, E328, E050, E358, E351, E507, E455, E458, E502, E492, E126, E260, E232, E244, E234, E444, E491 — OK.
- Share-price section: describes only, no cause, no tie to reported results, no forecast; cutoff 2026-12-21 and single source stated (E047) — OK.
- Limits stated: years covered, GOOGL one fiscal year behind, MSFT segment change — OK.
- Heading/table layout and rating/forecast wording — passed deterministic check.

## PROBLEMS
1. Cross-company paragraph: "since FY2019 Microsoft's capital expenditure is up 8.33x [E320] versus 3.88x at Alphabet [E320] and 0.86x at Apple [E320]." PROBLEM — "is up" is carried over to Apple, but 0.86x is a decrease (10.5 -> 9.0 USD bn, E320/E166). The summary bullet states it correctly ("but was 0.86x at Apple"). Evidence: E320.
2. Apple, "Management on AI and investment": "the growth in research spending is attributed to headcount only: 'The year-over-year growth in R&D expense in 2023 was driven primarily by increases in headcount-related expenses.'" PROBLEM — the quotation says "primarily", not "only"; the adjacent quotation does not support the word "only". Evidence: E422.
3. Apple, "Year-over-year changes": "Revenue moved from 383.3 USD bn in FY2023 to 391.0 USD bn in FY2024, 416.2 USD bn in FY2025 and 478.8 USD bn in FY2026 [E160], with net income at 93.7, 112.0 and 132.2 USD bn over the same three years [E160]." PROBLEM — four years are listed but only three net-income values; 93.7 is FY2024, FY2023 net income is 97.0 USD bn (E160). "the same three years" mis-maps the figure to FY2023.
4. GOOGL, "Management on AI and investment": "FY2025 also discloses data-centre lease commitments not yet commenced and two large acquisitions: 'In 2025, we entered into definitive agreements to acquire Wiz ... and Intersect ...'" PROBLEM — the adjacent quotation (E458) covers only the two acquisitions, not the uncommenced data-centre lease commitments. Evidence: E458.
