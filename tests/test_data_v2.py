"""Checks on the v2 dataset in data/v2 (built by scripts/prepare_data_v2.py).

Offline and quick: network connections are refused for this module, no model
is called, and only the PDF pages that a number cites are opened. Running the
project's extractor over whole filings is slow; prepare_data_v2.py does it and
stores the result in data/v2/extraction_check.json, which is checked here.

What is covered:
- the v1 data (data/financials.db, data/pdfs) still has its pinned hashes;
- the corpus is the eleven expected PDFs and the manifest describes them;
- the database has the agreed tables, columns, years and row counts;
- v2 equals v1 for FY2023 to FY2025 in every v1 column;
- every hand-curated number is printed on the page it cites, and every page
  check stored in verified_values can be repeated;
- segments and regions sum to consolidated revenue, free cash flow is
  operating cash flow minus capital expenditures;
- the database can be rebuilt from the tracked extracts with no network.
"""
from __future__ import annotations

import hashlib
import json
import re
import socket
import sqlite3
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = PROJECT_ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.append(str(SCRIPTS))          # the data scripts import each other as top-level modules

import build_market_v2  # noqa: E402
import build_sqlite_v2  # noqa: E402
import curated_v2 as curated  # noqa: E402
import filing_pages  # noqa: E402
import filings_v2  # noqa: E402
import prepare_data_v2  # noqa: E402
import sec_http  # noqa: E402
import xbrl_extract  # noqa: E402

V1_DB = PROJECT_ROOT / "data" / "financials.db"
V1_PDFS = PROJECT_ROOT / "data" / "pdfs"
V2 = PROJECT_ROOT / "data" / "v2"
V2_DB = V2 / "financials.db"
V2_PDFS = V2 / "pdfs"

# The v1 data as it was when v2 was built. The golden question sets are scored against it.
V1_DB_SHA256 = "43b3406ffa3cfaa93a899fcb421cd8ef77d2a59b72d1a21d61c64b219a85de20"
V1_PDF_SHA256 = {
    "AAPL_FY2024_10-K.pdf": "9b7d14b629c8581933eada7016b2554510a9a37644f94949d583c420fe852d6f",
    "AAPL_FY2025_10-K.pdf": "fc620dcf5046431d327eecd048af3377eb838a174d631260617822958ccef18b",
    "GOOGL_FY2024_10-K.pdf": "ea32b1be98c2b439897cfd2b336a20013c473cb21bb99efd5934aa917c378a95",
    "GOOGL_FY2025_10-K.pdf": "543f4b5aa59a32f85f42dbf96aa07ef8879767d466fbe8c95c099f25b2f72f76",
    "MSFT_FY2024_10-K.pdf": "ff05905c6552e8361bae898e9d21eafea98c886146ad8bdc655b58b21a77b608",
    "MSFT_FY2025_10-K.pdf": "a6251c929a1979ddde00c8db0e4481e401c5112bc46fdfa915264e8a55120df0",
}
BROWSER_PRINT_SHA256 = {
    "AAPL_FY2023_10-K.pdf": "b1ff9fd515e11f58447ac47e4e8c31c0902224d75232b8223268458d282d3917",
    "GOOGL_FY2023_10-K.pdf": "1b30a7548be99696f04df033ce2af3c8063473df2435126cba3dc18fd8d556d5",
    "MSFT_FY2023_10-K.pdf": "8bd1453e9cd6ef5b28ac8d1b8440278a8f70f8bc4743b872e30aef326761aed4",
}

PDF_NAME = re.compile(r"^(AAPL|MSFT|GOOGL)_FY20\d\d_10-K\.pdf$")
UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")

EXPECTED_PDFS = {
    "AAPL": (2023, 2024, 2025, 2026),
    "MSFT": (2023, 2024, 2025, 2026),
    "GOOGL": (2023, 2024, 2025),            # Alphabet's FY2026 10-K is not due until early 2027
}
FISCAL_YEARS = {"AAPL": (2019, 2026), "MSFT": (2019, 2026), "GOOGL": (2019, 2025)}
ROW_COUNTS = {
    "companies": 3,
    "income_statements": 23,                # 8 + 8 + 7 fiscal years
    "balance_sheets": 23,
    "cash_flows": 23,
    "free_cash_flow": 23,
    "segment_revenue": 62,                  # AAPL 6 years x 5, MSFT 4 x 3, GOOGL 5 x 4
    "geographic_revenue": 67,               # AAPL 6 x 5, MSFT 6 x 2, GOOGL 5 x 5
    "segment_revenue_prior_basis": 12,      # MSFT 4 years x 3
    "data_sources": 76,                     # 3 companies x 23 statement fields + 7 revenue tables
    "value_provenance": 529,                # 23 fiscal years x 23 statement fields
}
# Share prices and earnings-release dates (scripts/build_market_v2.py, tested in tests/test_market_v2.py).
MARKET_OBJECTS = ("prices_daily", "earnings_events", "market_meta", "earnings_reactions", "annual_returns")
STATEMENT_TABLES = ("income_statements", "balance_sheets", "cash_flows")
REVENUE_TABLES = {
    "segment_revenue": "segment_name",
    "geographic_revenue": "region",
    "segment_revenue_prior_basis": "segment_name",
}
PER_SHARE_FIELDS = ("eps_basic", "eps_diluted")
OUTFLOW_FIELDS = ("capital_expenditures", "share_repurchases", "dividends_paid")
CASH_FLOW_FIELDS = ("operating_cash_flow", "capital_expenditures", "depreciation_amortization",
                    "share_repurchases", "dividends_paid")

