# Fact-check notes on /report.md

## Deterministic pass
- check_report: CLEAN (1032 figures supported, 93 quotations verbatim, 115 evidence ids). No listed problems. -> OK

## Main claims looked up (get_evidence)
- Summary figures AAPL FY2026 (478.8 / 15.1 / 132.2 / iPhone 53.1% / 21.2%): E074, E206 match. -> OK
- Summary figures MSFT FY2026 (331.8 / 17.8 / net margin 40.3): E074, E104 match; 17.8 is the highest of the three latest-year growth rates. -> OK
- Summary figures GOOGL FY2025 (402.8 / 15.1; Cloud 35.8%, 14.6% of revenue): E074, E068 match. -> OK
- Summary CapEx and FCF (115.9/34.9, 91.4/22.7, 9.0/1.9; FCF 136.1/28.4, 67.0/20.2, 73.3/18.2): E074 matches all twelve cells. -> OK
- Summary leverage/liquidity (AAPL 0.70x D/E, 1.02 current ratio, highest leverage / thinnest liquidity; GOOGL most liquid 2.01): E074, E202, E105, E066 match. -> OK
- Summary AI statements: E169 (AAPL FY2026 R&D -> AI infrastructure), E313 (MSFT FY2026 10-K p.66, $34.6bn construction commitments), E372 (GOOGL FY2025, 2026 infra step-up) all quote what the sentences attribute. -> OK
- Alphabet one fiscal year behind (latest FY2025 ended 2025-12-31, no FY2026 report): E074 fy_end 2025-12-31; stated in summary, comparison section and limits. -> OK

## Tables re-derived from the cited SQL results
- AAPL income statement, profitability, balance sheet, cash flow tables vs E204, E203, E202, E208: every cell matches. -> OK
- AAPL segment/region current-year tables vs E206, E205 and history tables vs E207, E209: every cell matches; growth cells re-derived from raw values in E528 (Services 12.96->13.0, Americas 11.06->11.1 are correct rounding). -> OK
- MSFT income statement, profitability, balance sheet, cash flow tables vs E106, E104, E105, E107: every cell matches. -> OK
- MSFT current-composition segment tables vs E164, E165 (FY2023-FY2026) and prior-basis table vs E167 (FY2021-FY2024); regions vs E166, E168: every cell matches. -> OK
- MSFT prior-basis table kept separate and labelled "Not comparable"; no trend or growth rate mixes the two bases (current-composition FY2023 restated 72.9/94.2/44.8 reconciles to 211.9; prior basis kept out of the YoY section). -> OK
- GOOGL income statement, profitability, balance sheet, cash flow tables vs E067, E071, E066, E070 and history tables vs E065, E072: every cell matches; hedging line shown as reconciliation item only. -> OK
- AAPL gross_profit availability claim "all 8 fiscal years" backed by E335 (n_years 8, n_null 0). -> OK

## Prose arithmetic and rankings (run_sql / E073 / E074 / E527)
- Cross-company comparison table (latest FY, revenue growth, revenue increase, margins, capex %, FCF, ratios): E074 matches. -> OK
- "Change since FY2019" table and prose (revenue multiples 1.84/2.64/2.49, net income multiples 2.39/3.41/3.85, capex multiples 0.86/8.33/3.88, capex % 4.0/11.1/14.5 to 1.9/34.9/22.7, FCF 58.9/38.3/31.0 to 136.1/67.0/73.3): E073 matches. -> OK
- Ranking sentences: Microsoft fastest growth 17.8% vs 15.1% both AAPL and GOOGL; Apple largest revenue 478.8 and largest dollar increase 62.7 vs 52.8 GOOGL and 50.1 MSFT; Microsoft most profitable on every margin line; GOOGL net margin 32.8 > AAPL 27.6; Apple highest leverage / lowest current ratio. All confirmed by E527, E074. -> OK
- Segment/region rankings in prose (iPhone largest 53.1%; Americas largest 41.4%; Greater China fastest 28.0%; Intelligent Cloud fastest 29.7% and MPC only decliner -1.1%; US 51.5%; Google Cloud fastest 35.8% / 14.6%; Google Services 85.1% / 12.4%; APAC fastest 19.1%; US largest 48.2%) agree with E206, E205, E164, E166, E068, E069. -> OK
- Direction words in every YoY sentence (rose/fell/declined/eased/flat) agree with E204/E208, E106/E107, E067/E070, E066, E207. -> OK
- "8 years" / "eight years shown" R&D intensity superlatives (AAPL 9.6 highest, MSFT 10.7 lowest) agree with E203, E104. -> OK

## Filing statements and quotations (semantics)
- Every "the filing says / does not say" sentence is followed by the quotation that supports it (AAPL FY2023-FY2026, MSFT FY2023-FY2026, GOOGL FY2023-FY2025 bullets; "What the latest filing says differently" bullets; risks bullets). Spot-read E211, E214, E333, E051, E169, E372, E370, E313: the quoted text supports the claim made about it (e.g. AI named among legal/regulatory exposures in FY2023; Character licence payment; $34.6bn construction commitments). -> OK
- Quoted dollar amounts in narrative match the report's own tables (e.g. GOOGL capex $31.5bn/$32.3bn/$52.5bn/$91.4bn = E070; MSFT revenue increase $13.6bn/$33.2bn/$36.6bn/$50.1bn = E106; GOOGL Cloud +$6.8bn/$10.1bn/$15.5bn = E065). -> OK
- No rating, price target or forecast in the report's own voice; forward-looking statements are quotations attributed to filings (E372, E140, E153, E063, E093, E192, E193). -> OK
- No sentence asserts a cause the filings do not state; causal attributions are inside quoted filing language. -> OK

## Limits / scope
- Years covered (AAPL/MSFT FY2019-FY2026, GOOGL FY2019-FY2025), Alphabet's missing latest year, MSFT segment-composition change, GOOGL hedging line, GOOGL gross-profit and face-value-debt conventions, XBRL-only earliest years (BS FY2019-FY2021, CF and IS FY2019-FY2020): all stated. -> OK

## Result
- No problems found. Figures, quotations, rankings, differences and stated limits all hold against the cited evidence.
