"""Hand-curated v2 data: what the SEC companyfacts API cannot supply, and where each number is printed.

Three kinds of content, all read off the 10-K PDFs in data/v2/pdfs with pymupdf
(page numbers are 1-based PDF pages of those files):

1. Revenue by segment and by region (companyfacts carries no dimensional data),
   with the filing and page each number was taken from. A fiscal year is taken
   from the most recent filing that prints it.
2. Values the standard XBRL taxonomy does not hold or holds on a changing
   definition: Microsoft's depreciation and amortization, Alphabet's dividends
   before it paid any, and three derived series (DERIVED_VALUES).
3. The map used to check database values against the filings: which page of
   which filing prints each statement, and the label of each line item.

scripts/build_sqlite_v2.py checks every number below against its cited page
while it builds the database and fails if one is not there;
tests/test_data_v2.py repeats the check on the finished database.
"""
from __future__ import annotations

FIRST_FISCAL_YEAR = 2019
# Alphabet's fiscal 2026 ends on 2026-12-31; its 10-K is not on EDGAR yet (see filings_v2.NOT_YET_FILED).
LAST_FISCAL_YEAR = {"AAPL": 2026, "MSFT": 2026, "GOOGL": 2025}
# Fiscal years printed by at least one 10-K of the corpus (each 10-K prints three years of revenue tables).
FIRST_CURATED_FISCAL_YEAR = 2021


def filing_file(ticker: str, filing_year: int) -> str:
    return f"{ticker}_FY{filing_year}_10-K.pdf"


