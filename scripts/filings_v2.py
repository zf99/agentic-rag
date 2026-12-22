"""The eleven 10-K filings of the v2 corpus, their EDGAR identity and how each PDF is produced.

- The six FY2024 and FY2025 filings are copied byte for byte from data/pdfs
  (they were rendered by scripts/download_filings.py for v1).
- The three FY2023 filings and the two FY2026 filings are rendered here by the
  same flow: the filing's primary HTML document from EDGAR, images inlined,
  forced page breaks removed, printed by headless Chromium with the options of
  download_filings.render_html_to_pdf.
- Alphabet's fiscal year ends on December 31, so its FY2026 10-K is not due
  until early 2027; confirm_on_edgar() records that none is on file.

Accession numbers, filing dates, report dates and primary documents below were
read from https://data.sec.gov/submissions/CIK<cik>.json on 2026-12-22;
confirm_on_edgar() checks them against that API and fails on any difference.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from sec_http import PoliteSession, get_checked, utc_now

CIKS = {"AAPL": "0000320193", "MSFT": "0000789019", "GOOGL": "0001652044"}
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession_nodash}/{document}"
ANNUAL_FORMS = ("10-K", "10-K/A", "10-KT", "10-K405")

COPIED_FROM_V1 = "copied-from-v1"        # rendered with Playwright for v1, copied unchanged
PLAYWRIGHT_RENDER = "playwright-render"  # rendered here from the EDGAR HTML
BROWSER_PRINT = "browser-print"          # printed by hand from a desktop browser (kept in pdfs_alt/)

# (ticker, fiscal_year, period_end, filed, accession, primary_document, origin)
_ROWS = [
    ("AAPL", 2023, "2023-09-30", "2023-11-03", "0000320193-23-000106", "aapl-20230930.htm", PLAYWRIGHT_RENDER),
    ("AAPL", 2024, "2024-09-28", "2024-11-01", "0000320193-24-000123", "aapl-20240928.htm", COPIED_FROM_V1),
    ("AAPL", 2025, "2025-09-27", "2025-10-31", "0000320193-25-000079", "aapl-20250927.htm", COPIED_FROM_V1),
    ("AAPL", 2026, "2026-09-26", "2026-11-03", "0000320193-26-000026", "aapl-20260926.htm", PLAYWRIGHT_RENDER),
    ("GOOGL", 2023, "2023-12-31", "2024-01-31", "0001652044-24-000022", "goog-20231231.htm", PLAYWRIGHT_RENDER),
    ("GOOGL", 2024, "2024-12-31", "2025-02-05", "0001652044-25-000014", "goog-20241231.htm", COPIED_FROM_V1),
    ("GOOGL", 2025, "2025-12-31", "2026-02-05", "0001652044-26-000018", "goog-20251231.htm", COPIED_FROM_V1),
    ("MSFT", 2023, "2023-06-30", "2023-07-27", "0000950170-23-035122", "msft-20230630.htm", PLAYWRIGHT_RENDER),
    ("MSFT", 2024, "2024-06-30", "2024-07-30", "0000950170-24-087843", "msft-20240630.htm", COPIED_FROM_V1),
    ("MSFT", 2025, "2025-06-30", "2025-07-30", "0000950170-25-100235", "msft-20250630.htm", COPIED_FROM_V1),
    ("MSFT", 2026, "2026-06-30", "2026-07-29", "0001193125-26-323660", "msft-20260630.htm", PLAYWRIGHT_RENDER),
]

# Fiscal years that end after the corpus was built, with the reason no 10-K exists yet.
NOT_YET_FILED = [
    {
        "ticker": "GOOGL",
        "fiscal_year": 2026,
        "period_end": "2026-12-31",
        "reason": "Alphabet's fiscal year ends on December 31; its 10-K is filed about five weeks later.",
    },
]


def filing_url(ticker: str, accession: str, document: str) -> str:
    """Archive URL in the form download_filings.FILINGS uses (ten-digit CIK, accession without dashes)."""
    return ARCHIVE_URL.format(cik=CIKS[ticker], accession_nodash=accession.replace("-", ""), document=document)


def _filing(row: tuple) -> dict:
    ticker, fiscal_year, period_end, filed, accession, document, origin = row
    return {
        "ticker": ticker,
        "year": f"FY{fiscal_year}",          # key names shared with download_filings.FILINGS
        "form": "10-K",
        "url": filing_url(ticker, accession, document),
        "fiscal_year": fiscal_year,
        "period_end": period_end,
        "filed": filed,
        "accession": accession,
        "primary_document": document,
        "origin": origin,
    }


V2_FILINGS = [_filing(row) for row in _ROWS]


def stem(filing: dict) -> str:
    return f"{filing['ticker']}_{filing['year']}_{filing['form']}"


def pdf_name(filing: dict) -> str:
    return f"{stem(filing)}.pdf"


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---- EDGAR confirmation ------------------------------------------------------

def download_submissions(raw_dir: Path, session: PoliteSession) -> dict[str, Path]:
    """Save each company's EDGAR submissions JSON under raw_dir, wrapped with its URL and download time."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for ticker, cik in CIKS.items():
        url = SUBMISSIONS_URL.format(cik=cik)
        print(f"Downloading {ticker} submissions index from {url}")
        response = get_checked(session, url)
        path = raw_dir / f"{ticker}_submissions.json"
        path.write_text(
            json.dumps({"source_url": url, "downloaded_at": utc_now(), "data": response.json()}),
            encoding="utf-8",
        )
        written[ticker] = path
    return written