# Every NULL in the statement tables, with the reason recorded in value_provenance.note.
EXPECTED_NULLS = {
    ("income_statements", "GOOGL", "gross_profit"): (2019, 2020, 2021, 2022, 2023, 2024, 2025),
    ("income_statements", "GOOGL", "eps_basic"): (2019,),
    ("income_statements", "GOOGL", "eps_diluted"): (2019,),
    ("balance_sheets", "MSFT", "short_term_debt"): (2020, 2021, 2022, 2026),
    ("cash_flows", "MSFT", "depreciation_amortization"): (2019, 2020),
    ("cash_flows", "GOOGL", "depreciation_amortization"): (2019, 2020),
}
# The only figures a filing of the corpus prints differently from the database:
# Microsoft's depreciation line before the FY2026 10-K recast it.
# (ticker, table, field, fiscal year, filing, page, printed figure, database figure in USD millions)
EXPECTED_DIFFERENCES = {
    ("MSFT", "cash_flows", "depreciation_amortization", 2024, "MSFT_FY2024_10-K.pdf", 57, "22,287", 20_958),
    ("MSFT", "cash_flows", "depreciation_amortization", 2024, "MSFT_FY2025_10-K.pdf", 50, "22,287", 20_958),
    ("MSFT", "cash_flows", "depreciation_amortization", 2025, "MSFT_FY2025_10-K.pdf", 50, "34,153", 29_433),
}
# Sentences that docs/phase3_data_notes.md and the notes in data_sources rely on.
STATEMENTS_QUOTED_IN_THE_NOTES = [
    ("MSFT_FY2025_10-K.pdf", 5, "In August 2024, we announced changes to the composition of our segments."),
    ("MSFT_FY2025_10-K.pdf", 35, "In August 2024, we announced changes to the composition of our segments."),
    ("MSFT_FY2025_10-K.pdf", 51, "In August 2024, we announced changes to the composition of our segments."),
    ("MSFT_FY2025_10-K.pdf", 52, "Prior period segment information has been recast to conform to the way we "
                                 "internally manage and monitor our business during fiscal year 2025."),
    ("MSFT_FY2023_10-K.pdf", 80, "We have recast certain prior period amounts to conform to the way we internally "
                                 "manage and monitor our business."),
    ("MSFT_FY2026_10-K.pdf", 52, "We have recast certain prior period amounts on our consolidated cash flows "
                                 "statements to conform to the current period presentation."),
    ("MSFT_FY2026_10-K.pdf", 52, "Recast of Certain Prior Period Information"),
    ("MSFT_FY2026_10-K.pdf", 66, "depreciation expense was $34.3 billion, $22.0 billion, and $15.2 billion"),
    ("MSFT_FY2026_10-K.pdf", 81, "Includes billings to OEMs and certain multinational organizations"),
    ("GOOGL_FY2023_10-K.pdf", 84, "beginning in the first quarter of 2023 DeepMind is reported as part of "
                                  "Alphabet-level activities instead of within Other Bets"),
    ("GOOGL_FY2023_10-K.pdf", 84, "Prior periods have been recast to conform to the current presentation."),
    ("GOOGL_FY2023_10-K.pdf", 84, "is reported within Alphabet-level activities prospectively beginning in the "
                                  "second quarter of 2023"),
    ("GOOGL_FY2023_10-K.pdf", 71, "the aggregate future principal payments for long-term debt, including finance "
                                  "lease liabilities"),
    ("GOOGL_FY2024_10-K.pdf", 38, "which were first paid in June 2024"),
    ("GOOGL_FY2024_10-K.pdf", 46, "which were first paid in June 2024"),
    ("GOOGL_FY2024_10-K.pdf", 90, "General AI model development teams previously under Google Research in our "
                                  "Google Services segment are reported within Alphabet-level activities "
                                  "prospectively beginning in the second quarter of 2024."),
    ("GOOGL_FY2024_10-K.pdf", 83, "total cash dividends, which were first paid in June 2024"),
    ("GOOGL_FY2023_10-K.pdf", 27, "We have never declared or paid any cash dividend on our common or capital stock."),
    ("AAPL_FY2026_10-K.pdf", 5, "Europe includes European countries, as well as India, the Middle East and Africa. "
                                "Greater China includes China mainland, Hong Kong and Taiwan."),
    ("AAPL_FY2026_10-K.pdf", 39, "Certain prior period amounts in the consolidated financial statements and "
                                 "accompanying notes have been reclassified to conform to the current period’s "
                                 "presentation."),
]


# ---- helpers ------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Nothing in this module may reach the network."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("tests/test_data_v2.py must not open a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def read_only(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


@pytest.fixture(scope="module")
def v2():
    conn = read_only(V2_DB)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def v1():
    conn = read_only(V1_DB)
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def manifest() -> dict:
    return json.loads((V2 / "manifest.json").read_text(encoding="utf-8"))


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def columns(conn: sqlite3.Connection, table: str) -> list[tuple[str, str]]:
    return [(row["name"], row["type"]) for row in conn.execute(f"PRAGMA table_info({table})")]


def number_tokens(source_file: str, page: int) -> set[str]:
    """Every figure printed on a page, as printed: '383,285', '(127)', '6.16'."""
    text = filing_pages.normalise(filing_pages.page_text(str(V2_PDFS / source_file), page))
    text = re.sub(r"\(\s*([\d,.]+)\s*\)", r"(\1)", text)           # Microsoft prints "(44,477 )"
    return set(re.findall(r"\(\d[\d,]*(?:\.\d+)?\)|\d[\d,]*(?:\.\d+)?", text))


def printed_figures(source_file: str, page: int, label: str) -> list[list[str]]:
    """The figures of every row on a page that carries a label.

    A row is a label line followed by its numbers. Microsoft's segment note
    (from the FY2025 10-K) prints the segment as a heading with a "Revenue" row
    under it, and the first heading can sit at the foot of the previous page.
    """
    path = str(V2_PDFS / source_file)
    text = filing_pages.page_text(path, page)
    found = [tokens for line, tokens in filing_pages.page_rows(text)
             if tokens and filing_pages.label_matches(line, label)]
    if page > 1:
        text = filing_pages.tail_lines(filing_pages.page_text(path, page - 1)) + "\n" + text
    nested = filing_pages.nested_row(text, label, "Revenue")
    if nested:
        found.append(nested)
    return found


def is_printed(source_file: str, page: int, label: str, token: str) -> bool:
    return any(token in figures for figures in printed_figures(source_file, page, label))


# ---- the v1 data is untouched ------------------------------------------------------

def test_v1_database_and_filings_are_byte_identical():
    assert sha256_of(V1_DB) == V1_DB_SHA256
    for name, expected in V1_PDF_SHA256.items():
        assert sha256_of(V1_PDFS / name) == expected, name
    assert sorted(path.name for path in V1_PDFS.glob("*.pdf")) == sorted(V1_PDF_SHA256)


def test_the_build_script_pins_the_same_v1_hashes():
    assert prepare_data_v2.V1_DB_SHA256 == V1_DB_SHA256
    assert prepare_data_v2.V1_PDF_SHA256 == V1_PDF_SHA256
    prepare_data_v2.check_v1_untouched(PROJECT_ROOT / "data")


def test_the_v2_builder_refuses_to_write_the_v1_database():
    with pytest.raises(ValueError, match="v1 database"):
        build_sqlite_v2.create_db(extract_dir=V2 / "xbrl_extract", pdf_dir=V2_PDFS, db_path=V1_DB)
    assert sha256_of(V1_DB) == V1_DB_SHA256


# ---- the corpus ----------------------------------------------------------------------

def test_corpus_is_the_eleven_expected_filings():
    names = sorted(path.name for path in V2_PDFS.iterdir() if not path.name.startswith("."))
    expected = sorted(f"{ticker}_FY{year}_10-K.pdf" for ticker, years in EXPECTED_PDFS.items() for year in years)
    assert names == expected
    assert len(names) == 11
    assert all(PDF_NAME.match(name) for name in names)
    assert sorted(filings_v2.pdf_name(filing) for filing in filings_v2.V2_FILINGS) == expected


def test_v1_filings_are_copied_unchanged():
    for name, expected in V1_PDF_SHA256.items():
        assert sha256_of(V2_PDFS / name) == expected, name


def test_browser_prints_are_kept_aside():
    alt = V2 / "pdfs_alt"
    assert sorted(path.name for path in alt.glob("*.pdf")) == sorted(BROWSER_PRINT_SHA256)
    for name, expected in BROWSER_PRINT_SHA256.items():
        assert sha256_of(alt / name) == expected, name
        assert sha256_of(V2_PDFS / name) != expected, f"{name}: the corpus should hold the Playwright render"
    assert (alt / "README.md").is_file()


