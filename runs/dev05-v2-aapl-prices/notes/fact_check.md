# Fact check — /report.md (Apple, AAPL)

check_report: CLEAN (419 figures supported, 17 quotations verbatim, 47 evidence ids).

## Checked items

- Summary figures (revenue, growth, net income, EPS, segment/region shares, margins, debt, FCF, buybacks, returns): match E079, E080, E081, E082, E083, E084, E026 — OK.
- Revenue/growth table FY2019–FY2026 (revenue, growth, operating income, net income, net income growth, EPS): matches E079 — OK.
- Segment table FY2025/FY2026 and segment history FY2021–FY2026: match E084/E085; segments sum exactly to consolidated revenue for FY2021 and FY2026 (E194, E195) — OK.
- Regional table FY2025/FY2026 and regional history FY2021–FY2026: match E081/E086; regions sum exactly to revenue (E195) — OK.
- Profitability table and prose (37.8%/24.6%/6.2% FY2019 → 48.8%/33.0%/9.6% FY2026): matches E082 — OK.
- Balance sheet table and prose (total debt 102.1 → 78.1, equity 112.1, D/E 0.70, current ratio 1.02): matches E083 — OK.
- Cash flow table and prose (OCF 145.1, capex 9.0 = 1.9%, FCF 136.1, buybacks 86.4, dividends 15.7): matches E080 — OK.
- Year-over-year narrative paragraph: every change and level re-checked against E079/E080/E082/E083 — OK.
- Segment-driver bullets FY2023–FY2026 and "what the latest filing says differently": each statement matches its quotation (company, year, direction), E057, E158, E059, E060, E061 (context confirmed on p. 24 as the Rest of Asia Pacific paragraph, E193), E032, E093, E029, E087, E133, E030, E042, E037, E039, E066, E148, E151, E146, E184, E186, E143, E089, E040, E070, E067, E094 — OK.
- AI/investment bullets: E052, E122, E118, E035, E092 (AI context on p. 9 confirmed, E198), E040, E070, E189, E147 ($89.7 bn obligations), E150 ($136.9 bn cash + securities) — OK.
- Risks quotes (E094, E185, E088) are Item 1A risk factors — OK.
- Annual return table and prose: 2025 AAPL 9.1% < QQQ 20.8% < ... SPY 17.7%; 2026 partial 26.2% > QQQ 10.9% > SPY 8.5%; 2022 the only all-negative year; cutoff 2026-12-21 and is_partial=1 (E026, E197) — OK.
- Earnings-release table and prose: 32 regular releases, 15 up / 17 down, mean |move| 3.3%, max +10.5%, min -7.4%, all-day mean 1.3% over 2004 days (E025, E024); all 32 AAPL regular releases are after_close, so the reaction day is indeed the first trading day after the release (E192) — OK.
- Price section gives no cause, ties no move to a reported result, predicts nothing; cutoff and single source stated — OK.
- Limits: XBRL-only years match value_provenance (balance sheets FY2019–FY2021, cash flows and income statements FY2019–FY2020, E196) — OK.
- No rating, price target, forecast or valuation measure; no causal claim beyond what the filings state — OK.

## Problem

- PROBLEM (boilerplate about a segment change that is not Apple's): the report twice states that no segment revenue table before "the August 2024 change" was supplied and that segment figures are not comparable across it — "No table of segment revenue before the August 2024 change was supplied by the analyst; where segment definitions differ before that change the figures are not comparable across it, and none is shown here." (section Growth and mix) and "Segment definitions: no table of segment revenue before the August 2024 change was supplied; where segment definitions changed, figures across the change are not comparable, and no comparison across it is made here." (Limits of this report). The August 2024 segment redefinition is Microsoft's; Apple's segment composition did not change. Evidence: segment_revenue_prior_basis holds no AAPL rows, and Apple's segment totals reconcile exactly to consolidated revenue in FY2021 as well as FY2026 (E194, E195). So the statement is false for Apple and contradicts the report's own FY2021–FY2026 segment history table, which is a valid six-year trend. Fix: delete both sentences (or replace with a note that Apple's segment composition was unchanged over FY2021–FY2026).
