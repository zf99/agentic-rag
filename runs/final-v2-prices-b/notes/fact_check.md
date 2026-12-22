# Fact check of /report.md

Deterministic pass: check_report returned CLEAN (1132 figures supported, 64 quotations verbatim, 86 ids) — no figure/quotation/heading/layout problem found there.

## Summary, comparison and change figures
- Summary revenue, growth, FY ends (478.8 / 331.8 / 402.8; 15.1 / 17.8 / 15.1; 2026-09-26 / 2026-06-30 / 2025-12-31) — OK, E174, E541.
- Margins ranking and net income (67.9/46.8/40.3; 133.7 vs 132.2 & 132.2) — OK, E174.
- CapEx and CapEx % of revenue (9.0/1.9%, 115.9/34.9%, 91.4/22.7%) — OK, E174, E263, E046, E225.
- FCF and FCF margin (136.1/28.4%, 73.3/18.2%, 67.0/20.2%) — OK, E174.
- "AAPL added the most revenue in dollars, 62.7 USD bn" — OK, computed 478.834-416.161 = 62.7 bn (E541); GOOGL 52.8 and MSFT 50.1 also OK.
- "Since FY2019" multiples (CapEx 8.33x/3.88x/0.86x; revenue 2.64x/2.49x/1.84x; net income 2.39x/3.41x/3.85x) — OK, E175.
- Segment/region growth claims (iPhone 21.2% & 53.1%; Greater China 28.0% > RoAP 18.3% > Europe 14.9%; MSFT Intelligent Cloud 29.7% & 41.5%, PBP 15.9%, MPC -1.1%; Google Cloud 35.8% & 14.6%; APAC 19.1% > Other Americas 17.1% > EMEA 14.7%) — OK, E333, E334, E131, E224, E223.
- Share reclassification: no sentence or table mixes MSFT pre-August-2024 and current segment figures; prior-basis table standalone, no derived columns — OK, E130, E545.
- Limits section (FY coverage, GOOGL one year behind, XBRL-only earliest years, segment change, single price source, no forecast) — OK, E174, E543.

## Earnings and price section
- Prices descriptive only, no cause, no forecast; price cutoff 2026-12-21 and single source (Yahoo Finance chart API v8) stated — OK, E047, E543.
- 32 regular releases per company since 2019, all filed after close, so reaction day = next trading day matches "first trading day after the release was filed" — OK, E542, E544, E039.
- Annual returns table and prose (GOOGL 66.0% in 2025; 2026 partial 26.2 / -4.4 / -7.0; SPY 8.5, QQQ 10.9) — OK, E040.
- Mean absolute earnings-day moves 3.3 / 4.0 / 5.4 vs 1.3 / 1.3 / 1.4 on all days; days up/down 15/17, 16/16, 17/15 — OK, E039, E038.

## Problems
1. AAPL "Management on AI" bullet 1: the clause "without naming artificial intelligence as a product line" is a claim about what the FY2023 filing does not say and is not backed by the adjacent quotation (E366 only gives the Item 1 business description); the FY2023 10-K text was not searched elsewhere in the report — PROBLEM.
2. AAPL "Management on AI" bullet 2: "FY2023 technology spending was disclosed only as aggregate R&D" — the "only" claim about what the filing does not break out is not backed by the adjacent quotation (E375), and the quotation says "driven primarily by", so "attributed to headcount" drops the qualifier — PROBLEM.
