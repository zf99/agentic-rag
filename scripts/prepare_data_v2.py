"""Prepare the v2 dataset in data/v2: eleven 10-K PDFs, XBRL extracts, financials.db and a manifest.

    python scripts/prepare_data_v2.py                   # checks EDGAR, refreshes companyfacts, rebuilds
    python scripts/prepare_data_v2.py --skip-download   # no network: reuse what is on disk

Steps, each safe to repeat:

1. Verify that the v1 data (data/financials.db, data/pdfs) still has its pinned
   SHA-256 hashes, and copy the six v1 PDFs into data/v2/pdfs.
2. Confirm on EDGAR (submissions API) that every filing of the corpus is on file
   as recorded and that Alphabet's FY2026 10-K is not, and write
   data/v2/edgar_10k_filings.json.
3. Render the FY2023 and FY2026 filings that are missing, with the Playwright
   flow of download_filings.py. An existing PDF is never rendered again: page
   breaks move by a few lines between Chromium versions, and the page numbers
   cited in the database belong to the committed files.
4. Download companyfacts and write the compact extracts in data/v2/xbrl_extract.
5. Build data/v2/financials.db (build_sqlite_v2.py), which checks its numbers
   against the PDF pages. When the price snapshot is there (data/v2/prices,
   written by download_prices.py and download_earnings_dates.py), add the
   share-price and earnings-release objects to the same database
   (build_market_v2.py): the agents' SQL tool reads one database.
6. Run the project's PDF extractor over the corpus and write
   data/v2/extraction_check.json (cached per PDF hash).
7. Write data/v2/manifest.json: source URL, download time, hash and page count
   of every artifact.

SEC requests need SEC_USER_AGENT in .env (see sec_http.py). With
--skip-download nothing is fetched: steps 2 and 4 use the snapshots in
data/v2/xbrl_raw if they are there, and the tracked files otherwise.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
from pathlib import Path

import pymupdf

import build_market_v2
import filings_v2
import xbrl_extract
from build_sqlite_v2 import create_db
from sec_http import PoliteSession

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KEY_ITEMS = ("1", "1A", "1B", "7", "7A", "8")
MIN_PDF_PAGES = 20

# The v1 data must stay byte-identical: the golden question sets are scored against it.
V1_DB_SHA256 = "43b3406ffa3cfaa93a899fcb421cd8ef77d2a59b72d1a21d61c64b219a85de20"
V1_PDF_SHA256 = {
    "AAPL_FY2024_10-K.pdf": "9b7d14b629c8581933eada7016b2554510a9a37644f94949d583c420fe852d6f",
    "AAPL_FY2025_10-K.pdf": "fc620dcf5046431d327eecd048af3377eb838a174d631260617822958ccef18b",
    "GOOGL_FY2024_10-K.pdf": "ea32b1be98c2b439897cfd2b336a20013c473cb21bb99efd5934aa917c378a95",
    "GOOGL_FY2025_10-K.pdf": "543f4b5aa59a32f85f42dbf96aa07ef8879767d466fbe8c95c099f25b2f72f76",
    "MSFT_FY2024_10-K.pdf": "ff05905c6552e8361bae898e9d21eafea98c886146ad8bdc655b58b21a77b608",
    "MSFT_FY2025_10-K.pdf": "a6251c929a1979ddde00c8db0e4481e401c5112bc46fdfa915264e8a55120df0",
}


def relative(path: Path) -> str:
    """Path as written in the manifest: relative to the project root when it is inside it."""
    try:
        return Path(path).resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


def write_json_if_changed(path: Path, payload: dict) -> bool:
    text = json.dumps(payload, indent=2) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


# ---- 1. v1 data ------------------------------------------------------------------

def check_v1_untouched(v1_dir: Path) -> None:
    problems = []
    if filings_v2.sha256_of(v1_dir / "financials.db") != V1_DB_SHA256:
        problems.append(f"{v1_dir / 'financials.db'} does not have its pinned SHA-256")
    for name, expected in V1_PDF_SHA256.items():
        if filings_v2.sha256_of(v1_dir / "pdfs" / name) != expected:
            problems.append(f"{v1_dir / 'pdfs' / name} does not have its pinned SHA-256")
    extra = sorted(path.name for path in (v1_dir / "pdfs").glob("*.pdf") if path.name not in V1_PDF_SHA256)
    if extra:
        problems.append(f"{v1_dir / 'pdfs'} holds files that are not part of v1: {', '.join(extra)}")
    if problems:
        raise RuntimeError("The v1 data has changed:\n  " + "\n  ".join(problems))


def copy_v1_pdfs(v1_pdf_dir: Path, pdf_dir: Path) -> list[str]:
    """Copy the six v1 PDFs into pdf_dir when missing or different; returns the names copied."""
    pdf_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for filing in filings_v2.V2_FILINGS:
        if filing["origin"] != filings_v2.COPIED_FROM_V1:
            continue
        name = filings_v2.pdf_name(filing)
        target = pdf_dir / name
        if not target.is_file() or filings_v2.sha256_of(target) != V1_PDF_SHA256[name]:
            shutil.copy2(v1_pdf_dir / name, target)
            copied.append(name)
        if filings_v2.sha256_of(target) != V1_PDF_SHA256[name]:
            raise RuntimeError(f"{target} is not identical to {v1_pdf_dir / name}")
    return copied


# ---- 2. EDGAR ----------------------------------------------------------------------

def refresh_edgar_confirmation(raw_dir: Path, out_path: Path, session: PoliteSession | None) -> None:
    if session is not None:
        filings_v2.download_submissions(raw_dir, session)
    if all((raw_dir / f"{ticker}_submissions.json").is_file() for ticker in filings_v2.CIKS):
        summary = filings_v2.confirm_on_edgar(raw_dir, out_path)
        print(f"EDGAR confirms {len(summary['corpus_filings_confirmed'])} filings of the corpus.")
        for pending in summary["not_yet_filed"]:
            latest = pending["latest_annual_filing_on_edgar"]
            print(f"  {pending['ticker']} FY{pending['fiscal_year']} 10-K: {pending['status']} as of "
                  f"{pending['checked_at']} (latest annual filing: period {latest['report_date']}, "
                  f"filed {latest['filed']})")
    elif out_path.is_file():
        print(f"No EDGAR snapshot in {raw_dir}; keeping the tracked confirmation {out_path}.")
    else:
        raise RuntimeError(f"{out_path} is missing and there is no EDGAR snapshot: run without --skip-download")


# ---- 3. rendered filings -----------------------------------------------------------

def pdf_is_usable(path: Path) -> bool:
    """A rendered filing, not an empty file or the SEC's block page."""
    if not path.is_file() or path.stat().st_size < 100_000:
        return False
    try:
        with pymupdf.open(path) as document:
            if document.page_count < MIN_PDF_PAGES:
                return False
            first_page = document.load_page(0).get_text("text").lower()
    except Exception:
        return False
    return len(first_page.strip()) >= 300 and "undeclared automated tool" not in first_page


