# Fact check of /report.md (2026-12-22)

Deterministic check_report: CLEAN (495 figures supported, 62 quotations verbatim on page, 84 evidence ids).

| Item | Result | Evidence | Status |
|---|---|---|---|
| Summary: Apple revenue growth 2.0% FY2024, 6.4% FY2025; net income -3.4% then 19.5% | agrees with E034 | E034 | OK |
| Summary: Google Cloud fastest-growing segment at 35.8% to $58.7bn, ahead of Intelligent Cloud 21.5% and Services 13.5% | segment growth ordering 35.8 > 21.5 > 13.5 > 13.1 > 12.4 correct | E036, E027, E035 | OK |
| Summary: Alphabet fastest-growing company 15.1% vs MSFT 14.9%, AAPL 6.4% | agrees | E037, E026, E034, E009 | OK |
| Summary: AAPL largest revenue $416.2bn, GOOGL $402.8bn, MSFT $281.7bn; GOOGL largest increase +$52.8bn | agrees with comparison row | E009 | OK |
| Summary: MSFT highest gross 68.8% and operating 45.6% margin; GOOGL highest net 32.8% and largest net income $132.2bn; AAPL net 26.9% | agrees | E009 | OK |
| Summary: "All three filings describe AI as central to investment" | Apple does not; E078 is a risk-factor quote and the report's own Apple section says the FY2025 filing treats AI as a risk topic | E046, E078 | PROBLEM (no. 1) |
| Summary: "Apple's filings describe AI mainly through risk factors rather than as a named product line in Item 1 or Item 7 [E078]" | the FY2024 filing names Apple Intelligence; only the FY2025 filing lacks a named AI product | E055, E078 | PROBLEM (no. 2) |
| Summary: AAPL D/E 1.23, CR 0.89; MSFT 0.13 / 1.35; GOOGL 0.12 / 2.01 | agrees | E009 | OK |
| Summary: GOOGL total debt $12.0bn FY2024 to $49.1bn FY2025 | agrees | E038 | OK |
| Summary: net income growth vs revenue growth (GOOGL 32.0% vs 15.1%; AAPL 19.5% vs 6.4%; MSFT 15.5%) | agrees | E037, E034, E026 | OK |
| Apple tables (revenue and growth, segment, region, profitability, balance sheet) vs SQL | all rows agree | E034, E035, E033, E032, E031 | OK |
| Apple growth/mix prose: Services fastest at 13.5%, iPhone 50.4% largest, Wearables only decline -3.6%, Americas 42.9%, Greater China -3.8% | agrees with own tables | E035, E033 | OK |
| Apple profitability prose: margins rising 44.1 to 46.9 / 29.8 to 32.0, net margin dip FY2024 then 26.9 | agrees | E032 | OK |
| Apple balance sheet prose: equity 57.0 to 73.7, debt 96.7 to 90.7, D/E 1.70 to 1.23, CR below 1.00 all years | agrees | E031 | OK |
| Apple management bullets: Apple Intelligence (FY2024), purchase obligations $14.8bn vs $12.0bn, R&D driver, leases | quotation and figures agree with the cited pages | E055, E227, E266, E077, E057 | OK |
| Apple YoY: Services drivers FY2025 [E072] and FY2024 [E059]; iPhone [E149]; Wearables [E222]; Greater China [E071] vs [E258]; Mac [E262] | attribution matches the quoted text | E072, E059, E149, E222, E071, E258, E262 | OK |
| Apple YoY: "The FY2024 filing did not contain that statement" (tariffs) | negative claim about the FY2024 filing; the adjacent quotation [E161] is about market share, and no reader reported the absence of tariffs | E223, E161 | PROBLEM (no. 3) |
| Apple YoY: minority-market-share wording FY2024 adds no wearables, FY2025 adds wearables | agrees | E161, E086 | OK |
| Apple YoY: cash and marketable securities $140.8bn FY2024; depreciation $8.0bn 2025 vs $8.2bn 2024 | agrees | E264, E153 | OK |
| Microsoft tables vs SQL | all rows agree | E026, E027, E030, E028, E029 | OK |
| Microsoft growth/mix and profitability and balance-sheet prose | agrees with own tables (revenue 15.7%/14.9%, IC 21.5%, PBP 42.9%, US 51.3% / 15.9%, margins, R&D 12.8 to 11.5, assets, debt, CR path) | E026, E027, E030, E028, E029 | OK |
| Microsoft bullet 1 lead-in "broad, responsible availability of AI" | not in the adjacent quotation E099; it is in E216 (p. 39 FY2024) | E099, E216 | PROBLEM (no. 4) |
| Microsoft other management bullets: Copilot/agents, OpenAI partnership FY2024 vs FY2025, capex expectation FY2024 vs FY2025, $32.1bn committed construction, operating-cost effect | agree with the cited quotes and pages | E187, E044, E102, E042, E100, E045, E043, E046 | OK |
| Microsoft YoY: segment recomposition Aug 2024, revenue drivers FY2025 [E188] and FY2024 [E107], Azure [E047] and [E109], Gaming [E217] | agree with the quoted text | E182, E188, E107, E047, E109, E217 | OK |
| Microsoft YoY: cloud gross margin 69% FY2025 vs 71% FY2024; Microsoft Cloud revenue $137.4bn; investing cash $97.0bn and $16.4bn capex increase; additions to PP&E $44,477m FY2024 | agree | E181, E220, E214, E104, E215 | OK |
| Alphabet tables vs SQL | all rows agree; hedging gains flag stated as reconciliation item | E037, E036, E040, E039, E038 | OK |
| Alphabet growth/mix, profitability, balance-sheet prose | agrees with own tables; gross profit NULL confirmed, so revenue less cost of revenue is the right basis | E036, E040, E039, E038 | OK |
| Alphabet bullet 2 lead-in "full-stack approach spanning infrastructure, models and products" | adjacent quotation E193 does not mention infrastructure; full-stack wording is E197 (p. 5) | E193, E197 | PROBLEM (no. 5) |
| Alphabet other management bullets: platform shift, TPUs/Ironwood, capex $52.5bn/$91.4bn, 2026 expectation, commitments $149.1bn / $113.0bn, Wiz $32.0bn and Intersect $4.8bn, monetisation | agree with cited quotes | E065, E271, E069, E066, E081, E282, E068 | OK |
| Alphabet YoY: drivers FY2025 [E073], Search [E076], Cloud operating income [E276], FY2024 [E247] and [E240]; FY2024 capex [E137], expectation [E135], commitments [E136]; Gemini [E128] vs Gemini 3 [E279]; power/water/land [E204] | agree | E073, E076, E276, E247, E240, E137, E135, E136, E128, E279, E204 | OK |
| Cross-company table prose: largest, fastest-growing, largest increase, profitability by measure, liquidity, non-coterminous years | agrees with the table | E009 | OK |
| Risks bullets: AAPL tariffs [E223], market share [E086], AI safety [E160]; MSFT AI [E116], datacenters [E114], competition law [E110], AI flaws [E171]; GOOGL power/water/land [E204], antitrust [E195], advertising >70% [E202] | quotations match the stated risks | E223, E086, E160, E116, E114, E110, E171, E204, E195, E202 | OK |
| Risks, Apple antitrust item | cites page 17 and [E164] but gives no quotation text although the format asks each risk for a verified quotation | E164 | PROBLEM (no. 6, minor) |
| Limits: data range, non-coterminous years, MSFT segment change, Apple geographic segments vs product table, GOOGL hedging item, as-reported figures, no prices or valuation, no causes claimed, gaps | all stated | E182, E067, E035, E036, E040, E039 | OK |
| No rating, no price target, no forecast; forward statements are the companies' own expectations | confirmed | E066, E045, E100, E135 | OK |
| Data cutoff and sources: latest FY and filings per company, nothing after, evidence.jsonl named | agrees with the dataset and the filings available | E009 | OK |
