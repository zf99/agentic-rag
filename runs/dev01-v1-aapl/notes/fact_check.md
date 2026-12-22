# Fact check (round 2) — /report.md (Apple, AAPL)

Re-check of the revised draft. One independent SQL query per table (report rounding), then every
quotation re-verified with verify_quote, then every cited evidence id re-read in /evidence.jsonl.

## 1. Tables (own queries, all rows, report rounding)

| Checked item | Result | Evidence |
|---|---|---|
| Table "Revenue and growth" (FY2023-FY2025: rev, YoY growth, GP, op inc, NI, dil. EPS) | Every cell matches: 383.3 / 391.0 (2.0) / 416.2 (6.4); GP 169.1 / 180.7 / 195.2; OI 114.3 / 123.2 / 133.1; NI 97.0 / 93.7 / 112.0; EPS 6.13 / 6.08 / 7.46; FY2023 growth NULL as stated | [E166] OK |
| Table "Revenue by segment" (5 categories x 3 yrs, shares, FY2025 growth) | Every cell matches; shares 52.3/22.2/10.4/7.7/7.4 (FY2023) ... 50.4/26.2/8.6/8.1/6.7 (FY2025); FY2025 growth 4.2 / 13.5 / -3.6 / 12.4 / 5.0; categories sum exactly to consolidated revenue each year | [E169] OK |
| Table "Revenue by region" (5 regions x 3 yrs, shares, FY2025 growth) | Every cell matches; 6.8 / 9.6 / -3.8 / 9.9 / 14.6 growth; Greater China only declining region; Japan fastest | [E168] OK |
| Table "Profitability" (margins, R&D %, opex %, EPS) | Every cell matches: 44.1/46.2/46.9; 29.8/31.5/32.0; 25.3/24.0/26.9; 7.8/8.0/8.3; 14.3/14.7/14.9 | [E165] OK |
| Table "Balance sheet" (all 3 rows + current ratio + debt to equity) | Every cell matches: FY2023 CR 0.99, D/E **1.69**; FY2024 CR 0.87, D/E 1.70; FY2025 CR 0.89, D/E 1.23 | [E167] OK |
| Table "Cross-company comparison" (3 companies, latest FY) | Every cell matches: AAPL 416.2/6.4/112.0/26.9/32.0/46.9/359.2/73.7; GOOGL 402.8/15.1/132.2/32.8/32.0/59.7/595.3/415.3; MSFT 281.7/14.9/101.8/36.1/45.6/68.8/619.0/343.5 | [E170] OK |

## 2. Prose figures, rankings and internal consistency