def ensure_rendered_pdfs(pdf_dir: Path, html_dir: Path, session: PoliteSession | None) -> list[str]:
    """Render the FY2023 and FY2026 filings that are not in pdf_dir yet; returns the stems rendered."""
    missing = [filing for filing in filings_v2.V2_FILINGS
               if filing["origin"] == filings_v2.PLAYWRIGHT_RENDER
               and not pdf_is_usable(pdf_dir / filings_v2.pdf_name(filing))]
    if not missing:
        print("All rendered filings are present; nothing to render.")
        return []
    for filing in missing:
        if filings_v2.html_paths(html_dir, filing)[1].is_file():
            continue
        if session is None:
            raise RuntimeError(f"{filings_v2.pdf_name(filing)} is missing and its HTML is not in {html_dir}: "
                               "run without --skip-download")
        filings_v2.download_filing_html(filing, html_dir, session)
    records = filings_v2.render_filings(missing, html_dir, pdf_dir)
    for stem, record in records.items():
        print(f"  rendered {stem} with Chromium {record['chromium_version']}")
    print("  NOTE: a fresh render can break pages a few lines differently from the committed PDF. "
          "If the database build reports numbers missing from their cited pages, restore the committed PDFs.")
    return sorted(records)


# ---- 4. XBRL -----------------------------------------------------------------------