# ---- 1. Revenue by segment and by region --------------------------------------
# (ticker, period_end, period_type, name, revenue in USD, source_file, source_page)
#
# Apple: "Net sales disaggregated by significant products and services" (Note 2)
#   and "net sales by reportable segment" (Item 7). No recast: every filing
#   prints the same figure for a given year.
# Microsoft: the segment note. segment_revenue holds only the current segment
#   composition (announced August 2024, first reported in the FY2025 10-K, which
#   recast FY2023 and FY2024). The composition of the FY2023 and FY2024 10-Ks
#   is in SEGMENT_REVENUE_PRIOR_BASIS; the two must never share a trend. The
#   FY2023 10-K says it recast certain prior period amounts (p80), so its FY2021
#   and FY2022 columns need not equal what the FY2021 and FY2022 10-Ks first
#   reported; those filings are not in the corpus.
# Alphabet: the segment note and "Revenues by geography" (Note 2). Hedging gains
#   (losses) are a reconciling row in both tables, so each sums to consolidated
#   revenue. Segment revenue was not recast between the three filings.
SEGMENT_REVENUE = [
    ("AAPL", "2021-09-25", "FY", "iPhone", 191_973_000_000, "AAPL_FY2023_10-K.pdf", 35),
    ("AAPL", "2021-09-25", "FY", "Mac", 35_190_000_000, "AAPL_FY2023_10-K.pdf", 35),
    ("AAPL", "2021-09-25", "FY", "iPad", 31_862_000_000, "AAPL_FY2023_10-K.pdf", 35),
    ("AAPL", "2021-09-25", "FY", "Wearables, Home and Accessories", 38_367_000_000, "AAPL_FY2023_10-K.pdf", 35),
    ("AAPL", "2021-09-25", "FY", "Services", 68_425_000_000, "AAPL_FY2023_10-K.pdf", 35),
    ("AAPL", "2022-09-24", "FY", "iPhone", 205_489_000_000, "AAPL_FY2024_10-K.pdf", 37),
    ("AAPL", "2022-09-24", "FY", "Mac", 40_177_000_000, "AAPL_FY2024_10-K.pdf", 37),
    ("AAPL", "2022-09-24", "FY", "iPad", 29_292_000_000, "AAPL_FY2024_10-K.pdf", 37),
    ("AAPL", "2022-09-24", "FY", "Wearables, Home and Accessories", 41_241_000_000, "AAPL_FY2024_10-K.pdf", 37),
    ("AAPL", "2022-09-24", "FY", "Services", 78_129_000_000, "AAPL_FY2024_10-K.pdf", 37),
    ("AAPL", "2023-09-30", "FY", "iPhone", 200_583_000_000, "AAPL_FY2025_10-K.pdf", 37),
    ("AAPL", "2023-09-30", "FY", "Mac", 29_357_000_000, "AAPL_FY2025_10-K.pdf", 37),
    ("AAPL", "2023-09-30", "FY", "iPad", 28_300_000_000, "AAPL_FY2025_10-K.pdf", 37),
    ("AAPL", "2023-09-30", "FY", "Wearables, Home and Accessories", 39_845_000_000, "AAPL_FY2025_10-K.pdf", 37),
    ("AAPL", "2023-09-30", "FY", "Services", 85_200_000_000, "AAPL_FY2025_10-K.pdf", 37),
    ("AAPL", "2024-09-28", "FY", "iPhone", 201_183_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2024-09-28", "FY", "Mac", 29_984_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2024-09-28", "FY", "iPad", 26_694_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2024-09-28", "FY", "Wearables, Home and Accessories", 37_005_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2024-09-28", "FY", "Services", 96_169_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2025-09-27", "FY", "iPhone", 209_586_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2025-09-27", "FY", "Mac", 33_708_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2025-09-27", "FY", "iPad", 28_023_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2025-09-27", "FY", "Wearables, Home and Accessories", 35_686_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2025-09-27", "FY", "Services", 109_158_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2026-09-26", "FY", "iPhone", 254_098_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2026-09-26", "FY", "Mac", 37_929_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2026-09-26", "FY", "iPad", 27_929_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2026-09-26", "FY", "Wearables, Home and Accessories", 35_577_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("AAPL", "2026-09-26", "FY", "Services", 123_301_000_000, "AAPL_FY2026_10-K.pdf", 41),
    ("MSFT", "2023-06-30", "FY", "Productivity and Business Processes", 94_151_000_000, "MSFT_FY2025_10-K.pdf", 79),
    ("MSFT", "2023-06-30", "FY", "Intelligent Cloud", 72_944_000_000, "MSFT_FY2025_10-K.pdf", 79),
    ("MSFT", "2023-06-30", "FY", "More Personal Computing", 44_820_000_000, "MSFT_FY2025_10-K.pdf", 79),
    ("MSFT", "2024-06-30", "FY", "Productivity and Business Processes", 106_820_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2024-06-30", "FY", "Intelligent Cloud", 87_464_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2024-06-30", "FY", "More Personal Computing", 50_838_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2025-06-30", "FY", "Productivity and Business Processes", 120_810_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2025-06-30", "FY", "Intelligent Cloud", 106_265_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2025-06-30", "FY", "More Personal Computing", 54_649_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2026-06-30", "FY", "Productivity and Business Processes", 139_996_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2026-06-30", "FY", "Intelligent Cloud", 137_791_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2026-06-30", "FY", "More Personal Computing", 54_052_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("GOOGL", "2021-12-31", "FY", "Google Services", 237_529_000_000, "GOOGL_FY2023_10-K.pdf", 84),
    ("GOOGL", "2021-12-31", "FY", "Google Cloud", 19_206_000_000, "GOOGL_FY2023_10-K.pdf", 84),
    ("GOOGL", "2021-12-31", "FY", "Other Bets", 753_000_000, "GOOGL_FY2023_10-K.pdf", 84),
    ("GOOGL", "2021-12-31", "FY", "Hedging gains (losses)", 149_000_000, "GOOGL_FY2023_10-K.pdf", 84),
    ("GOOGL", "2022-12-31", "FY", "Google Services", 253_528_000_000, "GOOGL_FY2024_10-K.pdf", 90),
    ("GOOGL", "2022-12-31", "FY", "Google Cloud", 26_280_000_000, "GOOGL_FY2024_10-K.pdf", 90),
    ("GOOGL", "2022-12-31", "FY", "Other Bets", 1_068_000_000, "GOOGL_FY2024_10-K.pdf", 90),
    ("GOOGL", "2022-12-31", "FY", "Hedging gains (losses)", 1_960_000_000, "GOOGL_FY2024_10-K.pdf", 90),
    ("GOOGL", "2023-12-31", "FY", "Google Services", 272_543_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2023-12-31", "FY", "Google Cloud", 33_088_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2023-12-31", "FY", "Other Bets", 1_527_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2023-12-31", "FY", "Hedging gains (losses)", 236_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2024-12-31", "FY", "Google Services", 304_930_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2024-12-31", "FY", "Google Cloud", 43_229_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2024-12-31", "FY", "Other Bets", 1_648_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2024-12-31", "FY", "Hedging gains (losses)", 211_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2025-12-31", "FY", "Google Services", 342_721_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2025-12-31", "FY", "Google Cloud", 58_705_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2025-12-31", "FY", "Other Bets", 1_537_000_000, "GOOGL_FY2025_10-K.pdf", 88),
    ("GOOGL", "2025-12-31", "FY", "Hedging gains (losses)", -127_000_000, "GOOGL_FY2025_10-K.pdf", 88),
]

GEOGRAPHIC_REVENUE = [
    ("AAPL", "2021-09-25", "FY", "Americas", 153_306_000_000, "AAPL_FY2023_10-K.pdf", 23),
    ("AAPL", "2021-09-25", "FY", "Europe", 89_307_000_000, "AAPL_FY2023_10-K.pdf", 23),
    ("AAPL", "2021-09-25", "FY", "Greater China", 68_366_000_000, "AAPL_FY2023_10-K.pdf", 23),
    ("AAPL", "2021-09-25", "FY", "Japan", 28_482_000_000, "AAPL_FY2023_10-K.pdf", 23),
    ("AAPL", "2021-09-25", "FY", "Rest of Asia Pacific", 26_356_000_000, "AAPL_FY2023_10-K.pdf", 23),
    ("AAPL", "2022-09-24", "FY", "Americas", 169_658_000_000, "AAPL_FY2024_10-K.pdf", 24),
    ("AAPL", "2022-09-24", "FY", "Europe", 95_118_000_000, "AAPL_FY2024_10-K.pdf", 24),
    ("AAPL", "2022-09-24", "FY", "Greater China", 74_200_000_000, "AAPL_FY2024_10-K.pdf", 24),
    ("AAPL", "2022-09-24", "FY", "Japan", 25_977_000_000, "AAPL_FY2024_10-K.pdf", 24),
    ("AAPL", "2022-09-24", "FY", "Rest of Asia Pacific", 29_375_000_000, "AAPL_FY2024_10-K.pdf", 24),
    ("AAPL", "2023-09-30", "FY", "Americas", 162_560_000_000, "AAPL_FY2025_10-K.pdf", 24),
    ("AAPL", "2023-09-30", "FY", "Europe", 94_294_000_000, "AAPL_FY2025_10-K.pdf", 24),
    ("AAPL", "2023-09-30", "FY", "Greater China", 72_559_000_000, "AAPL_FY2025_10-K.pdf", 24),
    ("AAPL", "2023-09-30", "FY", "Japan", 24_257_000_000, "AAPL_FY2025_10-K.pdf", 24),
    ("AAPL", "2023-09-30", "FY", "Rest of Asia Pacific", 29_615_000_000, "AAPL_FY2025_10-K.pdf", 24),
    ("AAPL", "2024-09-28", "FY", "Americas", 167_045_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2024-09-28", "FY", "Europe", 101_328_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2024-09-28", "FY", "Greater China", 66_952_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2024-09-28", "FY", "Japan", 25_052_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2024-09-28", "FY", "Rest of Asia Pacific", 30_658_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2025-09-27", "FY", "Americas", 178_353_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2025-09-27", "FY", "Europe", 111_032_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2025-09-27", "FY", "Greater China", 64_377_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2025-09-27", "FY", "Japan", 28_703_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2025-09-27", "FY", "Rest of Asia Pacific", 33_696_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2026-09-26", "FY", "Americas", 198_083_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2026-09-26", "FY", "Europe", 127_604_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2026-09-26", "FY", "Greater China", 82_378_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2026-09-26", "FY", "Japan", 30_908_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("AAPL", "2026-09-26", "FY", "Rest of Asia Pacific", 39_861_000_000, "AAPL_FY2026_10-K.pdf", 28),
    ("MSFT", "2021-06-30", "FY", "United States", 83_953_000_000, "MSFT_FY2023_10-K.pdf", 81),
    ("MSFT", "2021-06-30", "FY", "Other countries", 84_135_000_000, "MSFT_FY2023_10-K.pdf", 81),
    ("MSFT", "2022-06-30", "FY", "United States", 100_218_000_000, "MSFT_FY2024_10-K.pdf", 92),
    ("MSFT", "2022-06-30", "FY", "Other countries", 98_052_000_000, "MSFT_FY2024_10-K.pdf", 92),
    ("MSFT", "2023-06-30", "FY", "United States", 106_744_000_000, "MSFT_FY2025_10-K.pdf", 80),
    ("MSFT", "2023-06-30", "FY", "Other countries", 105_171_000_000, "MSFT_FY2025_10-K.pdf", 80),
    ("MSFT", "2024-06-30", "FY", "United States", 124_704_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2024-06-30", "FY", "Other countries", 120_418_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2025-06-30", "FY", "United States", 144_546_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2025-06-30", "FY", "Other countries", 137_178_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2026-06-30", "FY", "United States", 170_794_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("MSFT", "2026-06-30", "FY", "Other countries", 161_045_000_000, "MSFT_FY2026_10-K.pdf", 81),
    ("GOOGL", "2021-12-31", "FY", "United States", 117_854_000_000, "GOOGL_FY2023_10-K.pdf", 62),
    ("GOOGL", "2021-12-31", "FY", "EMEA", 79_107_000_000, "GOOGL_FY2023_10-K.pdf", 62),
    ("GOOGL", "2021-12-31", "FY", "APAC", 46_123_000_000, "GOOGL_FY2023_10-K.pdf", 62),
    ("GOOGL", "2021-12-31", "FY", "Other Americas", 14_404_000_000, "GOOGL_FY2023_10-K.pdf", 62),
    ("GOOGL", "2021-12-31", "FY", "Hedging gains (losses)", 149_000_000, "GOOGL_FY2023_10-K.pdf", 62),
    ("GOOGL", "2022-12-31", "FY", "United States", 134_814_000_000, "GOOGL_FY2024_10-K.pdf", 66),
    ("GOOGL", "2022-12-31", "FY", "EMEA", 82_062_000_000, "GOOGL_FY2024_10-K.pdf", 66),
    ("GOOGL", "2022-12-31", "FY", "APAC", 47_024_000_000, "GOOGL_FY2024_10-K.pdf", 66),
    ("GOOGL", "2022-12-31", "FY", "Other Americas", 16_976_000_000, "GOOGL_FY2024_10-K.pdf", 66),
    ("GOOGL", "2022-12-31", "FY", "Hedging gains (losses)", 1_960_000_000, "GOOGL_FY2024_10-K.pdf", 66),
    ("GOOGL", "2023-12-31", "FY", "United States", 146_286_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2023-12-31", "FY", "EMEA", 91_038_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2023-12-31", "FY", "APAC", 51_514_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2023-12-31", "FY", "Other Americas", 18_320_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2023-12-31", "FY", "Hedging gains (losses)", 236_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2024-12-31", "FY", "United States", 170_447_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2024-12-31", "FY", "EMEA", 102_127_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2024-12-31", "FY", "APAC", 56_815_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2024-12-31", "FY", "Other Americas", 20_418_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2024-12-31", "FY", "Hedging gains (losses)", 211_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2025-12-31", "FY", "United States", 194_229_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2025-12-31", "FY", "EMEA", 117_152_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2025-12-31", "FY", "APAC", 67_680_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2025-12-31", "FY", "Other Americas", 23_902_000_000, "GOOGL_FY2025_10-K.pdf", 62),
    ("GOOGL", "2025-12-31", "FY", "Hedging gains (losses)", -127_000_000, "GOOGL_FY2025_10-K.pdf", 62),
]

SEGMENT_REVENUE_PRIOR_BASIS = [
    ("MSFT", "2021-06-30", "FY", "Productivity and Business Processes", 53_915_000_000, "MSFT_FY2023_10-K.pdf", 81),
    ("MSFT", "2021-06-30", "FY", "Intelligent Cloud", 59_728_000_000, "MSFT_FY2023_10-K.pdf", 81),
    ("MSFT", "2021-06-30", "FY", "More Personal Computing", 54_445_000_000, "MSFT_FY2023_10-K.pdf", 81),
    ("MSFT", "2022-06-30", "FY", "Productivity and Business Processes", 63_364_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2022-06-30", "FY", "Intelligent Cloud", 74_965_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2022-06-30", "FY", "More Personal Computing", 59_941_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2023-06-30", "FY", "Productivity and Business Processes", 69_274_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2023-06-30", "FY", "Intelligent Cloud", 87_907_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2023-06-30", "FY", "More Personal Computing", 54_734_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2024-06-30", "FY", "Productivity and Business Processes", 77_728_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2024-06-30", "FY", "Intelligent Cloud", 105_362_000_000, "MSFT_FY2024_10-K.pdf", 91),
    ("MSFT", "2024-06-30", "FY", "More Personal Computing", 62_032_000_000, "MSFT_FY2024_10-K.pdf", 91),
]

MSFT_PRIOR_BASIS_NOTE = (
    "Segment composition of the FY2023 and FY2024 10-Ks, the last two before the changes Microsoft announced "
    "in August 2024 (FY2021 as printed in the FY2023 10-K, FY2022-FY2024 as printed in the FY2024 10-K). "
    "Not comparable with segment_revenue, which holds the current composition."
)

# Where each filing prints these tables, for the cross-filing check: every filing
# that prints a fiscal year must agree with the database.
#   layout "rows":   the row label is the segment or region name; "step" 2 skips an
#                    interleaved change or percentage column.
#   layout "nested": the segment name is a heading and its "Revenue" row follows
#                    (Microsoft from the FY2025 10-K); the heading of the first
#                    block can sit at the bottom of the previous page.
REVENUE_TABLES = {
    "AAPL": {
        "segment_revenue": {"pages": {2023: 35, 2024: 37, 2025: 37, 2026: 41}, "layout": "rows"},
        "geographic_revenue": {"pages": {2023: 23, 2024: 24, 2025: 24, 2026: 28}, "layout": "rows", "step": 2},
    },
    "MSFT": {
        "segment_revenue": {"pages": {2025: 79, 2026: 81}, "layout": "nested", "row": "Revenue"},
        "segment_revenue_prior_basis": {"pages": {2023: 81, 2024: 91}, "layout": "rows"},
        "geographic_revenue": {"pages": {2023: 81, 2024: 92, 2025: 80, 2026: 81}, "layout": "rows"},
    },
    "GOOGL": {
        "segment_revenue": {"pages": {2023: 84, 2024: 90, 2025: 88}, "layout": "rows"},
        "geographic_revenue": {"pages": {2023: 62, 2024: 66, 2025: 62}, "layout": "rows", "step": 2},
    },
}
REVENUE_TABLE_COLUMNS = 3          # every table above prints three fiscal years

# ---- 2. Values taken from the filings rather than from companyfacts -----------

# The companyfacts concept behind each cash flow column, decided per company by
# reading its cash flow statement (the line labels are in STATEMENT_LINES below).
# One list per company on purpose: Microsoft also tags us-gaap Depreciation, but
# that is the rounded depreciation expense of its property and equipment note
# ("$34.3 billion", FY2026 10-K p66), not the cash flow line.
CASH_FLOW_CONCEPTS = {
    "AAPL": {
        "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
        "capital_expenditures": ["PaymentsToAcquirePropertyPlantAndEquipment"],
        "depreciation_amortization": ["DepreciationDepletionAndAmortization"],
        "share_repurchases": ["PaymentsForRepurchaseOfCommonStock"],
        "dividends_paid": ["PaymentsOfDividends"],
    },
    "MSFT": {
        "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
        "capital_expenditures": ["PaymentsToAcquirePropertyPlantAndEquipment"],
        "depreciation_amortization": [],          # msft:DepreciationAmortizationAndOther: see FILING_VALUES
        "share_repurchases": ["PaymentsForRepurchaseOfCommonStock"],
        "dividends_paid": ["PaymentsOfDividendsCommonStock"],
    },
    "GOOGL": {
        "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
        "capital_expenditures": ["PaymentsToAcquirePropertyPlantAndEquipment"],
        "depreciation_amortization": ["Depreciation"],
        "share_repurchases": ["PaymentsForRepurchaseOfCommonStock"],
        "dividends_paid": ["PaymentsOfDividends"],
    },
}
CASH_FLOW_FIELDS = ("operating_cash_flow", "capital_expenditures", "depreciation_amortization",
                    "share_repurchases", "dividends_paid")

# (ticker, table, field, fiscal_year, value in USD, source_file, source_page, line label)
#
# Microsoft tags "Depreciation, amortization, and other" with a company-specific
# element (msft:DepreciationAmortizationAndOther in the inline XBRL), which the
# companyfacts API does not return. Each year is read from the most recent filing
# that prints it. The FY2026 10-K recast FY2025 and FY2024 (Note 1, "Recast of
# Certain Prior Period Information", p52): this line fell by 4,720 and 1,329
# (USD millions; 34,153 -> 29,433 and 22,287 -> 20,958) and "Net recognized losses
# (gains) on investments and derivatives" rose by the same amounts; no other line
# of the statement changed for those two years. FY2021-FY2023 are only printed on
# the earlier presentation, so the series changes presentation between FY2023 and
# FY2024.
FILING_VALUES = [
    ("MSFT", "cash_flows", "depreciation_amortization", 2021, 11_686_000_000, "MSFT_FY2023_10-K.pdf", 51,
     "Depreciation, amortization, and other"),
    ("MSFT", "cash_flows", "depreciation_amortization", 2022, 14_460_000_000, "MSFT_FY2024_10-K.pdf", 57,
     "Depreciation, amortization, and other"),
    ("MSFT", "cash_flows", "depreciation_amortization", 2023, 13_861_000_000, "MSFT_FY2025_10-K.pdf", 50,
     "Depreciation, amortization, and other"),
    ("MSFT", "cash_flows", "depreciation_amortization", 2024, 20_958_000_000, "MSFT_FY2026_10-K.pdf", 50,
     "Depreciation, amortization, and other"),
    ("MSFT", "cash_flows", "depreciation_amortization", 2025, 29_433_000_000, "MSFT_FY2026_10-K.pdf", 50,
     "Depreciation, amortization, and other"),
    ("MSFT", "cash_flows", "depreciation_amortization", 2026, 38_534_000_000, "MSFT_FY2026_10-K.pdf", 50,
     "Depreciation, amortization, and other"),
]

# Values a filing states in a sentence instead of a table.
# (ticker, table, field, fiscal years, value in USD, source_file, source_page, sentence, what the sentence says)
#
# The first entry also supplies the database value for FY2019-FY2021, for which
# Alphabet tagged no dividend fact (FILL_FROM_TEXT below); all others confirm
# values that come from companyfacts.
TEXT_EVIDENCE = [
    ("GOOGL", "cash_flows", "dividends_paid", (2019, 2020, 2021, 2022, 2023), 0, "GOOGL_FY2023_10-K.pdf", 27,
     "We have never declared or paid any cash dividend on our common or capital stock.",
     "no cash dividend ever declared or paid"),
    ("GOOGL", "balance_sheets", "short_term_debt", (2022, 2023), 0, "GOOGL_FY2023_10-K.pdf", 71,
     "We had no commercial paper outstanding as of December 31, 2022 and 2023.",
     "no commercial paper outstanding"),
    ("GOOGL", "balance_sheets", "short_term_debt", (2023,), 0, "GOOGL_FY2024_10-K.pdf", 76,
     "We had no commercial paper outstanding as of December 31, 2023",
     "no commercial paper outstanding"),
    ("GOOGL", "balance_sheets", "short_term_debt", (2024,), 2_300_000_000, "GOOGL_FY2024_10-K.pdf", 76,
     "$2.3 billion of commercial paper outstanding with a weighted-average effective interest rate of 4.4% "
     "as of December 31, 2024",
     "$2.3 billion"),
    ("GOOGL", "balance_sheets", "short_term_debt", (2024,), 2_300_000_000, "GOOGL_FY2025_10-K.pdf", 73,
     "We had $2.3 billion of commercial paper outstanding with a weighted-average effective interest rate of 4.4% "
     "as of December 31, 2024",
     "$2.3 billion"),
    ("GOOGL", "balance_sheets", "short_term_debt", (2025,), 0, "GOOGL_FY2025_10-K.pdf", 73,
     "no commercial paper outstanding as of December 31, 2025",
     "no commercial paper outstanding"),
]
# (ticker, table, field, fiscal years): cells filled from the TEXT_EVIDENCE entry for the same field.
FILL_FROM_TEXT = [
    ("GOOGL", "cash_flows", "dividends_paid", (2019, 2020, 2021)),
]

# Series whose standard tag is missing or changes meaning in older years. The value
# is computed from other companyfacts concepts (the latest filed fact of each).
#   replaces:       the concept the v1 rule would have stored for those years, if any
#   identity_years: years in which the formula must equal the v1-rule value
DERIVED_VALUES = [
    {
        "ticker": "AAPL", "table": "balance_sheets", "field": "total_debt",
        "fiscal_years": (2019, 2020, 2021),
        "terms": (("+", "LongTermDebtCurrent"), ("+", "LongTermDebtNoncurrent")),
        "replaces": "LongTermDebtNoncurrent",
        "identity_years": (2022, 2023, 2024, 2025, 2026),
        "reason": "companyfacts has no LongTermDebt (total term debt) fact from an Apple 10-K for FY2019-FY2021; "
                  "the facts for FY2022 and later start with the FY2023 10-K. For the earlier years the v1 rule "
                  "falls back to LongTermDebtNoncurrent, the non-current portion alone. The sum of the current "
                  "and non-current portions equals LongTermDebt in each of FY2022-FY2026.",
    },
    {
        "ticker": "MSFT", "table": "income_statements", "field": "total_operating_expenses",
        "fiscal_years": (2019, 2020, 2021, 2022),
        "terms": (("+", "ResearchAndDevelopmentExpense"), ("+", "SellingAndMarketingExpense"),
                  ("+", "GeneralAndAdministrativeExpense")),
        "replaces": None,
        "identity_years": (2023, 2024, 2025, 2026),
        "reason": "companyfacts has no OperatingExpenses fact from a Microsoft 10-K for FY2019-FY2022; the facts "
                  "for FY2023 and later start with the FY2025 10-K. Its income statement has no total line. The "
                  "three operating expense lines sum to the tag in each of FY2023-FY2026 and to gross margin "
                  "minus operating income in every year from FY2019.",
    },
    {
        "ticker": "GOOGL", "table": "balance_sheets", "field": "total_debt",
        "fiscal_years": (2019, 2020, 2021, 2022),
        "terms": (("+", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"),
                  ("-", "FinanceLeaseLiability")),
        "replaces": "LongTermDebt",
        "identity_years": (),
        "reason": "From the FY2024 10-K on, Alphabet's LongTermDebt fact is the total face value of its notes "
                  "(13,000 for 2023). In the FY2023 10-K the same tag is the total of future principal payments "
                  "including finance lease liabilities (14,862 for 2023, pages 71-72). To keep one definition, "
                  "the older years are total debt minus finance lease liabilities. The FY2023 10-K prints that "
                  "subtraction for 2022 and 2023 in its debt table (page 71: notes, 'future finance lease "
                  "payments, net and other', total debt); FY2019-FY2021 rest on the two tags alone.",
    },
]

# Facts that exist in companyfacts but are left NULL.
SUPPRESSED_VALUES = [
    {
        "ticker": "GOOGL", "table": "income_statements", "fields": ("eps_basic", "eps_diluted"),
        "fiscal_years": (2019,),
        "reason": "Reported on the per-share basis Alphabet used before the FY2022 10-K. That filing restated "
                  "FY2020 (59.15 -> 2.96 basic) and FY2021 (113.88 -> 5.69 basic) to one twentieth; FY2019 is "
                  "outside its three-year window and has no later fact. Left NULL so that the EPS column is on "
                  "one share basis.",
    },
]

# Why a cell is NULL when no fact and no filing line supplies it.
NULL_REASONS = {
    ("GOOGL", "income_statements", "gross_profit"):
        "Alphabet does not report gross profit and tags no GrossProfit fact (NULL in v1 as well). "
        "revenue - cost_of_revenue gives it.",
    ("MSFT", "balance_sheets", "short_term_debt"):
        "companyfacts has no short-term debt or commercial paper fact for FY2020-FY2022 or FY2026. The two 10-Ks "
        "of the corpus whose balance sheets cover such a year (FY2023 10-K for FY2022, FY2026 10-K for FY2026) "
        "have no short-term debt line. Not reported, which is not the same as zero.",
    ("MSFT", "cash_flows", "depreciation_amortization"):
        "The line is tagged msft:DepreciationAmortizationAndOther, a company-specific element that companyfacts "
        "does not return, and no 10-K of the corpus prints FY2019 or FY2020.",
    ("GOOGL", "cash_flows", "depreciation_amortization"):
        "companyfacts has no annual depreciation fact for Alphabet before FY2021 (its Depreciation facts start "
        "with the FY2023 10-K, which covers FY2021-FY2023), and no 10-K of the corpus prints FY2019 or FY2020.",
}

# Notes on what a column means for one company, stored in data_sources.note.
FIELD_NOTES = {
    ("AAPL", "income_statements", "total_operating_expenses"):
        "Research and development plus selling, general and administrative. Excludes cost of sales.",
    ("AAPL", "income_statements", "eps_basic"):
        "FY2019 is the per-share figure as restated in the FY2020 and FY2021 10-Ks, a quarter of the figure "
        "first reported (2.99 against 11.97).",
    ("AAPL", "income_statements", "eps_diluted"):
        "FY2019 is the per-share figure as restated in the FY2020 and FY2021 10-Ks, a quarter of the figure "
        "first reported (2.97 against 11.89).",
    ("AAPL", "balance_sheets", "total_debt"):
        "Total term debt, current and non-current portions, as carried on the balance sheet. Commercial paper "
        "is in short_term_debt.",
    ("AAPL", "balance_sheets", "short_term_debt"): "Commercial paper.",
    ("MSFT", "income_statements", "total_operating_expenses"):
        "Research and development, sales and marketing, and general and administrative. Excludes cost of revenue. "
        "The total is printed in the segment note of the FY2025 and FY2026 10-Ks, not on the income statement.",
    ("MSFT", "balance_sheets", "total_debt"):
        "Total debt of the debt note: long-term debt including the current portion, at carrying value. "
        "Commercial paper is in short_term_debt.",
    ("MSFT", "balance_sheets", "short_term_debt"):
        "Commercial paper. In the corpus only the balance sheets of the FY2024 and FY2025 10-Ks carry this "
        "line, for FY2023-FY2025; FY2019 is tagged 0.",
    ("MSFT", "cash_flows", "depreciation_amortization"):
        "Read from the cash flow statements, not from companyfacts. FY2024 on follows the presentation of the "
        "FY2026 10-K, whose recast lowered this line (FY2024: 22,287 -> 20,958; FY2025: 34,153 -> 29,433, USD "
        "millions) and raised 'Net recognized losses (gains) on investments and derivatives' by the same "
        "amounts. FY2021-FY2023 are on the earlier presentation, so growth from FY2023 to FY2024 mixes the two.",
    ("GOOGL", "income_statements", "total_operating_expenses"):
        "Total costs and expenses, which INCLUDES cost of revenues; Apple's and Microsoft's figures exclude it. "
        "For a comparable figure use total_operating_expenses - cost_of_revenue.",
    ("GOOGL", "balance_sheets", "total_debt"):
        "Total face value of the notes, including the current portion. Excludes finance leases and commercial "
        "paper. Apple's and Microsoft's figures are carrying values.",
    ("GOOGL", "balance_sheets", "short_term_debt"): "Commercial paper outstanding, stated in the debt note.",
    ("GOOGL", "cash_flows", "depreciation_amortization"):
        "Depreciation of property and equipment only: the statement has no amortization line. Narrower than "
        "Apple's and Microsoft's depreciation and amortization.",
    ("GOOGL", "cash_flows", "dividends_paid"):
        "The FY2023 10-K states that Alphabet had never declared or paid a cash dividend on its common or "
        "capital stock; the FY2024 10-K states that dividends were first paid in June 2024. FY2019-FY2021 are 0 "
        "from the first statement: companyfacts has no PaymentsOfDividends fact for FY2018-FY2021.",
}
CASH_FLOW_SIGN_NOTE = "Cash paid: an outflow on the statement, stored as a positive number."
# data_sources.filing_label for fields a filing states in a sentence (TEXT_EVIDENCE) rather than a table line.
TEXT_SOURCE_LABELS = {
    ("GOOGL", "balance_sheets", "short_term_debt"): "Note 6. Debt, Short-Term Debt (a sentence, not a table line)",
}
OUTFLOW_FIELDS = ("capital_expenditures", "share_repurchases", "dividends_paid")

# What the revenue tables are, stored in data_sources.
REVENUE_TABLE_SOURCES = {
    ("AAPL", "segment_revenue"): (
        "Note 2 - Revenue: net sales by product and service",
        "Product lines and Services. Apple's reportable segments are geographic; they are in geographic_revenue.",
    ),
    ("AAPL", "geographic_revenue"): (
        "Item 7, Segment Operating Performance: net sales by reportable segment",
        "Apple's reportable segments. Europe includes India, the Middle East and Africa; Greater China includes "
        "China mainland, Hong Kong and Taiwan (FY2026 10-K, p5).",
    ),
    ("MSFT", "segment_revenue"): (
        "Segment note: segment revenue",
        "Current segment composition only (announced August 2024). FY2023 is the recast figure from the FY2025 "
        "10-K; FY2024 on is from the FY2026 10-K. Earlier years exist only on the previous composition, in "
        "segment_revenue_prior_basis.",
    ),
    ("MSFT", "segment_revenue_prior_basis"): (
        "Segment note: segment revenue, as printed in the FY2023 and FY2024 10-Ks",
        MSFT_PRIOR_BASIS_NOTE,
    ),
    ("MSFT", "geographic_revenue"): (
        "Segment note: revenue by the major geographic areas in which customers were located",
        "United States includes billings to OEMs and certain multinational organizations (footnote (a) of the "
        "table).",
    ),
    ("GOOGL", "segment_revenue"): (
        "Segment note: revenues by segment",
        "Hedging gains (losses) is a reconciling row, not a segment; with it the rows sum to consolidated revenue.",
    ),
    ("GOOGL", "geographic_revenue"): (
        "Note 2 - Revenues: revenues disaggregated by geography, based on the addresses of customers",
        "Hedging gains (losses) is a reconciling row, not a region; with it the rows sum to consolidated revenue.",
    ),
}


# ---- 3. Where the filings print the statements ---------------------------------

# 1-based PDF pages of each statement, per filing fiscal year. A statement that
# runs over a page break lists both pages.
STATEMENT_PAGES = {
    "AAPL": {
        2023: {"income": (29,), "balance": (31,), "cash_flow": (33,), "debt_note": (45,)},
        2024: {"income": (31,), "balance": (33,), "cash_flow": (35,), "debt_note": (45,)},
        2025: {"income": (30,), "balance": (32,), "cash_flow": (34,), "debt_note": (45,)},
        2026: {"income": (34,), "balance": (36,), "cash_flow": (38,), "debt_note": (51,)},
    },
    "MSFT": {
        2023: {"income": (49,), "balance": (50, 51), "cash_flow": (51, 52), "debt_note": (70,)},
        2024: {"income": (55,), "balance": (56, 57), "cash_flow": (57, 58), "debt_note": (79,)},
        2025: {"income": (48,), "balance": (49,), "cash_flow": (50,), "debt_note": (69,), "segment_note": (79,)},
        2026: {"income": (48, 49), "balance": (49, 50), "cash_flow": (50, 51), "debt_note": (69,),
               "segment_note": (81,)},
    },
    "GOOGL": {
        2023: {"balance": (51,), "income": (52,), "cash_flow": (54,), "debt_note": (71,)},
        2024: {"balance": (54,), "income": (55,), "cash_flow": (57,), "debt_note": (76,)},
        2025: {"balance": (50,), "income": (51,), "cash_flow": (53,), "debt_note": (73,)},
    },
}
# Fiscal years a statement prints: three for flows, two for year-end balances.
STATEMENT_COLUMNS = {"income": 3, "cash_flow": 3, "segment_note": 3, "balance": 2, "debt_note": 2}
# Apple and Microsoft print the newest year first; Alphabet prints the oldest first.
NEWEST_COLUMN_FIRST = {"AAPL": True, "MSFT": True, "GOOGL": False}


def line(statement: str, label: str | None = None, **options) -> dict:
    """One printed line that carries a database field.

    label       the line label; a trailing "*" matches by prefix
    negate      the filing prints an outflow in brackets and the database stores it positive
    decimal     pick the row whose figures have a decimal point (earnings per share; the
                share counts below it use the same "Basic" and "Diluted" labels)
    occurrence  which matching row of the statement pages to read (default the first)
    take        "last": the figures are the last tokens of the row (a row that also prints
                maturities and interest rates)
    filings     only these filing fiscal years print the line
    components  the field is the sum of these lines (no total is printed)
    """
    return {"statement": statement, "label": label, **options}


STATEMENT_LINES = {
    "AAPL": {
        "income_statements": {
            "revenue": [line("income", "Total net sales")],
            "cost_of_revenue": [line("income", "Total cost of sales")],
            "gross_profit": [line("income", "Gross margin")],
            "research_and_development": [line("income", "Research and development")],
            "total_operating_expenses": [line("income", "Total operating expenses")],
            "operating_income": [line("income", "Operating income")],
            "net_income": [line("income", "Net income")],
            "eps_basic": [line("income", "Basic", decimal=True)],
            "eps_diluted": [line("income", "Diluted", decimal=True)],
        },
        "balance_sheets": {
            "total_assets": [line("balance", "Total assets")],
            "total_liabilities": [line("balance", "Total liabilities")],
            "stockholders_equity": [line("balance", "Total shareholders’ equity")],
            "cash_and_equivalents": [line("balance", "Cash and cash equivalents")],
            "total_debt": [line("debt_note", "Total term debt")],
            "short_term_debt": [line("balance", "Commercial paper")],
            "accounts_receivable": [line("balance", "Accounts receivable, net")],
            "total_current_assets": [line("balance", "Total current assets")],
            "total_current_liabilities": [line("balance", "Total current liabilities")],
        },
        "cash_flows": {
            "operating_cash_flow": [line("cash_flow", "Cash generated by operating activities")],
            "capital_expenditures": [
                line("cash_flow", "Payments for acquisition of property, plant and equipment", negate=True)],
            "depreciation_amortization": [line("cash_flow", "Depreciation and amortization")],
            "share_repurchases": [line("cash_flow", "Repurchases of common stock", negate=True)],
            "dividends_paid": [line("cash_flow", "Payments for dividends and dividend equivalents", negate=True)],
        },
    },
    "MSFT": {
        "income_statements": {
            "revenue": [line("income", "Total revenue")],
            "cost_of_revenue": [line("income", "Total cost of revenue")],
            "gross_profit": [line("income", "Gross margin")],
            "research_and_development": [line("income", "Research and development")],
            "total_operating_expenses": [
                line("segment_note", "Operating expenses", occurrence=-1, filings=(2025, 2026)),
                line("income", components=("Research and development", "Sales and marketing",
                                           "General and administrative")),
            ],
            "operating_income": [line("income", "Operating income")],
            "net_income": [line("income", "Net income")],
            "eps_basic": [line("income", "Basic", decimal=True)],
            "eps_diluted": [line("income", "Diluted", decimal=True)],
        },
        "balance_sheets": {
            "total_assets": [line("balance", "Total assets")],
            "total_liabilities": [line("balance", "Total liabilities")],
            "stockholders_equity": [line("balance", "Total stockholders’ equity")],
            "cash_and_equivalents": [line("balance", "Cash and cash equivalents")],
            "total_debt": [line("debt_note", "Total debt")],
            "short_term_debt": [line("balance", "Short-term debt", filings=(2024, 2025))],
            "accounts_receivable": [
                line("balance", "Accounts receivable, net of allowance for doubtful accounts of*")],
            "total_current_assets": [line("balance", "Total current assets")],
            "total_current_liabilities": [line("balance", "Total current liabilities")],
        },
        "cash_flows": {
            "operating_cash_flow": [line("cash_flow", "Net cash from operations")],
            "capital_expenditures": [line("cash_flow", "Additions to property and equipment", negate=True)],
            "depreciation_amortization": [line("cash_flow", "Depreciation, amortization, and other")],
            "share_repurchases": [line("cash_flow", "Common stock repurchased", negate=True)],
            "dividends_paid": [line("cash_flow", "Common stock cash dividends paid", negate=True)],
        },
    },
    "GOOGL": {
        "income_statements": {
            "revenue": [line("income", "Revenues")],
            "cost_of_revenue": [line("income", "Cost of revenues")],
            "research_and_development": [line("income", "Research and development")],
            "total_operating_expenses": [line("income", "Total costs and expenses")],
            "operating_income": [line("income", "Income from operations")],
            "net_income": [line("income", "Net income")],
            "eps_basic": [line("income", "Basic net income per share*", decimal=True)],
            "eps_diluted": [line("income", "Diluted net income per share*", decimal=True)],
        },
        "balance_sheets": {
            "total_assets": [line("balance", "Total assets")],
            "total_liabilities": [line("balance", "Total liabilities")],
            "stockholders_equity": [line("balance", "Total stockholders’ equity")],
            "cash_and_equivalents": [line("balance", "Cash and cash equivalents")],
            "total_debt": [
                line("debt_note", "2014-2020 Notes issuances", take="last", filings=(2023,)),
                line("debt_note", "Total face value of long-term debt", filings=(2024, 2025)),
            ],
            "accounts_receivable": [line("balance", "Accounts receivable, net")],
            "total_current_assets": [line("balance", "Total current assets")],
            "total_current_liabilities": [line("balance", "Total current liabilities")],
        },
        "cash_flows": {
            "operating_cash_flow": [line("cash_flow", "Net cash provided by operating activities")],
            "capital_expenditures": [line("cash_flow", "Purchases of property and equipment", negate=True)],
            "depreciation_amortization": [line("cash_flow", "Depreciation of property and equipment")],
            "share_repurchases": [line("cash_flow", "Repurchases of stock", negate=True)],
            "dividends_paid": [line("cash_flow", "Dividend payments", negate=True, filings=(2024, 2025))],
        },
    },
}

# Filings that print a different figure from the database, each with its reason.
# The build fails on any difference that is not listed here, and on any entry
# here that no longer occurs.
# (ticker, table, field, fiscal_year, filing fiscal year, printed figure, explanation)
KNOWN_DIFFERENCES = [
    ("MSFT", "cash_flows", "depreciation_amortization", 2024, 2024, "22,287",
     "As first reported. The FY2026 10-K recast the line to 20,958."),
    ("MSFT", "cash_flows", "depreciation_amortization", 2024, 2025, "22,287",
     "As reported before the recast in the FY2026 10-K (20,958)."),
    ("MSFT", "cash_flows", "depreciation_amortization", 2025, 2025, "34,153",
     "As first reported. The FY2026 10-K recast the line to 29,433."),
]
