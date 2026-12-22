# Alternate FY2023 PDFs (not used)

These three files are the FY2023 10-Ks as the repository owner printed them to PDF
from a desktop browser (Chrome 158) on 2026-12-22, before the v2 corpus was built:

| file | pages | size | SHA-256 |
|---|---|---|---|
| `AAPL_FY2023_10-K.pdf` | 74 | 2.6 MB | `b1ff9fd515e11f58447ac47e4e8c31c0902224d75232b8223268458d282d3917` |
| `GOOGL_FY2023_10-K.pdf` | 135 | 4.3 MB | `1b30a7548be99696f04df033ce2af3c8063473df2435126cba3dc18fd8d556d5` |
| `MSFT_FY2023_10-K.pdf` | 117 | 9.6 MB | `8bd1453e9cd6ef5b28ac8d1b8440278a8f70f8bc4743b872e30aef326761aed4` |

They are **not part of the corpus**. `data/v2/pdfs/` holds the same three filings rendered
with the Playwright flow of `scripts/download_filings.py`, which is how every other filing
of the corpus was produced. The files were moved here with `git mv` instead of being deleted,
so the comparison below can be repeated.

Nothing reads this directory: the search index, the database build and the tests use
`data/v2/pdfs/` only. Do not move these files back, because the page numbers stored in
`data/v2/financials.db` belong to the Playwright renders.

## Why the Playwright renders were kept

Both versions were run through the project's own extractor (`app/tools/pdf_tool.py`) with
`scripts/check_extraction.py`. Measured on 2026-12-22:

| | AAPL browser print / Playwright | GOOGL browser print / Playwright | MSFT browser print / Playwright |
|---|---|---|---|
| pages | 74 / 58 | 135 / 92 | 117 / 94 |
| first page of Items 1, 1A, 1B, 7, 7A, 8 | 4, 10, 26, 31, 38, 39 / 3, 7, 19, 22, 28, 28 | 6, 18, 42, 48, 69, 72 / 5, 12, 26, 29, 46, 47 | 6, 25, 39, 42, 59, 60 / 3, 20, 32, 34, 48, 49 |
| boilerplate keys removed | 3 / 1 | 4 / 2 | 5 / 4 |
| chunks | 78 / 78 | 119 / 116 | 120 / 118 |
| print header or footer lines left inside chunks | 174 / 0 | 327 / 0 | 312 / 0 |
| chunks containing such a line | 62 of 78 / 0 | 98 of 119 / 0 | 109 of 120 / 0 |
| table rows in chunks | 379 / 381 | 617 / 589 | 661 / 664 |

- Both versions carry all six Item headers, and the figures read the same in both. The 15
  income statement, balance sheet, cash flow, segment and region pages of the three renders
  have 362 rows with figures; 350 of them are in the browser print with the same label and
  the same figures, and the other 12 are labels that wrap at a different point and page
  furniture. The browser prints are usable, but not clean.
- The browser adds a header (print time, document title) and a footer (source URL, "12/74")
  to every page. The extractor removes a repeated line only if it contains a letter. The
  title and the URL do and are removed; the print time and the page counter do not, so they
  stay in the text: 174, 327 and 312 such lines reach the chunks (chunks overlap, so one
  page's header can be counted twice), in 79% to 91% of all chunks.
- For Microsoft the printed document title is the bare string `10-K`. It becomes a
  boilerplate key, and removing it also removes the 6 lines of the filing itself that read
  `10-K` (123 lines in the browser print: 117 titles and those 6).
- Page numbers differ from the rest of the corpus. The browser keeps the page breaks that
  the filing's HTML forces; the Playwright flow removes them with a style override. In the
  three prints 7, 25 and 1 pages hold nothing but the browser's header and footer, and 20,
  30 and 37 more end in the upper three quarters of the page (8, 6 and 1 in the renders). A
  page cited from a browser print would not be comparable with pages cited from the other
  filings.

Reproduce the comparison with:

```bash
.venv/bin/python scripts/check_extraction.py data/v2/pdfs_alt
.venv/bin/python scripts/check_extraction.py data/v2/pdfs/AAPL_FY2023_10-K.pdf \
    data/v2/pdfs/GOOGL_FY2023_10-K.pdf data/v2/pdfs/MSFT_FY2023_10-K.pdf
```

Full notes: `docs/phase3_data_notes.md`.