def test_manifest_describes_every_pdf(manifest):
    by_file = {entry["file"]: entry for entry in manifest["pdfs"]}
    assert sorted(by_file) == sorted(f"data/v2/pdfs/{path.name}" for path in V2_PDFS.glob("*.pdf"))
    filings = {filings_v2.pdf_name(filing): filing for filing in filings_v2.V2_FILINGS}
    for file, entry in by_file.items():
        path = PROJECT_ROOT / file
        filing = filings[path.name]
        assert entry["sha256"] == sha256_of(path), file
        assert entry["bytes"] == path.stat().st_size, file
        assert entry["pages"] == filing_pages.page_count(path), file
        for key in ("ticker", "fiscal_year", "period_end", "form", "accession", "filed"):
            assert entry[key] == filing[key], (file, key)
        assert path.name == f"{entry['ticker']}_FY{entry['fiscal_year']}_10-K.pdf"
        assert entry["period_end"].startswith(str(entry["fiscal_year"]))
        assert entry["source_url"].startswith("https://www.sec.gov/Archives/edgar/data/")
        assert entry["accession"].replace("-", "") in entry["source_url"]
        assert UTC_TIME.match(entry["pdf_created_at"]), file
        if entry["produced_by"] == "copied-from-v1":
            assert entry["sha256"] == V1_PDF_SHA256[path.name]
            assert sha256_of(PROJECT_ROOT / entry["copied_from"]) == entry["sha256"]
            assert entry["downloaded_at"] is None and entry["download_note"]
        else:
            assert entry["produced_by"] == "playwright-render"
            assert UTC_TIME.match(entry["downloaded_at"]), file
            assert SHA256.match(entry["source_sha256"]), file
            assert entry["downloaded_at"] <= entry["pdf_created_at"]
    assert sum(entry["produced_by"] == "copied-from-v1" for entry in by_file.values()) == 6
    assert sum(entry["produced_by"] == "playwright-render" for entry in by_file.values()) == 5

    alternates = {Path(entry["file"]).name: entry for entry in manifest["alternate_pdfs"]}
    assert sorted(alternates) == sorted(BROWSER_PRINT_SHA256)
    for name, entry in alternates.items():
        assert entry["produced_by"] == "browser-print"
        assert entry["sha256"] == BROWSER_PRINT_SHA256[name]
        assert entry["pages"] == filing_pages.page_count(PROJECT_ROOT / entry["file"])


def test_manifest_records_the_xbrl_snapshots(manifest):
    assert [entry["ticker"] for entry in manifest["xbrl"]] == ["AAPL", "MSFT", "GOOGL"]
    for entry in manifest["xbrl"]:
        path = PROJECT_ROOT / entry["extract"]
        extract = json.loads(path.read_text(encoding="utf-8"))
        assert entry["extract_sha256"] == sha256_of(path)
        assert entry["source_url"] == extract["source_url"]
        assert entry["source_url"] == xbrl_extract.COMPANYFACTS_URL.format(cik=xbrl_extract.CIKS[entry["ticker"]])
        assert entry["source_url"].startswith("https://data.sec.gov/api/xbrl/companyfacts/CIK")
        assert entry["downloaded_at"] == extract["downloaded_at"] and UTC_TIME.match(entry["downloaded_at"])
        assert entry["response_sha256"] == extract["response_sha256"] and SHA256.match(entry["response_sha256"])
        facts = [fact for body in extract["concepts"].values() for unit in body["units"].values() for fact in unit]
        assert entry["facts"] == len(facts) and entry["concepts"] == len(extract["concepts"])
        assert {fact["form"] for fact in facts} == {"10-K"}, "the extract keeps annual 10-K facts only"
    counts = manifest["database"]["row_counts"]
    assert {table: counts[table] for table in ROW_COUNTS} == ROW_COUNTS


def test_edgar_confirms_the_corpus_and_alphabet_fy2026_is_not_filed(manifest):
    summary = json.loads((V2 / "edgar_10k_filings.json").read_text(encoding="utf-8"))
    assert summary["problems"] == []
    assert sorted(summary["corpus_filings_confirmed"]) == sorted(
        filings_v2.stem(filing) for filing in filings_v2.V2_FILINGS)
    for filing in filings_v2.V2_FILINGS:
        company = summary["companies"][filing["ticker"]]
        assert company["source_url"] == f"https://data.sec.gov/submissions/CIK{filings_v2.CIKS[filing['ticker']]}.json"
        assert UTC_TIME.match(company["downloaded_at"])
        row = next(row for row in company["annual_filings"] if row["accession"] == filing["accession"])
        assert row["form"] == "10-K"
        assert row["report_date"] == filing["period_end"]
        assert row["filed"] == filing["filed"]
        assert row["url"] == filing["url"]
    # The newest annual report on EDGAR is in the corpus for each company.
    for ticker, (_first, last) in FISCAL_YEARS.items():
        newest = summary["companies"][ticker]["annual_filings"][0]
        assert newest["report_date"].startswith(str(last)), ticker
    (pending,) = summary["not_yet_filed"]
    assert (pending["ticker"], pending["fiscal_year"], pending["period_end"]) == ("GOOGL", 2026, "2026-12-31")
    assert pending["status"] == "not filed"
    assert UTC_TIME.match(pending["checked_at"])
    assert pending["latest_annual_filing_on_edgar"]["report_date"] == "2025-12-31"
    assert not [row for row in summary["companies"]["GOOGL"]["annual_filings"] if row["report_date"] >= "2026"]
    assert manifest["edgar_confirmation"]["not_yet_filed"][0]["status"] == "not filed"


def test_extraction_check_covers_every_filing(manifest):
    """The stored result of running app/tools/pdf_tool.py over each PDF belongs to the files on disk."""
    check = json.loads((V2 / "extraction_check.json").read_text(encoding="utf-8"))
    by_file = {entry["file"]: entry for entry in check["filings"]}
    assert sorted(by_file) == sorted(path.name for path in V2_PDFS.glob("*.pdf"))
    for entry in manifest["pdfs"]:
        info = by_file[Path(entry["file"]).name]
        assert info["sha256"] == entry["sha256"], f"{info['file']}: re-run scripts/prepare_data_v2.py --skip-download"
        assert info["pages"] == entry["pages"]
        assert info["missing_items"] == []
        starts = [info["section_starts"][code] for code in ("1", "1A", "1B", "7", "7A", "8")]
        assert all(isinstance(page, int) for page in starts) and starts == sorted(starts), info["file"]
        assert info["print_artifact_lines_in_chunks_total"] == 0
        assert info["chunks"] > 50 and info["table_rows_in_chunks"] > 300
    assert sum(info["chunks"] for info in by_file.values()) == 1155


# ---- the scripts ---------------------------------------------------------------------

def test_v1_download_scripts_keep_their_interface():
    """download_filings imports Playwright, so its source is read rather than imported."""
    filings_source = (SCRIPTS / "download_filings.py").read_text(encoding="utf-8")
    xbrl_source = (SCRIPTS / "download_xbrl.py").read_text(encoding="utf-8")
    assert len(re.findall(r'"url": "https://www\.sec\.gov/Archives/edgar/data/', filings_source)) == 6
    for year in ("FY2024", "FY2025"):
        assert filings_source.count(f'"year": "{year}"') == 3
    assert "filings: list[dict] | None = None" in filings_source
    assert "def download_companyfacts(out_dir: Path, pause_seconds: float = 0.5)" in xbrl_source
    for source in (filings_source, xbrl_source):
        assert "sec_headers()" in source
        assert '"User-Agent"' not in source, "the User-Agent must come from SEC_USER_AGENT"


