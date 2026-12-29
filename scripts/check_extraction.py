"""Run the project's own PDF extractor over a set of 10-K PDFs and report what it finds.

Used for the v2 corpus (data/v2/pdfs) and to compare two renderings of the same
filing (a browser print against the Playwright render). No network, no model.

    python scripts/check_extraction.py data/v2/pdfs
    python scripts/check_extraction.py data/v2/pdfs_alt --json out.json
    python scripts/check_extraction.py data/v2/pdfs/AAPL_FY2023_10-K.pdf --show-boilerplate

Per filing it reports: pages, the first page of the bold Item 1, 1A, 1B, 7, 7A
and 8 headers, contents pages, boilerplate keys, chunks, table rows, and how
many chunk lines look like a browser's print header or footer (a timestamp, a
"12/120" page counter, the source URL, the HTML document title).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pymupdf  # noqa: E402

from app.tools import pdf_tool  # noqa: E402

KEY_ITEMS = ("1", "1A", "1B", "7", "7A", "8")

# Lines a browser adds when it prints a page with headers and footers switched on.
PRINT_TIMESTAMP = re.compile(
    r"^(\d{4}/\d{1,2}/\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4}),? \d{1,2}:\d{2}(:\d{2})?( ?[AP]M)?$"
)
PRINT_PAGE_COUNTER = re.compile(r"^\d{1,3}/\d{1,3}$")
PRINT_URL = re.compile(r"^https?://\S+$")
TABLE_ROW = re.compile(r"^[^|\n]*[A-Za-z][^|\n]* \| .*\d")   # a label, then at least one value with a digit


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def print_artifact_kind(line: str, title: str) -> str | None:
    """Which browser print header/footer a line is, or None."""
    line = line.strip()
    if PRINT_TIMESTAMP.match(line):
        return "timestamp"
    if PRINT_PAGE_COUNTER.match(line):
        return "page_counter"
    if PRINT_URL.match(line):
        return "url"
    if title and line == title:
        return "title"
    return None


def inspect_pdf(pdf_path: Path) -> dict:
    """Extraction facts for one filing, computed with app.tools.pdf_tool."""
    pdf_path = Path(pdf_path)
    company, fiscal_year = pdf_tool.parse_filename(pdf_path.name)
    with pymupdf.open(pdf_path) as doc:
        page_count = doc.page_count
        metadata = doc.metadata or {}
        page_texts = [page.get_text("text") for page in doc]
    title = (metadata.get("title") or "").strip()
    # A browser print repeats the HTML <title> on every page; the Playwright render does not.
    title_is_printed = bool(title) and sum(
        1 for text in page_texts if any(line.strip() == title for line in text.splitlines())
    ) >= 0.9 * page_count

    raw_artifacts = {"timestamp": 0, "page_counter": 0, "url": 0, "title": 0}
    for text in page_texts:
        for line in text.splitlines():
            kind = print_artifact_kind(line, title if title_is_printed else "")
            if kind:
                raw_artifacts[kind] += 1

    starts = pdf_tool.detect_section_starts(pdf_path)
    boilerplate = sorted(pdf_tool.boilerplate_lines(page_texts))
    pages = pdf_tool.extract_pages(pdf_path)
    chunks = pdf_tool.chunk_pages(pages, company=company, fiscal_year=fiscal_year, file=pdf_path.name)

    leaked = {"timestamp": 0, "page_counter": 0, "url": 0, "title": 0}
    chunks_with_leak = 0
    table_rows = 0
    chunks_with_tables = 0
    for chunk in chunks:
        chunk_leaks = 0
        chunk_rows = 0
        for line in chunk.text.splitlines():
            kind = print_artifact_kind(line, title if title_is_printed else "")
            if kind:
                leaked[kind] += 1
                chunk_leaks += 1
            if TABLE_ROW.match(line):
                chunk_rows += 1
        chunks_with_leak += bool(chunk_leaks)
        table_rows += chunk_rows
        chunks_with_tables += bool(chunk_rows)

    by_section: dict[str, int] = {}
    for chunk in chunks:
        by_section[chunk.section] = by_section.get(chunk.section, 0) + 1

    return {
        "file": pdf_path.name,
        "sha256": sha256_of(pdf_path),
        "bytes": pdf_path.stat().st_size,
        "producer": metadata.get("producer"),
        "creator": metadata.get("creator"),
        "pages": page_count,
        "section_starts": {code: starts.get(code) for code in KEY_ITEMS},
        "all_section_starts": starts,
        "missing_items": [code for code in KEY_ITEMS if code not in starts],
        "toc_pages": [page.number for page in pages if page.is_toc],
        "boilerplate_keys": boilerplate,
        "boilerplate_key_count": len(boilerplate),
        "chunks": len(chunks),
        "chunks_by_section": by_section,
        "max_chunk_chars": max((len(chunk.text) for chunk in chunks), default=0),
        "chunks_with_table_rows": chunks_with_tables,
        "table_rows_in_chunks": table_rows,
        "print_artifact_lines_in_pdf": raw_artifacts,
        "print_artifact_lines_in_chunks": leaked,
        "print_artifact_lines_in_chunks_total": sum(leaked.values()),
        "chunks_with_print_artifacts": chunks_with_leak,
    }


def format_row(info: dict) -> str:
    starts = " / ".join(str(info["section_starts"][code] or "-") for code in KEY_ITEMS)
    return (
        f"{info['file']:<24} pages {info['pages']:>3}  items 1/1A/1B/7/7A/8: {starts:<28} "
        f"toc {info['toc_pages']}  boilerplate {info['boilerplate_key_count']:>2}  "
        f"chunks {info['chunks']:>3}  table rows {info['table_rows_in_chunks']:>4}  "
        f"print-artifact lines in chunks {info['print_artifact_lines_in_chunks_total']}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Report what the project's PDF extractor finds in 10-K PDFs")
    parser.add_argument("paths", nargs="+", help="PDF files or directories of PDFs")
    parser.add_argument("--json", help="write the full per-filing results to this file")
    parser.add_argument("--show-boilerplate", action="store_true", help="print each filing's boilerplate keys")
    args = parser.parse_args()

    pdfs: list[Path] = []
    for raw in args.paths:
        path = Path(raw)
        pdfs.extend(sorted(path.glob("*.pdf")) if path.is_dir() else [path])

    results = []
    for pdf in pdfs:
        info = inspect_pdf(pdf)
        results.append(info)
        print(format_row(info), flush=True)
        if info["missing_items"]:
            print(f"    MISSING bold headers for Item(s): {', '.join(info['missing_items'])}")
        if args.show_boilerplate:
            for key in info["boilerplate_keys"]:
                print(f"    boilerplate: {key!r}")
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"wrote {args.json}")


if __name__ == "__main__":
    main()