| Checked item | Result | Evidence |
|---|---|---|
| **(a) Summary, bullet 5:** "debt to equity fell from 1.69 in FY2023 (1.70 in FY2024) to 1.23 in FY2025" | CORRECTED — 1.69 / 1.70 / 1.23 match the balance-sheet table and the DB | [E167] OK |
| **(b) Year-over-year changes, bullet 1:** "Gross margin rose 2.8 points over the period from 44.1% to 46.9%" | CORRECTED — 46.9 - 44.1 = 2.8 pts (unrounded 2.78 pts); 2.1 was the FY2024 y/y change and is no longer used | [E165] OK |
| **(c) Growth and mix, revenue categories citation:** "...reported as separate revenue categories in each year from FY2023 to FY2025 [E021]" | CORRECTED — [E021] is the segment query listing all five categories with revenue and share for FY2023, FY2024 and FY2025; it directly supports the sentence | [E021] OK |
| Summary/prose figures: 22.7% EPS growth; Services 13.5% to $109.2bn, share 22.2%->26.2%; iPhone 50.4%; Americas 42.9%; Greater China -3.8% to 15.5%; net margin 24.0%->26.9% | All match tables and own recomputation | [E166][E169][E168][E165] OK |
| Balance-sheet prose: total assets $359.2bn, liabilities $285.5bn, equity $73.7bn, cash $35.9bn, debt $90.7bn, current ratio 0.89 | All match | [E167] OK |
| Rankings: AAPL largest (416.2 > 402.8 > 281.7); GOOGL fastest 15.1% vs MSFT 14.9% vs AAPL 6.4%; GOOGL largest $ increase 52.8 vs 36.6 vs 25.1; MSFT highest net (36.1%) and operating (45.6%) margin | All confirmed (unrounded growth 15.09 / 14.93 / 6.43) | [E170][E172] OK |
| "Apple and Alphabet are both reported at a 32.0% operating margin at one decimal, and on unrounded values Alphabet ranks above Apple (32.0326% against 31.9708%)" | Confirmed exactly | [E171] OK |
| "Apple is the only one with debt above equity (1.23) and the only one with a current ratio below 1 (0.89)" | Confirmed (GOOGL 0.12 / 2.01; MSFT 0.13 / 1.35) | [E170] OK |
| "Alphabet's reported gross profit is not available in the database for any year" | Confirmed: GOOGL gross_profit NULL for FY2023, FY2024, FY2025 | [E171][E115] OK |
| Period ends: AAPL 2025-09-27, MSFT 2025-06-30, GOOGL 2025-12-31; coverage FY2023-FY2025 for all three; AAPL segment/region names unchanged | Confirmed | [E170][E173] OK |
| Segment/region reconciliation claim ("five reported categories reconcile exactly to consolidated revenue in each year") | Confirmed by row-level sums in my queries | [E169][E168] OK |

## 3. Quotations (verify_quote re-called for every quotation, with cited filing and page)

| Quotation (report ref) | Result | Evidence |
|---|---|---|
| "The Company designs, manufactures and markets smartphones..." AAPL FY2025 p.4 | verbatim p.4 | [E176] OK |
| "The Company is focused on expanding its market opportunities..." AAPL FY2025 p.5 | verbatim p.5 | [E177] OK |
| "These risks, and the risks of novel claims being attempted..." AAPL FY2025 p.14 | verbatim p.14 | [E178] OK |
| "The introduction of new and complex technologies, such as artificial intelligence features..." AAPL FY2025 p.11 | verbatim p.11 | [E174] OK |
| "Apple Intelligence™, a personal intelligence system that uses generative models." AAPL FY2024 p.24 | verbatim p.24 | [E179] OK |
| "Payments for acquisition of property, plant and equipment (12,715) (9,447) (10,959)" AAPL FY2025 p.34 | verbatim p.34 | [E175] OK |
| "Research and development $ 34,550 10 % $ 31,370 5 % $ 29,915" AAPL FY2025 p.26 | verbatim p.26 | [E180] OK |
| "The growth in R&D expense during 2025 compared to 2024..." AAPL FY2025 p.26 | verbatim p.26 | [E183] OK |
| iPhone 2024 driver, AAPL FY2024 p.25 | verbatim p.25 | [E182] OK |
| Mac 2024 driver, AAPL FY2024 p.25 | verbatim p.25 | [E184] OK |
| iPad 2024 driver, AAPL FY2024 p.25 | verbatim p.25 | [E181] OK |
| Wearables 2024 driver, AAPL FY2024 p.25 | verbatim p.25 | [E185] OK |
| Services 2024 driver, AAPL FY2024 p.25 | verbatim p.25 | [E187] OK |
| iPhone 2025 driver, AAPL FY2025 p.25 | verbatim p.25 | [E191] OK |
| Mac 2025 driver, AAPL FY2025 p.25 | verbatim p.25 | [E186] OK |
| iPad 2025 driver, AAPL FY2025 p.25 | verbatim p.25 | [E189] OK |
| Wearables 2025 driver, AAPL FY2025 p.25 | verbatim p.25 | [E188] OK |
| Services 2025 driver, AAPL FY2025 p.25 | verbatim p.25 | [E190] OK |
| Americas 2025 driver, AAPL FY2025 p.24 | verbatim p.24 | [E192] OK |
| Greater China 2025 driver, AAPL FY2025 p.24 | verbatim p.24 | [E194] OK |
| ASU 2023-07 adoption, AAPL FY2025 p.35 | verbatim p.35 | [E196] OK |
| "Payments for acquisition of property, plant and equipment (9,447) (10,959) (10,708)" AAPL FY2024 p.35 | verbatim p.35 | [E197] OK |
| "The growth in R&D expense during 2024 compared to 2023..." AAPL FY2024 p.26 | verbatim p.26 | [E195] OK |
| Competition risk sentence, AAPL FY2025 p.9 | verbatim p.9 | [E193] OK |
| Outsourcing-partners sentence, AAPL FY2025 p.10 | verbatim p.10 | [E198] OK |
| Laws and regulations sentence, AAPL FY2025 p.15 | verbatim p.15 | [E203] OK |
| Third-party intellectual property sentence, AAPL FY2024 p.12 | verbatim p.12 | [E201] OK |
| "may be exacerbated by the use of new and emerging technologies..." AAPL FY2025 p.12 | verbatim p.12 | [E200] OK |
| Competition risk sentence, AAPL FY2024 p.9 | verbatim p.9 | [E199] OK |
| Outsourcing-partners sentence, AAPL FY2024 p.10 | verbatim p.10 | [E202] OK |