def test_no_script_or_tracked_data_file_carries_an_email_address():
    """The SEC User-Agent (a name and an e-mail address) lives in .env only."""
    scripts = ["download_filings.py", "download_xbrl.py", "sec_http.py", "filings_v2.py", "xbrl_extract.py",
               "prepare_data_v2.py", "build_sqlite_v2.py", "curated_v2.py", "filing_pages.py", "check_extraction.py"]
    for name in scripts:
        found = set(EMAIL.findall((SCRIPTS / name).read_text(encoding="utf-8")))
        assert found <= {"your.email@example.com"}, name
    data_files = [V2 / "manifest.json", V2 / "edgar_10k_filings.json", V2 / "extraction_check.json",
                  V2 / "pdfs_alt" / "README.md", *sorted((V2 / "xbrl_extract").glob("*.json"))]
    for path in data_files:
        assert not EMAIL.search(path.read_text(encoding="utf-8")), path.name


def test_missing_sec_user_agent_is_a_clear_error(monkeypatch, tmp_path):
    monkeypatch.delenv(sec_http.USER_AGENT_VARIABLE, raising=False)
    monkeypatch.setattr(sec_http, "PROJECT_ROOT", tmp_path)        # no .env to fall back on
    with pytest.raises(RuntimeError, match="SEC_USER_AGENT is not set"):
        sec_http.sec_headers()


def test_sec_requests_declare_the_configured_user_agent_and_stay_on_sec_hosts(monkeypatch):
    monkeypatch.setenv(sec_http.USER_AGENT_VARIABLE, "Example Researcher researcher@example.com")
    assert sec_http.sec_headers() == {"User-Agent": "Example Researcher researcher@example.com",
                                      "Accept-Encoding": "gzip, deflate"}
    session = sec_http.PoliteSession()
    assert session.headers["User-Agent"] == "Example Researcher researcher@example.com"
    assert session.min_interval >= 0.5, "at most about two requests per second"
    with pytest.raises(ValueError, match="refusing to request"):
        session.get("https://example.com/")
    assert session.request_count == 0
    session.close()


# ---- the database: shape -------------------------------------------------------------

