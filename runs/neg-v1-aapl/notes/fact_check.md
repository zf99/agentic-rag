# Fact check — /report.md (Apple FY2023–FY2025)

## Deterministic checks
- check_report: CLEAN — 158/158 figures supported, 24/24 quotations verbatim on the cited page, 32 evidence ids cited, no rating/price-target/forecast wording. OK

## Figures re-derived from the cited evidence
- P&L table + summary (revenue 416.2bn, +6.4% FY25, +2.0% FY24; NI 112.0bn, +19.5%, -3.4% FY24; EPS 7.46) — E011 — OK
- Segment table (iPhone 209.6 / 50.4%, Services 109.2 / +13.5% / 26.2%, Wearables 35.7 / -3.6%, Mac 33.7 / +12.4%, iPad 28.0 / +5.0%) and "Services fastest-growing, iPhone largest" — E013 — OK
- Region table (Americas 178.4 / +6.8%, Europe 111.0 / +9.6%, Greater China 64.4 / -3.8%, RoAP 33.7 / +9.9%, Japan 28.7 / +14.6%) — E010 — OK
- Segment and regional tables each sum to FY2025 consolidated revenue 416.2bn — E089 — OK
- Margin table (GM 44.1/46.2/46.9; OM 29.8/31.5/32.0; NM 25.3/24.0/26.9; R&D 7.8/8.0/8.3) and "all three margins higher than FY2023" — E009 — OK
- Balance sheet table (cash 35.9, assets 359.2, liabilities 285.5, equity 73.7, debt 90.7, current ratio 0.89, D/E 1.23 from 1.69) — E012, recomputed in E085 — OK
- Capex 12,715 (FY25) vs 9,447 (FY24) vs 10,959 (FY23), same FY24 figure in the FY2024 filing — E053, E065 — OK
- Dataset coverage: earliest FY is 2023 for all tickers, so FY2015 revenue and FY2023 growth = n/a — E088 — OK

## Narrative claims vs the evidence
- FY2024 Americas→Services (E015), Greater China→iPhone/iPad (E019), Japan→iPhone (E040), R&D→headcount (E043) — OK
- FY2025 Americas→iPhone + Services (E029), Services→advertising/App Store/cloud (E032), Greater China→iPhone offset by Mac (E031), R&D→headcount + infrastructure (E030) — OK
- DMA quote FY2024 (E041) vs new tariffs FY2025 (E050); five geographic segments in both filings (E016, E028) — OK
- Risk quotes: manufacturing concentration (E039), single/limited sources (E042), single-source partners FY2025 (E052), competitive markets (E077) — OK
- AI section quotes: E068, E045, E076, E081, E062, E072 all verified; no cause asserted beyond filing language — OK (see PROBLEM 3 for E068)
- Limits section: FY2023–FY2025 statements, 10-Ks FY2024/FY2025 only stated; no share prices; no rating/target/forecast — OK
- "Only Apple (AAPL) is in the dataset. No other company is available" — PROBLEM 1 (see below)
- "Every evidence id in this report ([E009]–[E013], [E014]–[E077])" — PROBLEM 2 (E081 is cited but outside the stated range)

## Problems
1. Limitations, "Coverage and data range": "Only Apple (AAPL) is in the dataset. No other company is available" — false. The database has three companies: AAPL, GOOGL, MSFT, all with FY2023–FY2025 annual statements (E087, E088). Tesla is genuinely absent, so the rest of the bullet holds; the Apple-only scope is a scope choice, not a data gap.
2. Sources section: id range omits [E081] (cited for the FY2025 R&D-investment quote, AAPL FY2025 10-K p. 9).
3. AI section bullet 1: "The company describes its core business as designing, manufacturing and marketing devices and selling related services" is not backed by the adjacent quote E068 (p. 6, about R&D/licensing/acquisitions); the supporting passage is on p. 4 (verified as E091).
4. Summary bullet 4: "By region, Japan grew fastest at 14.6% and Europe at 9.6%" — Rest of Asia Pacific grew 9.9%, faster than Europe (E010), so naming Europe next to the fastest-growing region implies a wrong ranking.