def refresh_xbrl(raw_dir: Path, extract_dir: Path, session: PoliteSession | None) -> None:
    if session is not None:
        xbrl_extract.download_companyfacts(raw_dir, session)
    if xbrl_extract.raw_snapshots_present(raw_dir):
        xbrl_extract.write_extracts(raw_dir, extract_dir)
    elif all(xbrl_extract.extract_path(extract_dir, ticker).is_file() for ticker in xbrl_extract.CIKS):
        print(f"No companyfacts snapshot in {raw_dir}; using the tracked extracts in {extract_dir}.")
    else:
        raise RuntimeError("No companyfacts snapshot and no extracts: run without --skip-download")


# ---- 6. extraction check -----------------------------------------------------------

def run_extraction_check(pdf_dir: Path, out_path: Path, recheck: bool) -> list[dict]:
    """What the project's extractor finds in each filing; recomputed only for PDFs whose hash changed."""
    import check_extraction          # imports app.tools.pdf_tool, so only loaded when needed

    previous = {}
    if out_path.is_file():
        previous = {entry["file"]: entry for entry in json.loads(out_path.read_text(encoding="utf-8"))["filings"]}
    extractor_sha256 = filings_v2.sha256_of(PROJECT_ROOT / "app" / "tools" / "pdf_tool.py")
    results = []
    for pdf in sorted(pdf_dir.glob("*.pdf")):
        cached = previous.get(pdf.name)
        if cached and not recheck and cached["sha256"] == filings_v2.sha256_of(pdf):
            results.append(cached)
            continue
        print(f"Checking extraction of {pdf.name}", flush=True)
        info = check_extraction.inspect_pdf(pdf)
        info["checked_with"] = {"pdf_tool_sha256": extractor_sha256, "pymupdf": pymupdf.__version__}
        results.append(info)
    write_json_if_changed(out_path, {
        "description": "What app/tools/pdf_tool.py extracts from each 10-K of the v2 corpus "
                       "(scripts/check_extraction.py). Recomputed for a PDF only when its SHA-256 changes, "
                       "or with --recheck-extraction.",
        "filings": results,
    })
    problems = []
    for info in results:
        print(check_extraction.format_row(info))
        if info["missing_items"]:
            problems.append(f"{info['file']}: no bold header found for Item(s) {', '.join(info['missing_items'])}")
        if info["print_artifact_lines_in_chunks_total"]:
            problems.append(f"{info['file']}: {info['print_artifact_lines_in_chunks_total']} browser print "
                            "header or footer lines reach the chunks")
    if problems:
        raise RuntimeError("Extraction check failed:\n  " + "\n  ".join(problems))
    return results


# ---- 7. manifest -------------------------------------------------------------------

def pdf_date_to_utc(value: str | None) -> str | None:
    """PDF date 'D:20261222051022+00'00'' -> '2026-12-22T05:10:22Z' (None when absent or not in UTC)."""
    match = re.fullmatch(r"D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?:Z|\+00'00'?)", value or "")
    if not match:
        return None
    year, month, day, hour, minute, second = match.groups()
    return f"{year}-{month}-{day}T{hour}:{minute}:{second}Z"


def pdf_facts(path: Path) -> dict:
    with pymupdf.open(path) as document:
        metadata = document.metadata or {}
        pages = document.page_count
        second_page = document.load_page(min(1, pages - 1)).get_text("text")
    return {
        "sha256": filings_v2.sha256_of(path),
        "bytes": path.stat().st_size,
        "pages": pages,
        "pdf_created_at": pdf_date_to_utc(metadata.get("creationDate")),
        "pdf_producer": metadata.get("producer"),
        "_printed_urls": sorted(set(re.findall(r"https?://www\.sec\.gov/\S+", second_page))),
    }