## 4. Cited evidence ids re-read in /evidence.jsonl

| Checked item | Result | Evidence |
|---|---|---|
| [E017], [E018], [E019], [E020], [E021], [E024], [E025] (profitability, balance sheet, revenue/growth, region share, segment share, segment growth, region growth) | Each contains exactly the figures it is cited for | E017/E018/E019/E020/E021/E024/E025 OK |
| [E035], [E037], [E038], [E039], [E042], [E044], [E045], [E047], [E050]-[E058], [E059], [E061], [E063], [E065], [E069], [E071]-[E077], [E079], [E080], [E082], [E083], [E084], [E089], [E105], [E110], [E111] | Every cited id holds the quotation / data point attributed to it (e.g. [E045] R&D $31,370m FY2024 p.26; [E047] $12.0bn and [E071] $14.8bn other purchase obligations p.27; [E059] Japan FY2024, [E063] Greater China FY2024 p.25; [E058]/[E042] identical segment sentence in FY2024/FY2025 p.5; [E110] AI-in-regulation quote p.15) | all OK |
| [E114], [E115], [E118], [E120], [E121], [E123] | Correct containers: DB inventory; GOOGL gross_profit NULL; full comparison metrics; rankings; unrounded 4-dp margins; revenue/profitability recomputation | all OK |
| No unsupported id, page or figure found; every table cell and every sentence figure carries an id | Confirmed | OK |

## 5. Structure and compliance

- Summary, "Apple (AAPL)" with Growth and mix / Profitability / Balance sheet / Management on AI and investment / Year-over-year changes, Cross-company comparison, Risks and limitations, Data cutoff and sources: all present.
- No rating, no price target, no forecast, no buy/sell/hold language; explicit disclaimer present.
- Causal statements limited to management's own quoted attributions (R&D headcount/infrastructure, segment drivers); limits section states nothing beyond the filings is attributed.
- Minor observation (not a problem): in the FY2025 10-K the sentence after the segment list adds "New Zealand" to Rest of Asia Pacific, while the segment-list sentence quoted at [E042]/[E058] is word-for-word identical in both years, which is what the report asserts.

## Previously flagged items

(a) Summary debt-to-equity FY2023 value — fixed (1.69). (b) Gross margin point change FY2023-FY2025 — fixed (2.8 points). (c) Evidence id for the reported revenue categories in "Growth and mix" — fixed ([E021]). No remaining problems.
