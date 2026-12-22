# Fact-check notes — /report.md (draft equity research, AAPL / MSFT / GOOGL, FY2023-FY2025)

## Deterministic layer
- check_report: CLEAN — 707/707 figures supported by cited ids, 75/75 quotes verbatim on cited page, 111 evidence ids, no rating/price-target/forecast wording, headings present. [no id] OK

## Figures re-derived from the database (all OK)
- Income statement lines FY2023-FY2025 for all three companies [E381]; balance sheet lines [E382].
- Cross-company comparison table and supplementary table (revenue, growth, increase, net income, margins, R&D %, current ratio, D/E, FY2024/FY2023 revenue, EPS, assets, equity, cash, debt) [E255], [E270] OK
- Apple revenue/EPS table, segment table, region table, margin table, balance sheet, YoY changes, margin pp changes [E042],[E043],[E044],[E038],[E041],[E140],[E141],[139] OK
- Apple FY2023-FY2025 product-line levels (200.6 / 85.2 / 39.8 / 29.4 / 28.3) reconcile to FY2023 revenue 383.3 [E141] OK
- Microsoft segment table, region table, margin table, balance sheet, YoY table, FY2024 segment changes [E064],[E065],[E063],[E062],[E060],[E119],[E120],[E151],[E061] OK (IC +14.5/+18.8; PBP +12.7/+14.0; MPC +6.0/+3.8; debt -2.3/-1.8 rounds correctly)
- Microsoft gross-margin pp change -0.9 in FY2025 is correct on unrounded values (69.764% -> 68.824% = -0.94pp) [E120] OK
- Alphabet segment table, region table, margin table, balance sheet, derived gross profit, YoY tables [E146],[E147],[E148],[E149],[E157],[E256],[E299],[E224],[E253] OK
- Segment/geographic rows sum exactly to consolidated revenue FY2023-FY2025 for GOOGL [E157] and MSFT [E150] OK
- Prose figures agree with the report's own tables everywhere (summary, per-company sections, comparison section); rankings and directions checked (Services fastest AAPL line 13.5%; IC fastest MSFT 21.5%; Cloud fastest GOOGL both years; Apple largest revenue; Alphabet fastest growth and largest dollar increase; MSFT best on all three margins) OK

## Quotations / filing statements (all verified verbatim by check_report; read for context)
- AAPL: E096, E085, E090, E095, E233, E097, E089, E260, E094, E177, E319, E080, E082, E092, E231, E367 OK — each quotation supports the sentence it sits in.
- MSFT: E048, E067, E047, E066, E068, E282, E050, E049, E070, E073, E279, E183, E278, E072, E162, E163, E071, E190, E191, E159, E194, E271, E045, E281, E195, E193, E075, E311, E300, E074 OK.
- GOOGL: E109, E108, E127, E364, E107, E125, E110, E134, E111, E128, E112, E130, E113, E210, E207, E360, E137, E129, E131, E114, E116, E115, E349, E246, E247, E245 OK.
- Page-only citations checked against their evidence records: E163/E071 (Intelligent Cloud wording "can power" vs "power"), E190, E207/E360 (identical segment description), E134, E319, E096 — all consistent with the sentences they support.
- Forward-looking wording in the draft is always a quotation attributed to the filing (E049, E070, E073, E112, E128); no report-level forecast, rating or price target found. OK
- No causal claim beyond the filings: every driver statement is either a quotation or hedged as filing language. OK
- Data limits stated: FY2023-FY2025 database, no FY2023 10-K, no FY2023 growth, non-aligned fiscal year ends, AAPL "Americas" not US, MSFT two-region split, GOOGL gross profit derived, AAPL segment rows are product lines, MSFT and GOOGL segment changes, no cash-flow/dividend/buyback data. OK

## Problems
1. MSFT section, Profitability: "Profit levels are in the 'Revenue and growth' table above: gross profit of $193.9 billion and operating income of $128.5 billion in FY2025 [E062]." PROBLEM — the Microsoft "Revenue and growth" table has no gross profit row (columns: Revenue, Revenue growth, Operating income, Net income, Net income growth, Diluted EPS). Gross profit $193.9bn exists only in E062. [E062] PROBLEM
2. MSFT section, Management on AI and investment, capex bullet: "the FY2024 filing attributes part of the rise to 'a $16.4 billion increase in additions to property and equipment.' (MSFT FY2024 10-K, p. 49) [E046]" PROBLEM — quotation out of context: the cited filing sentence explains the $74.3bn increase in cash used in investing (to $97.0bn), not the rise in capital spending; read in the capex bullet it becomes circular, since $16.4bn is itself the capex increase (44,477 - 28,107). [E046] PROBLEM
3. Risks and limitations, "Items not obtained: ... segment-level profit data for any company ..." PROBLEM — contradicted by the report's own Alphabet section, which quotes "Other Bets operating loss increased $3.1 billion from 2024 to 2025." (GOOGL FY2025 10-K, p. 39) — segment-level profit data from the FY2025 filing. Should read "segment-level profit data in the database for any company". [E349] PROBLEM
4. GOOGL section, Management on AI, R&D bullet: "the company states it has 'have invested more than $200 billion in research and development in the last five years in support of these efforts'" PROBLEM (minor) — quote spliced after "it has", yielding "it has have invested"; quote from "invested more than $200 billion ..." or drop "it has". [E107] PROBLEM