def manifest_pdf_entries(data_dir: Path, previous: dict) -> list[dict]:
    pdf_dir, html_dir = data_dir / "pdfs", data_dir / "html_raw"
    kept = {entry["file"]: entry for entry in previous.get("pdfs", [])}
    entries = []
    for filing in filings_v2.V2_FILINGS:
        path = pdf_dir / filings_v2.pdf_name(filing)
        facts = pdf_facts(path)
        facts.pop("_printed_urls")
        entry = {
            "file": relative(path),
            "ticker": filing["ticker"],
            "fiscal_year": filing["fiscal_year"],
            "period_end": filing["period_end"],
            "form": filing["form"],
            "accession": filing["accession"],
            "filed": filing["filed"],
            "source_url": filing["url"],
            "produced_by": filing["origin"],
        }
        if filing["origin"] == filings_v2.COPIED_FROM_V1:
            entry["copied_from"] = f"data/pdfs/{path.name}"
            entry["downloaded_at"] = None
            entry["download_note"] = ("Part of the v1 dataset since the repository's first commit (2026-11-02). No "
                                      "download record exists; the PDF metadata (creator Chromium, Skia/PDF producer) "
                                      "is what scripts/download_filings.py writes, and pdf_created_at is its print time.")
        else:
            record = filings_v2.load_download_record(html_dir, filing)
            before = kept.get(entry["file"], {})
            if record is None and before.get("sha256") == facts["sha256"]:
                record = {key: before.get(key) for key in ("downloaded_at", "source_bytes", "source_sha256")}
            if record is None:
                raise RuntimeError(f"No download record for {path.name}: html_raw is empty and the manifest has "
                                   "no entry for this exact file")
            entry["downloaded_at"] = record["downloaded_at"]
            entry["source_bytes"] = record["source_bytes"]
            entry["source_sha256"] = record["source_sha256"]
        entries.append({**entry, **facts})
    return entries


def manifest_alternate_entries(data_dir: Path) -> list[dict]:
    """The browser prints kept for reference in pdfs_alt (not part of the corpus)."""
    by_stem = {filings_v2.stem(filing): filing for filing in filings_v2.V2_FILINGS}
    entries = []
    for path in sorted((data_dir / "pdfs_alt").glob("*.pdf")):
        filing = by_stem[path.stem]
        facts = pdf_facts(path)
        urls = facts.pop("_printed_urls")
        entries.append({
            "file": relative(path),
            "ticker": filing["ticker"],
            "fiscal_year": filing["fiscal_year"],
            "period_end": filing["period_end"],
            "form": filing["form"],
            "accession": filing["accession"],
            "source_url": urls[0] if urls else None,
            "produced_by": filings_v2.BROWSER_PRINT,
            "downloaded_at": None,
            "download_note": "Printed to PDF from a desktop browser by the repository owner; source_url is the "
                             "address the browser printed in the page footer, pdf_created_at the print time.",
            "status": "not used: superseded by the Playwright render in data/v2/pdfs (see pdfs_alt/README.md)",
            **facts,
        })
    return entries


def manifest_xbrl_entries(data_dir: Path) -> list[dict]:
    entries = []
    for ticker in xbrl_extract.CIKS:
        path = xbrl_extract.extract_path(data_dir / "xbrl_extract", ticker)
        extract = json.loads(path.read_text(encoding="utf-8"))
        entries.append({
            "ticker": ticker,
            "source_url": extract["source_url"],
            "downloaded_at": extract["downloaded_at"],
            "response_sha256": extract["response_sha256"],
            "raw_snapshot": f"{relative(xbrl_extract.raw_paths(data_dir / 'xbrl_raw', ticker)[0])} (git-ignored)",
            "extract": relative(path),
            "extract_sha256": filings_v2.sha256_of(path),
            "concepts": len(extract["concepts"]),
            "facts": sum(len(facts) for body in extract["concepts"].values() for facts in body["units"].values()),
        })
    return entries


def add_market_data(data_dir: Path) -> dict | None:
    """Share prices and earnings-release dates into financials.db, from the snapshot in data_dir/prices (if any)."""
    prices_dir = data_dir / "prices"
    if not (prices_dir / "manifest.json").is_file():
        print(f"No price snapshot in {prices_dir}: the database is built without share prices.")
        return None
    return build_market_v2.build(data_dir / "financials.db", prices_dir, into_existing=True)


def database_facts(db_path: Path) -> dict:
    conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        names = [name for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in names}
        years = {ticker: [first, last] for ticker, first, last in conn.execute(
            "SELECT company_ticker, MIN(fiscal_year), MAX(fiscal_year) FROM income_statements GROUP BY 1 ORDER BY 1")}
    finally:
        conn.close()
    market = sorted(set(counts) & set(build_market_v2.OWN_OBJECTS))
    facts = {"file": relative(db_path), "built_by": "scripts/build_sqlite_v2.py", "fiscal_years": years,
             "row_counts": counts}
    if market:
        facts["market_objects"] = {"built_by": "scripts/build_market_v2.py --into-existing", "objects": market,
                                   "snapshot": relative(db_path.parent / "prices" / "manifest.json")}
    return facts


