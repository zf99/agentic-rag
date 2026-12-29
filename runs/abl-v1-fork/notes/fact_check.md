# Fact check of /report.md

Deterministic check (check_report): CLEAN — 459 figures supported, 70 quotations verbatim on cited page, 97 evidence ids cited. Not re-checked.

## Semantic checks

- Summary ranking claims (largest revenue, fastest growth, largest dollar increase, margin leader, R&D intensity, liquidity/leverage): all agree with the cross-company table and with [E031], [E030] — OK [E031] [E030]
- Summary fiscal year ends AAPL 2025-09-27, MSFT 2025-06-30, GOOGL 2025-12-31 — OK [E031]
- AAPL growth/mix: 391.0 -> 416.2, +6.4% after 2.0%, net income 93.7 -> 112.0; Services 26.2% second largest after iPhone, +13.5%; Greater China the only declining region (-3.8%); geographic reportable segments in filings — OK [E033] [E036] [E032] [E089]
- AAPL profitability and balance sheet sentences (44.1 -> 46.9 gross, 29.8 -> 32.0 operating, 8.3 R&D, 26.9 net; equity 57.0 -> 73.7, debt 96.7 -> 90.7, D/E 1.70 -> 1.23, current ratio below 1.0 every year) — OK [E035] [E034]
- AAPL AI/investment bullets: all statements match the quotations beside them (Apple Intelligence FY2024 [E102]; AI as risk factor FY2025 [E196]; capex payments 12,715 / 9,447 / 10,959 [E264]; R&D driver [E098]; obligations [E190]; liquidity [E193]; leases [E107]; buyback [E218]; channel split 40/60 [E270]) — OK
- AAPL year-over-year: FY2024 "iPhone relatively flat" vs FY2025 iPhone growth 4.2% contrast is right; channel split 38/62 -> 40/60; cash 140.8 -> 132.4; AI framing change — OK [E109] [E036] [E293] [E270] [E227] [E193] [E102] [E196]
- MSFT growth/mix: 245.1 -> 281.7, +14.9% after 15.7%; Intelligent Cloud fastest +21.5%; PBP largest 42.9%; US 51.3% and +15.9% vs Other countries +13.9%; segment reconciliation difference 0.0 in all years — OK [E075] [E044] [E042] [E045]
- MSFT profitability/balance sheet sentences (41.8 -> 45.6 operating, 34.1 -> 36.1 net, gross 69.8 -> 68.8, R&D 12.8 -> 11.5; assets 412.0 -> 619.0, equity 206.2 -> 343.5, debt 47.2 -> 43.2 = -8.5% so "declined slightly" is right; current ratio 1.77 -> 1.27 -> 1.35, D/E 0.23 -> 0.13) — OK [E039] [E040] [E299]
- MSFT year-over-year: "Intelligent Cloud added the most revenue in dollars, $18.8 billion, ahead of $14.0 billion for PBP" is correct within the segment dimension (MPC +3.8) [E079]; note the US region (+19.8) added more than any segment, but the sentence scopes the claim to segments — acceptable; MSFT Cloud 168.9 (+23%) vs 137.4 (+23%) — OK [E079] [E057] [E274]
- MSFT segment composition change (Aug 2024) stated in year-over-year section and in the limits — OK [E255]
- GOOGL growth/mix: 350.0 -> 402.8, +15.1% after 13.9%; Cloud fastest +35.8%, Services 85.1% and +12.4%, Other Bets -6.7%; APAC fastest +19.1%, US largest 48.2% — OK [E028] [E037] [E038]
- GOOGL profitability/balance sheet sentences (gross 56.6 -> 59.7, net 24.0 -> 32.8, operating 32.1 -> 32.0, R&D 14.1 -> 15.2; assets 402.4 -> 595.3, equity 283.4 -> 415.3, debt 12.0 -> 49.1, D/E 0.04 -> 0.12, current ratio 2.01, cash 30.7; gross_profit NULL confirmed so the stated definition is right) — OK [E025] [E027]
- GOOGL hedging gains (losses) appears as a reconciliation row in both the segment and the regional evidence — OK [E037] [E038] [E298]
- GOOGL AI/investment bullets and year-over-year drivers match their quotations (E138, E141, E146, E140, E243, E181, E053, E183, E052, E175, E048, E074, E147, E133) — OK
- Risks section: every Item 1A quotation is verified and labelled with the right company and filing year; 3 per company — OK
- Limits: data range FY2023-FY2025, FY2022 absent for FY2023 growth (confirmed min fiscal_year 2023) [E298]; fiscal year ends differ; segment definitions differ and changed at MSFT; gross margin definition for GOOGL; no prices/valuation; no causes asserted — OK
- No buy/sell/hold view, no price target, no forecast; forward statements are all attributed quotations from filings — OK
- "capital expenditure nearly doubled" (GOOGL latest-filing paragraph): 2024 -> 2025 capex is 52.5 -> 91.4, i.e. +74.1% (1.74x), not "nearly doubled" — PROBLEM [E299] [E050] [E073]
- Summary bullet framing "Alphabet and Microsoft both describe rising capital spending tied to AI infrastructure" next to Microsoft's $32.1 billion construction commitment: that commitment fell 9.3% from $35.4 billion at June 30, 2024, so the figure cited does not evidence rising capital spending — PROBLEM [E299] [E205] [E158]