def annual_filings(raw_dir: Path) -> dict:
    """10-K family filings from the saved submissions snapshots, newest first, per ticker.

    Only the "recent" block of the API is read (the latest ~1,000 filings); it
    reaches back far enough for every filing of the corpus, and the check in
    confirm_on_edgar() fails loudly if one is missing.
    """
    out: dict[str, dict] = {}
    for ticker in CIKS:
        snapshot = json.loads((raw_dir / f"{ticker}_submissions.json").read_text(encoding="utf-8"))
        recent = snapshot["data"]["filings"]["recent"]
        rows = []
        for i, form in enumerate(recent["form"]):
            if form in ANNUAL_FORMS:
                rows.append({
                    "form": form,
                    "filed": recent["filingDate"][i],
                    "report_date": recent["reportDate"][i],
                    "accession": recent["accessionNumber"][i],
                    "primary_document": recent["primaryDocument"][i],
                    "url": filing_url(ticker, recent["accessionNumber"][i], recent["primaryDocument"][i]),
                })
        out[ticker] = {
            "source_url": snapshot["source_url"],
            "downloaded_at": snapshot["downloaded_at"],
            "entity_name": snapshot["data"].get("name"),
            "newest_filing_of_any_form": {"form": recent["form"][0], "filed": recent["filingDate"][0]},
            "annual_filings": rows,
        }
    return out