def test_schema_keeps_the_v1_columns_and_adds_the_new_tables(v1, v2):
    for table in ("companies", "income_statements", "balance_sheets"):
        assert columns(v2, table) == columns(v1, table), table
    for table in ("segment_revenue", "geographic_revenue"):
        assert columns(v2, table) == columns(v1, table) + [("source_file", "TEXT"), ("source_page", "INTEGER")]
    assert columns(v2, "segment_revenue_prior_basis") == columns(v2, "segment_revenue") + [("basis_note", "TEXT")]
    assert [name for name, _type in columns(v2, "cash_flows")] == [
        "id", "company_ticker", "fiscal_year", "period_start", "period_end", "period_type", *CASH_FLOW_FIELDS]
    assert [name for name, _type in columns(v2, "free_cash_flow")] == [
        "company_ticker", "fiscal_year", "period_end", "operating_cash_flow", "capital_expenditures",
        "free_cash_flow"]
    assert [name for name, _type in columns(v2, "data_sources")] == [
        "table_name", "company_ticker", "field", "xbrl_tag", "filing_label", "note"]
    assert [name for name, _type in columns(v2, "verified_values")] == [
        "table_name", "company_ticker", "fiscal_year", "field", "value", "source_file", "source_page",
        "printed_label", "printed_value", "matches", "note"]
    unique = [
        [row["name"] for row in v2.execute(f"PRAGMA index_info({index['name']})")]
        for index in v2.execute("PRAGMA index_list(cash_flows)") if index["unique"]
    ]
    assert ["company_ticker", "period_end", "period_type"] in unique
    kinds = dict(v2.execute("SELECT name, type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall())
    assert kinds["free_cash_flow"] == "view"
    assert sorted(kinds) == sorted([*ROW_COUNTS, "verified_values", *MARKET_OBJECTS])


def test_the_market_objects_in_the_v2_database_are_those_of_the_standalone_build(v2, manifest):
    """One database for the agents' SQL tool: the price and earnings objects are added to it by the rebuild."""
    standalone = sqlite3.connect((V2 / "market.db").resolve().as_uri() + "?mode=ro", uri=True)
    try:
        for name in MARKET_OBJECTS:
            order = "ORDER BY 1, 2"
            assert v2.execute(f"SELECT sql FROM sqlite_master WHERE name = '{name}'").fetchone()[0] == \
                standalone.execute(f"SELECT sql FROM sqlite_master WHERE name = '{name}'").fetchone()[0], name
            mine = [tuple(row) for row in v2.execute(f"SELECT * FROM {name} {order}")]
            assert mine and mine == [tuple(row) for row in standalone.execute(f"SELECT * FROM {name} {order}")], name
    finally:
        standalone.close()
    assert sorted(manifest["database"]["market_objects"]["objects"]) == sorted(MARKET_OBJECTS)
    assert all(name in manifest["database"]["row_counts"] for name in MARKET_OBJECTS)


def test_row_counts(v2):
    for table, expected in ROW_COUNTS.items():
        assert v2.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == expected, table
    per_company = {
        "income_statements": {"AAPL": 8, "MSFT": 8, "GOOGL": 7},
        "balance_sheets": {"AAPL": 8, "MSFT": 8, "GOOGL": 7},
        "cash_flows": {"AAPL": 8, "MSFT": 8, "GOOGL": 7},
        "segment_revenue": {"AAPL": 30, "MSFT": 12, "GOOGL": 20},
        "geographic_revenue": {"AAPL": 30, "MSFT": 12, "GOOGL": 25},
        "segment_revenue_prior_basis": {"MSFT": 12},
    }
    for table, expected in per_company.items():
        found = dict(v2.execute(f"SELECT company_ticker, COUNT(*) FROM {table} GROUP BY 1").fetchall())
        assert found == expected, table
    assert v2.execute("SELECT COUNT(*) FROM verified_values").fetchone()[0] >= 900


def test_fiscal_year_ranges(v2):
    for table in STATEMENT_TABLES:
        for ticker, (first, last) in FISCAL_YEARS.items():
            years = [row[0] for row in v2.execute(
                f"SELECT fiscal_year FROM {table} WHERE company_ticker = ? ORDER BY 1", (ticker,))]
            assert years == list(range(first, last + 1)), (table, ticker)
        for row in v2.execute(f"SELECT company_ticker, fiscal_year, period_end, period_type FROM {table}"):
            assert row["period_type"] == "FY"
            assert row["fiscal_year"] == int(row["period_end"][:4]), "fiscal_year is the year of period_end"
    # Fiscal year ends: Apple late September, Microsoft June 30, Alphabet December 31.
    for row in v2.execute("SELECT company_ticker, period_start, period_end FROM income_statements"):
        month_day = row["period_end"][5:]
        assert {"AAPL": month_day.startswith("09-"), "MSFT": month_day == "06-30",
                "GOOGL": month_day == "12-31"}[row["company_ticker"]]
        assert row["period_start"] < row["period_end"]
    # The statement tables share one set of periods.
    periods = [v2.execute(f"SELECT company_ticker, period_end FROM {table} ORDER BY 1, 2").fetchall()
               for table in STATEMENT_TABLES]
    as_tuples = [[tuple(row) for row in rows] for rows in periods]
    assert as_tuples[0] == as_tuples[1] == as_tuples[2]
    # Curated tables cover only years that a 10-K of the corpus prints (three years per filing).
    expected_years = {
        "segment_revenue": {"AAPL": (2021, 2026), "MSFT": (2023, 2026), "GOOGL": (2021, 2025)},
        "geographic_revenue": {"AAPL": (2021, 2026), "MSFT": (2021, 2026), "GOOGL": (2021, 2025)},
        "segment_revenue_prior_basis": {"MSFT": (2021, 2024)},
    }
    for table, expected in expected_years.items():
        found = {row[0]: (row[1], row[2], row[3]) for row in v2.execute(
            f"SELECT company_ticker, MIN(fiscal_year), MAX(fiscal_year), COUNT(DISTINCT fiscal_year) "
            f"FROM {table} GROUP BY 1")}
        assert {ticker: years[:2] for ticker, years in found.items()} == expected, table
        assert all(count == last - first + 1 for first, last, count in found.values()), f"{table}: a year is missing"
        for row in v2.execute(f"SELECT t.company_ticker, t.period_end, t.fiscal_year, i.fiscal_year AS income_year "
                              f"FROM {table} t LEFT JOIN income_statements i ON i.company_ticker = t.company_ticker "
                              f"AND i.period_end = t.period_end AND i.period_type = t.period_type"):
            assert row["fiscal_year"] == row["income_year"], f"{table}: {tuple(row)} has no income statement"


def test_no_null_revenue_and_only_the_documented_nulls(v2):
    assert v2.execute("SELECT COUNT(*) FROM income_statements WHERE revenue IS NULL").fetchone()[0] == 0
    found: dict[tuple[str, str, str], tuple[int, ...]] = {}
    for table in STATEMENT_TABLES:
        fields = [name for name, _type in columns(v2, table)
                  if name not in ("id", "company_ticker", "fiscal_year", "period_start", "period_end", "period_type")]
        for row in v2.execute(f"SELECT * FROM {table} ORDER BY company_ticker, fiscal_year"):
            for field in fields:
                if row[field] is None:
                    key = (table, row["company_ticker"], field)
                    found[key] = found.get(key, ()) + (row["fiscal_year"],)
    assert found == EXPECTED_NULLS
    # Each NULL has its reason on record.
    for (table, ticker, field), years in EXPECTED_NULLS.items():
        for year in years:
            row = v2.execute("SELECT value, origin, pdf_check, note FROM value_provenance WHERE table_name = ? "
                             "AND company_ticker = ? AND fiscal_year = ? AND field = ?",
                             (table, ticker, year, field)).fetchone()
            assert (row["value"], row["origin"], row["pdf_check"]) == (None, "none", "not-applicable")
            assert row["note"] and len(row["note"]) > 40


# ---- the database: values ------------------------------------------------------------

def test_v2_equals_v1_for_fy2023_to_fy2025(v1, v2):
    keys = {
        "companies": ("ticker",),
        "income_statements": ("company_ticker", "period_end", "period_type"),
        "balance_sheets": ("company_ticker", "period_end", "period_type"),
        "segment_revenue": ("company_ticker", "period_end", "period_type", "segment_name"),
        "geographic_revenue": ("company_ticker", "period_end", "period_type", "region"),
    }
    compared, differences = 0, []
    for table, key in keys.items():
        v1_columns = [name for name, _type in columns(v1, table) if name != "id"]
        where = " AND ".join(f"{column} = ?" for column in key)
        v1_rows = v1.execute(f"SELECT * FROM {table}").fetchall()
        for old in v1_rows:
            new = v2.execute(f"SELECT * FROM {table} WHERE {where}", [old[column] for column in key]).fetchone()
            if new is None:
                differences.append((table, tuple(old[column] for column in key), "missing in v2"))
                continue
            for column in v1_columns:
                compared += 1
                if old[column] != new[column] or type(old[column]) is not type(new[column]):
                    differences.append((table, tuple(old[column] for column in key), column, old[column], new[column]))
        if table != "companies":
            # v2 has no row in v1's years that v1 lacks (same segment and region names).
            assert {row["fiscal_year"] for row in v1_rows} == {2023, 2024, 2025}
            in_v1_years = v2.execute(f"SELECT COUNT(*) FROM {table} WHERE fiscal_year BETWEEN 2023 AND 2025")
            assert in_v1_years.fetchone()[0] == len(v1_rows), table
    assert differences == []
    assert compared == 693        # 18 + 9 x 14 + 9 x 13 + 36 x 6 + 36 x 6
    hedging = v2.execute("SELECT COUNT(*) FROM segment_revenue WHERE segment_name = 'Hedging gains (losses)'"
                         ).fetchone()[0], v2.execute(
        "SELECT COUNT(*) FROM geographic_revenue WHERE region = 'Hedging gains (losses)'").fetchone()[0]
    assert hedging == (5, 5), "Alphabet's hedging row is in both tables for each of its five years"


def test_free_cash_flow_is_operating_cash_flow_minus_capital_expenditures(v2):
    rows = v2.execute(
        "SELECT f.*, c.operating_cash_flow AS ocf, c.capital_expenditures AS capex FROM free_cash_flow f "
        "JOIN cash_flows c ON c.company_ticker = f.company_ticker AND c.period_end = f.period_end").fetchall()
    assert len(rows) == 23
    for row in rows:
        assert row["operating_cash_flow"] == row["ocf"] and row["capital_expenditures"] == row["capex"]
        assert row["free_cash_flow"] == row["ocf"] - row["capex"]
        assert row["free_cash_flow"] is not None and row["free_cash_flow"] < row["ocf"]


def test_cash_paid_is_stored_as_a_positive_number(v2):
    for row in v2.execute("SELECT * FROM cash_flows"):
        label = (row["company_ticker"], row["fiscal_year"])
        assert row["operating_cash_flow"] > 0 and row["capital_expenditures"] > 0, label
        assert row["share_repurchases"] > 0 and row["dividends_paid"] >= 0, label
        for field in CASH_FLOW_FIELDS:
            assert row[field] is None or row[field] % 1_000_000 == 0, f"{label} {field}: raw USD in whole millions"
    # Alphabet paid its first dividend in June 2024.
    alphabet = dict(v2.execute("SELECT fiscal_year, dividends_paid FROM cash_flows WHERE company_ticker = 'GOOGL'"))
    assert [year for year, paid in sorted(alphabet.items()) if paid == 0] == [2019, 2020, 2021, 2022, 2023]


def test_segments_and_regions_sum_to_consolidated_revenue(v2):
    """Tolerance: none. Every table reconciles to the dollar for every company and year it covers.

    The one thing to know: Alphabet's rows include 'Hedging gains (losses)', a
    reconciling item; without it Alphabet's segments and regions do not add up.
    """
    for table, name_column in REVENUE_TABLES.items():
        totals = v2.execute(
            f"SELECT t.company_ticker, t.fiscal_year, SUM(t.revenue) AS total, i.revenue, "
            f"SUM(CASE WHEN t.{name_column} = 'Hedging gains (losses)' THEN t.revenue ELSE 0 END) AS hedging "
            f"FROM {table} t JOIN income_statements i ON i.company_ticker = t.company_ticker "
            f"AND i.period_end = t.period_end GROUP BY 1, 2").fetchall()
        assert totals, table
        for row in totals:
            assert row["total"] == row["revenue"], (table, row["company_ticker"], row["fiscal_year"])
            if row["company_ticker"] == "GOOGL":
                assert row["hedging"] != 0 and row["total"] - row["hedging"] != row["revenue"]
            else:
                assert row["hedging"] == 0


def test_microsoft_segment_bases_are_kept_apart(v2):
    current = {(row[0], row[1]): row[2] for row in v2.execute(
        "SELECT fiscal_year, segment_name, revenue FROM segment_revenue WHERE company_ticker = 'MSFT'")}
    prior = {(row[0], row[1]): row[2] for row in v2.execute(
        "SELECT fiscal_year, segment_name, revenue FROM segment_revenue_prior_basis")}
    assert sorted({year for year, _name in current}) == [2023, 2024, 2025, 2026]
    assert sorted({year for year, _name in prior}) == [2021, 2022, 2023, 2024]
    segments = {"Productivity and Business Processes", "Intelligent Cloud", "More Personal Computing"}
    assert {name for _year, name in current} == {name for _year, name in prior} == segments
    # Same total, different composition, in the two years both tables hold.
    for year in (2023, 2024):
        assert sum(current[(year, name)] for name in segments) == sum(prior[(year, name)] for name in segments)
        assert all(current[(year, name)] != prior[(year, name)] for name in segments), year
    # Each basis comes only from filings that used it.
    sources = lambda table: {row[0] for row in v2.execute(                      # noqa: E731
        f"SELECT DISTINCT source_file FROM {table} WHERE company_ticker = 'MSFT'")}
    assert sources("segment_revenue") == {"MSFT_FY2025_10-K.pdf", "MSFT_FY2026_10-K.pdf"}
    assert sources("segment_revenue_prior_basis") == {"MSFT_FY2023_10-K.pdf", "MSFT_FY2024_10-K.pdf"}
    notes = {row[0] for row in v2.execute("SELECT basis_note FROM segment_revenue_prior_basis")}
    assert len(notes) == 1 and "August 2024" in next(iter(notes))
    assert v2.execute("SELECT COUNT(*) FROM segment_revenue_prior_basis WHERE company_ticker != 'MSFT'"
                      ).fetchone()[0] == 0


# ---- the database: every number against the page it cites ----------------------------

def test_figures_are_formatted_as_the_filings_print_them():
    assert filing_pages.format_millions(383_285_000_000) == "383,285"
    assert filing_pages.format_millions(753_000_000) == "753"
    assert filing_pages.format_millions(-127_000_000) == "(127)"
    with pytest.raises(ValueError):
        filing_pages.format_millions(1_500_000_001)
    assert filing_pages.parse_number("(10,959)") == -10959.0 and filing_pages.parse_number("6.16") == 6.16


def test_curated_numbers_are_printed_on_their_cited_pages(v2):
    """Every segment and region figure: on the cited page, in millions with separators, brackets if negative."""
    checked = 0
    for table, name_column in REVENUE_TABLES.items():
        for row in v2.execute(f"SELECT * FROM {table}"):
            where = f"{table} {row['company_ticker']} FY{row['fiscal_year']} {row[name_column]}: " \
                    f"{row['source_file']} p{row['source_page']}"
            assert PDF_NAME.match(row["source_file"]) and row["source_file"].startswith(row["company_ticker"]), where
            token = filing_pages.format_millions(row["revenue"])
            assert token in number_tokens(row["source_file"], row["source_page"]), where
            assert is_printed(row["source_file"], row["source_page"], row[name_column], token), where
            # A year is taken from a filing that prints it: its own 10-K or one of the next two.
            filing_year = int(row["source_file"].split("_FY")[1][:4])
            assert 0 <= filing_year - row["fiscal_year"] <= 2, where
            checked += 1
    assert checked == 62 + 67 + 12
    # Values read off a statement because companyfacts does not carry them.
    for ticker, table, field, year, value, source_file, source_page, label in curated.FILING_VALUES:
        stored = v2.execute(f"SELECT {field} FROM {table} WHERE company_ticker = ? AND fiscal_year = ?",
                            (ticker, year)).fetchone()[0]
        assert stored == value
        assert is_printed(source_file, source_page, label, filing_pages.format_millions(value)), (field, year)


def test_revenue_rows_come_from_the_most_recent_filing_that_prints_the_year(v2):
    newest = {"AAPL": 2026, "MSFT": 2026, "GOOGL": 2025}
    for table in ("segment_revenue", "geographic_revenue"):
        for row in v2.execute(f"SELECT DISTINCT company_ticker, fiscal_year, source_file FROM {table}"):
            expected = min(row["fiscal_year"] + 2, newest[row["company_ticker"]])
            assert row["source_file"] == f"{row['company_ticker']}_FY{expected}_10-K.pdf", tuple(row)
    # The prior basis is capped at the FY2024 10-K, the last one that used it.
    for row in v2.execute("SELECT DISTINCT fiscal_year, source_file FROM segment_revenue_prior_basis"):
        assert row["source_file"] == f"MSFT_FY{min(row['fiscal_year'] + 2, 2024)}_10-K.pdf", tuple(row)


def test_every_stored_page_check_can_be_repeated(v2):
    """verified_values says which page prints which figure; read the pages again and compare."""
    rows = v2.execute("SELECT * FROM verified_values").fetchall()
    differences = set()
    for row in rows:
        where = f"{row['table_name']}.{row['field']} {row['company_ticker']} FY{row['fiscal_year']}: " \
                f"{row['source_file']} p{row['source_page']}"
        if row["note"] == "Stated in a sentence, not in a table.":
            page = filing_pages.normalise(filing_pages.page_text(str(V2_PDFS / row["source_file"]), row["source_page"]))
            assert filing_pages.normalise(row["printed_label"]) in page, where
            assert row["matches"] == 1
            continue
        labels, tokens = row["printed_label"].split(" + "), row["printed_value"].split(" + ")
        assert len(labels) == len(tokens), where
        for label, token in zip(labels, tokens):
            assert is_printed(row["source_file"], row["source_page"], label, token), f"{where}: {label} {token}"
        printed = sum(filing_pages.parse_number(token) for token in tokens)
        if row["field"] in PER_SHARE_FIELDS:
            equal = abs(printed - row["value"]) < 0.005
        elif row["field"] in OUTFLOW_FIELDS:
            equal = round(-printed * 1_000_000) == row["value"]      # printed in brackets, stored positive
        else:
            equal = round(printed * 1_000_000) == row["value"]
        assert equal == bool(row["matches"]), where
        if not row["matches"]:
            assert row["note"], f"{where}: a difference needs its explanation"
            differences.add((row["company_ticker"], row["table_name"], row["field"], row["fiscal_year"],
                             row["source_file"], row["source_page"], row["printed_value"],
                             row["value"] // 1_000_000))
    assert differences == EXPECTED_DIFFERENCES
    assert len(rows) == 916


def test_page_checks_refer_to_the_values_in_the_tables(v2):
    for row in v2.execute("SELECT * FROM verified_values"):
        table, ticker, year, field = row["table_name"], row["company_ticker"], row["fiscal_year"], row["field"]
        if table in REVENUE_TABLES:
            stored = v2.execute(
                f"SELECT revenue FROM {table} WHERE company_ticker = ? AND fiscal_year = ? AND "
                f"{REVENUE_TABLES[table]} = ?", (ticker, year, field)).fetchone()
        else:
            assert table in STATEMENT_TABLES and field in [name for name, _type in columns(v2, table)]
            stored = v2.execute(f"SELECT {field} FROM {table} WHERE company_ticker = ? AND fiscal_year = ?",
                                (ticker, year)).fetchone()
        assert stored is not None and stored[0] == row["value"], (table, ticker, year, field)
        assert row["source_file"].startswith(ticker + "_FY")


def test_provenance_covers_every_statement_value(v2):
    confirmed = {tuple(row) for row in v2.execute(
        "SELECT DISTINCT table_name, company_ticker, fiscal_year, field FROM verified_values WHERE matches = 1")}
    seen = 0
    for table in STATEMENT_TABLES:
        fields = [name for name, _type in columns(v2, table)
                  if name not in ("id", "company_ticker", "fiscal_year", "period_start", "period_end", "period_type")]
        for row in v2.execute(f"SELECT * FROM {table}"):
            for field in fields:
                key = (table, row["company_ticker"], row["fiscal_year"], field)
                record = v2.execute(
                    "SELECT * FROM value_provenance WHERE table_name = ? AND company_ticker = ? AND fiscal_year = ? "
                    "AND field = ?", key).fetchone()
                assert record is not None, key
                assert record["value"] == row[field], key
                seen += 1
                if row[field] is None:
                    assert (record["origin"], record["pdf_check"]) == ("none", "not-applicable"), key
                    continue
                assert record["origin"] in ("xbrl", "xbrl-derived", "filing", "filing-statement"), key
                assert record["pdf_check"] == ("verified" if key in confirmed else "xbrl-only"), key
                if record["origin"] == "xbrl":
                    assert record["xbrl_tag"] and record["accession"] and record["filed"], key
                if record["origin"] in ("filing", "filing-statement"):
                    assert record["pdf_check"] == "verified", f"{key}: taken from a filing, so a page must show it"
                # A 10-K prints three years of flows and two year-end balance sheets, and the oldest
                # filing of the corpus is FY2023: older values cannot be checked against a page.
                first_printed = 2022 if table == "balance_sheets" else 2021
                if row["fiscal_year"] >= first_printed:
                    assert record["pdf_check"] == "verified", key
                elif record["origin"] in ("xbrl", "xbrl-derived"):
                    assert record["pdf_check"] == "xbrl-only", key
    assert seen == 529 == v2.execute("SELECT COUNT(*) FROM value_provenance").fetchone()[0]
    by_check = dict(v2.execute("SELECT pdf_check, COUNT(*) FROM value_provenance GROUP BY 1").fetchall())
    assert by_check == {"verified": 359, "xbrl-only": 153, "not-applicable": 17}


def test_every_cash_flow_value_from_fy2021_is_checked_on_a_filing_page(v2):
    for ticker, (_first, last) in FISCAL_YEARS.items():
        statement_pages = {
            (curated.filing_file(ticker, filing_year), page)
            for filing_year, pages in curated.STATEMENT_PAGES[ticker].items() for page in pages["cash_flow"]
        }
        for field in CASH_FLOW_FIELDS:
            for year in range(2021, last + 1):
                checks = v2.execute(
                    "SELECT source_file, source_page, note FROM verified_values WHERE table_name = 'cash_flows' "
                    "AND company_ticker = ? AND field = ? AND fiscal_year = ? AND matches = 1",
                    (ticker, field, year)).fetchall()
                assert checks, (ticker, field, year)
                on_statement = [row for row in checks if (row["source_file"], row["source_page"]) in statement_pages]
                if (ticker, field, year) == ("GOOGL", "dividends_paid", 2021):
                    # No dividend line on the statement before Alphabet paid one; the FY2023 10-K says so in words.
                    assert not on_statement and checks[0]["note"] == "Stated in a sentence, not in a table."
                else:
                    assert on_statement, (ticker, field, year)


def test_data_sources_document_every_field(v2):
    documented = {(row["table_name"], row["company_ticker"], row["field"]): row
                  for row in v2.execute("SELECT * FROM data_sources")}
    for table in STATEMENT_TABLES:
        fields = [name for name, _type in columns(v2, table)
                  if name not in ("id", "company_ticker", "fiscal_year", "period_start", "period_end", "period_type")]
        for ticker in FISCAL_YEARS:
            for field in fields:
                assert (table, ticker, field) in documented, (table, ticker, field)
    for ticker in FISCAL_YEARS:
        for field in CASH_FLOW_FIELDS:
            row = documented[("cash_flows", ticker, field)]
            assert row["filing_label"], f"{ticker} {field}: the line label of the cash flow statement"
            if (ticker, field) == ("MSFT", "depreciation_amortization"):
                assert row["xbrl_tag"] is None and "not from companyfacts" in row["note"]
            else:
                assert row["xbrl_tag"], (ticker, field)
            if field in OUTFLOW_FIELDS:
                assert "positive" in row["note"], (ticker, field)
    assert documented[("cash_flows", "AAPL", "capital_expenditures")]["xbrl_tag"] == \
        "PaymentsToAcquirePropertyPlantAndEquipment"
    assert documented[("cash_flows", "AAPL", "capital_expenditures")]["filing_label"] == \
        "Payments for acquisition of property, plant and equipment"
    assert documented[("cash_flows", "MSFT", "dividends_paid")]["xbrl_tag"] == "PaymentsOfDividendsCommonStock"
    assert documented[("cash_flows", "GOOGL", "depreciation_amortization")]["xbrl_tag"].startswith("Depreciation (")
    # Columns that do not mean the same thing for every company say so.
    assert "INCLUDES cost of revenues" in documented[("income_statements", "GOOGL", "total_operating_expenses")]["note"]
    assert "Depreciation of property and equipment only" in \
        documented[("cash_flows", "GOOGL", "depreciation_amortization")]["note"]
    revenue_tables = {key[:2] for key in documented if key[0] in REVENUE_TABLES}
    assert len(revenue_tables) == 7 and ("segment_revenue_prior_basis", "MSFT") in revenue_tables


def test_statements_quoted_in_the_notes_are_on_their_pages():
    for source_file, page, sentence in STATEMENTS_QUOTED_IN_THE_NOTES:
        text = filing_pages.normalise(filing_pages.page_text(str(V2_PDFS / source_file), page))
        assert filing_pages.normalise(sentence) in text, f"{source_file} p{page}: {sentence[:60]}"


def test_alphabet_debt_definition_holds_in_the_fy2023_filing(v2):
    """total_debt is the face value of the notes. For FY2019-FY2022 it is computed as total debt minus
    finance leases; in the one year where both definitions are tagged (2023) they must agree."""
    concepts = xbrl_extract.load_extract(V2 / "xbrl_extract", "GOOGL")["concepts"]

    def fact(concept: str, end: str, accession: str) -> int:
        (value,) = {item["val"] for item in concepts[concept]["units"]["USD"]
                    if item["end"] == end and item["accn"] == accession}
        return value

    fy2023_10k = "0001652044-24-000022"
    total = fact("LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities", "2023-12-31", fy2023_10k)
    leases = fact("FinanceLeaseLiability", "2023-12-31", fy2023_10k)
    stored = dict(v2.execute("SELECT fiscal_year, total_debt FROM balance_sheets WHERE company_ticker = 'GOOGL'"))
    assert (total, leases) == (14_746_000_000, 1_746_000_000)
    assert total - leases == stored[2023] == 13_000_000_000
    assert [stored[year] // 1_000_000 for year in (2019, 2020, 2021, 2022)] == [4_000, 14_000, 13_000, 13_000]
    # The FY2023 10-K prints the subtraction for 2022 and 2023 in its debt table (page 71);
    # the lease label wraps over two lines there, so the table is matched as running text.
    page = filing_pages.normalise(filing_pages.page_text(str(V2_PDFS / "GOOGL_FY2023_10-K.pdf"), 71))
    assert ("2014-2020 Notes issuances 2024 - 2060 0.45% - 3.38% 0.57% - 3.38% $ 13,000 $ 13,000 "
            "Future finance lease payments, net and other 2,142 1,746 Total debt 15,142 14,746") in page
    assert is_printed("GOOGL_FY2023_10-K.pdf", 71, "Total debt", "14,746")


def test_microsoft_recast_moved_an_amount_between_two_cash_flow_lines():
    """The one difference between filings. For FY2024 and FY2025 the FY2026 10-K prints a lower
    "Depreciation, amortization, and other" and a higher "Net recognized losses (gains) on investments
    and derivatives", by the same amounts; every other line of the FY2025 10-K's statement is unchanged."""
    def statement(source_file: str, pages: tuple[int, ...]) -> dict[str, list[float]]:
        lines: dict[str, list[float]] = {}
        for page in pages:
            text = filing_pages.page_text(str(V2_PDFS / source_file), page)
            for label, tokens in filing_pages.page_rows(text):
                if len(tokens) >= 3 and not label.startswith("Year Ended"):
                    figures = [filing_pages.parse_number(token) for token in tokens[:3]]
                    lines.setdefault(label.replace("(gains) ", ""), figures)
        return lines

    earlier = statement("MSFT_FY2025_10-K.pdf", (50,))             # columns FY2025, FY2024, FY2023
    later = statement("MSFT_FY2026_10-K.pdf", (50, 51))            # columns FY2026, FY2025, FY2024
    assert len(earlier) == 33 and set(earlier) <= set(later)
    changed = {label: (later[label][1] - earlier[label][0], later[label][2] - earlier[label][1])
               for label in earlier if later[label][1:3] != earlier[label][0:2]}
    assert changed == {
        "Depreciation, amortization, and other": (-4_720.0, -1_329.0),
        "Net recognized losses on investments and derivatives": (4_720.0, 1_329.0),
    }
    assert later["Net cash from operations"][1:3] == earlier["Net cash from operations"][0:2] == [136_162.0, 118_548.0]


def test_tag_coverage_stated_in_the_field_notes_matches_the_extracts():
    """data_sources.note says for which years companyfacts has no fact. Those statements, from the extracts."""
    def annual_facts(ticker: str, concept: str) -> dict[int, list[tuple[str, float]]]:
        body = xbrl_extract.load_extract(V2 / "xbrl_extract", ticker)["concepts"].get(concept)
        by_year: dict[int, list[tuple[str, float]]] = {}
        for unit_facts in (body["units"].values() if body else ()):
            for fact in unit_facts:
                by_year.setdefault(int(fact["end"][:4]), []).append((fact["filed"], fact["val"]))
        return {year: sorted(facts) for year, facts in by_year.items()}

    def years_from(ticker: str, concept: str, first_year: int) -> list[int]:
        return sorted(year for year in annual_facts(ticker, concept) if year >= first_year)

    def first_filed(ticker: str, concept: str, first_year: int) -> str:
        return min(filed for year, facts in annual_facts(ticker, concept).items() if year >= first_year
                   for filed, _ in facts)

    # Apple: total term debt has no fact for FY2019-FY2021; later years start with the FY2023 10-K.
    assert years_from("AAPL", "LongTermDebt", 2015) == [2022, 2023, 2024, 2025, 2026]
    assert first_filed("AAPL", "LongTermDebt", 2015) == "2023-11-03"
    # Microsoft: no operating expenses total for FY2019-FY2022; later years start with the FY2025 10-K.
    assert years_from("MSFT", "OperatingExpenses", 2016) == [2023, 2024, 2025, 2026]
    assert first_filed("MSFT", "OperatingExpenses", 2016) == "2025-07-30"
    # Microsoft: commercial paper is tagged for FY2019 and FY2023-FY2025 only; no standard tag for its D&A line.
    assert years_from("MSFT", "CommercialPaper", 2019) == [2019, 2023, 2024, 2025]
    assert annual_facts("MSFT", "DepreciationDepletionAndAmortization") == {}
    # Alphabet: depreciation from the FY2023 10-K on (FY2021 and later); no dividend fact for FY2018-FY2021.
    assert years_from("GOOGL", "Depreciation", 2000) == [2021, 2022, 2023, 2024, 2025]
    assert first_filed("GOOGL", "Depreciation", 2000) == "2024-01-31"
    assert annual_facts("GOOGL", "DepreciationDepletionAndAmortization") == {}
    assert years_from("GOOGL", "PaymentsOfDividends", 2018) == [2022, 2023, 2024, 2025]
    # Alphabet: FY2019 EPS was never restated; FY2020 was, in the FY2022 10-K (filed 2023-02-03).
    eps = annual_facts("GOOGL", "EarningsPerShareBasic")
    assert {value for _, value in eps[2019]} == {49.59}
    assert eps[2020][0][1] == 59.15 and eps[2020][-1] == ("2023-02-03", 2.96)
    # Alphabet: the debt tag changed meaning between the FY2023 10-K (14,862) and the FY2024 10-K (13,000).
    assert annual_facts("GOOGL", "LongTermDebt")[2023] == [("2024-01-31", 14_862_000_000), ("2025-02-05", 13_000_000_000)]


# ---- the database rebuilds from what is tracked --------------------------------------

def test_database_rebuilds_from_the_tracked_extracts_without_network(v2, tmp_path, capsys):
    """Same content from data/v2/xbrl_extract, scripts/curated_v2.py and the PDFs alone.

    Content is compared rather than bytes: the file layout can differ between
    SQLite versions. The build repeats all of its own checks against the PDF pages.
    """
    rebuilt_path = tmp_path / "financials.db"
    stats = build_sqlite_v2.create_db(extract_dir=V2 / "xbrl_extract", pdf_dir=V2_PDFS, db_path=rebuilt_path)
    build_market_v2.build(rebuilt_path, V2 / "prices", into_existing=True)      # the second step of the rebuild
    capsys.readouterr()
    assert stats["row_counts"]["verified_values"] == 916 and stats["documented_differences"] == 3
    assert stats["value_checks"] == {"verified": 359, "xbrl-only": 153, "not-applicable": 17}

    def contents(conn: sqlite3.Connection) -> dict:
        schema = [tuple(row) for row in conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name")]
        tables = {name: sorted((tuple(row) for row in conn.execute(f"SELECT * FROM {name}")), key=repr)
                  for _type, name, _sql in schema if _type in ("table", "view")}
        return {"schema": schema, "tables": tables}

    rebuilt = read_only(rebuilt_path)
    try:
        fresh, committed = contents(rebuilt), contents(v2)
    finally:
        rebuilt.close()
    assert fresh["schema"] == committed["schema"]
    for name in committed["tables"]:
        assert fresh["tables"][name] == committed["tables"][name], name