def write_manifest(data_dir: Path) -> dict:
    path = data_dir / "manifest.json"
    previous = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    confirmation = json.loads((data_dir / "edgar_10k_filings.json").read_text(encoding="utf-8"))
    manifest = {
        "dataset": "v2",
        "description": "Ten-K filings of Apple, Microsoft and Alphabet (FY2023 to FY2026; Alphabet to FY2025) and "
                       "annual financial data from FY2019, built by scripts/prepare_data_v2.py. Times are UTC.",
        "pdfs": manifest_pdf_entries(data_dir, previous),
        "alternate_pdfs": manifest_alternate_entries(data_dir),
        "xbrl": manifest_xbrl_entries(data_dir),
        "edgar_confirmation": {
            "file": relative(data_dir / "edgar_10k_filings.json"),
            "submissions": [
                {"ticker": ticker, "source_url": info["source_url"], "downloaded_at": info["downloaded_at"]}
                for ticker, info in confirmation["companies"].items()
            ],
            "not_yet_filed": [
                {key: pending[key] for key in ("ticker", "fiscal_year", "period_end", "status", "checked_at")}
                for pending in confirmation["not_yet_filed"]
            ],
        },
        "database": database_facts(data_dir / "financials.db"),
    }
    changed = write_json_if_changed(path, manifest)
    print(f"{'Wrote' if changed else 'Unchanged:'} {path}")
    return manifest


# ---- orchestration -----------------------------------------------------------------

def prepare_data_v2(*, data_dir: Path, v1_dir: Path, skip_download: bool = False,
                    recheck_extraction: bool = False, skip_extraction_check: bool = False) -> dict:
    pdf_dir, raw_dir, html_dir = data_dir / "pdfs", data_dir / "xbrl_raw", data_dir / "html_raw"
    check_v1_untouched(v1_dir)
    copied = copy_v1_pdfs(v1_dir / "pdfs", pdf_dir)
    print(f"v1 data verified; {len(copied)} of 6 v1 PDFs copied into {pdf_dir}.")

    session = None if skip_download else PoliteSession()
    try:
        refresh_edgar_confirmation(raw_dir, data_dir / "edgar_10k_filings.json", session)
        ensure_rendered_pdfs(pdf_dir, html_dir, session)
        refresh_xbrl(raw_dir, data_dir / "xbrl_extract", session)
        if session is not None:
            print(f"SEC requests made: {session.request_count}")
    finally:
        if session is not None:
            session.close()

    expected = {filings_v2.pdf_name(filing) for filing in filings_v2.V2_FILINGS}
    found = {path.name for path in pdf_dir.glob("*.pdf")}
    if found != expected:
        raise RuntimeError(f"{pdf_dir} should hold exactly the {len(expected)} filings of the corpus; "
                           f"missing {sorted(expected - found)}, unexpected {sorted(found - expected)}")

    print("Building the v2 database...")
    create_db(extract_dir=data_dir / "xbrl_extract", pdf_dir=pdf_dir, db_path=data_dir / "financials.db")
    add_market_data(data_dir)
    if not skip_extraction_check:
        run_extraction_check(pdf_dir, data_dir / "extraction_check.json", recheck_extraction)
    manifest = write_manifest(data_dir)
    check_v1_untouched(v1_dir)
    print("v2 data is ready.")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch and build the v2 data assets under data/v2")
    parser.add_argument("--data-dir", default=str(PROJECT_ROOT / "data" / "v2"), help="Directory of the v2 dataset")
    parser.add_argument("--v1-dir", default=str(PROJECT_ROOT / "data"),
                        help="Directory of the v1 dataset (read only: financials.db and pdfs/)")
    parser.add_argument("--skip-download", action="store_true",
                        help="Make no SEC requests; reuse the snapshots and tracked files on disk")
    parser.add_argument("--recheck-extraction", action="store_true",
                        help="Run the extraction check on every PDF again (about four minutes)")
    parser.add_argument("--skip-extraction-check", action="store_true",
                        help="Leave data/v2/extraction_check.json as it is")
    args = parser.parse_args()
    prepare_data_v2(
        data_dir=Path(args.data_dir),
        v1_dir=Path(args.v1_dir),
        skip_download=args.skip_download,
        recheck_extraction=args.recheck_extraction,
        skip_extraction_check=args.skip_extraction_check,
    )


if __name__ == "__main__":
    main()