def confirm_on_edgar(raw_dir: Path, out_path: Path) -> dict:
    """Check V2_FILINGS and NOT_YET_FILED against the saved EDGAR snapshots and write the tracked summary.

    Raises when a listed filing is not on EDGAR as recorded, or when a filing
    listed as not yet filed has appeared (the corpus should then be extended).
    """
    listing = annual_filings(raw_dir)
    problems: list[str] = []
    for filing in V2_FILINGS:
        rows = listing[filing["ticker"]]["annual_filings"]
        match = next((row for row in rows if row["accession"] == filing["accession"]), None)
        if match is None:
            problems.append(f"{stem(filing)}: accession {filing['accession']} is not in the EDGAR index")
            continue
        for key, edgar_key in (("period_end", "report_date"), ("filed", "filed"),
                               ("primary_document", "primary_document"), ("form", "form")):
            if filing[key] != match[edgar_key]:
                problems.append(f"{stem(filing)}: {key} is {filing[key]!r} here but {match[edgar_key]!r} on EDGAR")
    not_filed = []
    for pending in NOT_YET_FILED:
        info = listing[pending["ticker"]]
        found = [row for row in info["annual_filings"] if row["report_date"] == pending["period_end"]]
        if found:
            problems.append(
                f"{pending['ticker']} FY{pending['fiscal_year']}: a {found[0]['form']} for {pending['period_end']} "
                f"is now on EDGAR ({found[0]['accession']}); add it to V2_FILINGS"
            )
        latest = info["annual_filings"][0] if info["annual_filings"] else None
        not_filed.append({
            **pending,
            "status": "filed" if found else "not filed",
            "checked_at": info["downloaded_at"],
            "source_url": info["source_url"],
            "latest_annual_filing_on_edgar": latest,
            "newest_filing_of_any_form": info["newest_filing_of_any_form"],
        })
    summary = {
        "description": "Annual reports (10-K family) in the 'recent' block of the EDGAR submissions API for the "
                       "three companies, and the confirmation of the v2 corpus against it. The block holds each "
                       "company's latest filings of any form (about 1,000), so 10-Ks older than that are not listed.",
        "companies": listing,
        "corpus_filings_confirmed": [stem(filing) for filing in V2_FILINGS] if not problems else [],
        "not_yet_filed": not_filed,
        "problems": problems,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if problems:
        raise RuntimeError("EDGAR confirmation failed:\n  " + "\n  ".join(problems))
    return summary


# ---- download and render -----------------------------------------------------

def html_paths(html_dir: Path, filing: dict) -> tuple[Path, Path, Path]:
    """(source HTML as served, HTML prepared for printing, download record) for one filing."""
    base = html_dir / stem(filing)
    return base.with_suffix(".htm"), base.with_suffix(".prepared.html"), base.with_suffix(".download.json")


def download_filing_html(filing: dict, html_dir: Path, session: PoliteSession) -> dict:
    """Fetch one filing's HTML and images, save the source and the print-ready HTML, return the download record.

    The preparation is download_filings.prepare_html, unchanged: images become
    data URIs and forced page breaks are overridden.
    """
    from download_filings import prepare_html, sec_get

    html_dir.mkdir(parents=True, exist_ok=True)
    source_path, prepared_path, record_path = html_paths(html_dir, filing)
    print(f"Downloading {stem(filing)} HTML and images from SEC")
    before = session.request_count
    response = sec_get(filing["url"], session)
    downloaded_at = utc_now()
    source_path.write_bytes(response.content)
    prepared = prepare_html(response.text, filing_url=filing["url"], session=session)
    prepared_path.write_text(prepared, encoding="utf-8")
    record = {
        "source_url": filing["url"],
        "downloaded_at": downloaded_at,
        "source_bytes": len(response.content),
        "source_sha256": hashlib.sha256(response.content).hexdigest(),
        "response_encoding": response.encoding,
        "requests_made": session.request_count - before,
    }
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def load_download_record(html_dir: Path, filing: dict) -> dict | None:
    record_path = html_paths(html_dir, filing)[2]
    if not record_path.is_file():
        return None
    return json.loads(record_path.read_text(encoding="utf-8"))


def render_filings(filings: list[dict], html_dir: Path, out_dir: Path) -> dict[str, dict]:
    """Print each filing's prepared HTML to out_dir/<stem>.pdf with download_filings.render_html_to_pdf.

    A PDF is written under a temporary name and moved into place, so a failed
    render never leaves a broken file behind. Returns per-stem render records.
    """
    from download_filings import render_html_to_pdf
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    records: dict[str, dict] = {}
    if not filings:
        return records
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        browser_version = browser.version
        page = browser.new_page()
        for filing in filings:
            prepared_path = html_paths(html_dir, filing)[1]
            if not prepared_path.is_file():
                raise RuntimeError(
                    f"{prepared_path} is missing: run without --skip-download to fetch {stem(filing)} from the SEC"
                )
            pdf_path = out_dir / pdf_name(filing)
            temporary = out_dir / f"{stem(filing)}.rendering.tmp"
            print(f"Rendering {stem(filing)} PDF")
            render_html_to_pdf(page=page, html=prepared_path.read_text(encoding="utf-8"), pdf_path=temporary)
            os.replace(temporary, pdf_path)
            records[stem(filing)] = {"rendered_at": utc_now(), "chromium_version": browser_version}
        browser.close()
    return records
