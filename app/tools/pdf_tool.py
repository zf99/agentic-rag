"""Hybrid search over the six 10-K PDFs in data/pdfs.

The agent (app/agent.py) calls search_filings for narrative evidence: risk
factors, segment and geography definitions, management's explanation of why a
number changed, and figures the SQLite database lacks (e.g. YouTube ads
revenue). This module owns extraction, chunking, the on-disk index and
retrieval. The only model it touches is the embedding model, through an
injected callable, so everything here is unit-testable with a fake embedder.

Spec: tests/test_pdf_tool.py. Manual check, once implemented:
    python -m app.tools.pdf_tool "YouTube ads revenues" --company GOOGL --fiscal-year 2025

Design, measured on the real PDFs (numbers in the report):
- A section starts at a line matching "Item <n>" whose first span is bold.
  Table-of-contents entries, running headers and cross references are never
  bold, in all three filers.
- A page is a table of contents when it has >= 5 non-bold "Item" lines. Such a
  page contributes only the text from its first bold Item header onward
  (AAPL FY2024 starts Item 1 on its TOC page).
- Lines repeated on >= 30% of a filing's pages, after stripping a trailing page
  number, are boilerplate (footers, running headers) and are removed.
- Tables are re-extracted with pymupdf find_tables and appended to the page as
  "label | value | value" rows, so a row's label and numbers never separate.
  Year order differs by filer (GOOGL oldest first, AAPL/MSFT newest first); the
  narrative text with the header row is kept so the model can read it.
- Chunks are ~800 tokens with ~100 tokens of overlap, cut at paragraph
  boundaries, never crossing a section; they may span pages.
- Retrieval: metadata filters first, then BM25 and cosine over the candidates,
  fused by weighted reciprocal rank fusion. A reranker hook exists and is off.
"""
from __future__ import annotations

import json
import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from app.config import DEFAULT_INDEX_DIR, DEFAULT_PDF_DIR

from rank_bm25 import BM25Okapi
import pymupdf

# ---- corpus facts -----------------------------------------------------------
COMPANIES = ("AAPL", "MSFT", "GOOGL")
FISCAL_YEARS = (2024, 2025)
SECTIONS = ("1", "1A", "7", "7A", "8")  # filterable 10-K items
OTHER_SECTION = "other"                  # everything before Item 1 or outside SECTIONS
FILENAME = re.compile(r"^(?P<company>AAPL|MSFT|GOOGL)_FY(?P<year>20\d\d)_10-K\.pdf$")

# ---- extraction and chunking ------------------------------------------------
ITEM_LINE = re.compile(r"^\s*Item\s*\xa0?\s*(?P<code>\d+[A-C]?)\.?", re.I)
TOC_MIN_ITEM_LINES = 5
BOILERPLATE_PAGE_FRACTION = 0.3
CHARS_PER_TOKEN = 5.7                    # measured on 10-K text with the Qwen3 tokenizer
CHUNK_TOKENS = 800
CHUNK_OVERLAP_TOKENS = 100
MAX_CHUNK_CHARS = int(1000 * CHARS_PER_TOKEN)  # hard cap; paragraphs longer than this are split

# ---- index files ------------------------------------------------------------
META_FILE = "meta.json"
CHUNKS_FILE = "chunks.jsonl"
EMBEDDINGS_FILE = "embeddings.npy"
EMBED_BATCH_SIZE = 256                   # Fireworks accepts 256 x 800-token inputs per request
EMBEDDING_DTYPE = np.float16             # 460 chunks x 4096 dims = 3.8 MB on disk

# ---- retrieval --------------------------------------------------------------
QUERY_INSTRUCTION = (
    "Instruct: Given a web search query, retrieve relevant passages that answer the query\n"
    "Query: "
)                                        # query side only; documents are embedded bare
CANDIDATES_PER_RETRIEVER = 20
RRF_K = 60
VECTOR_WEIGHT = 2.0
BM25_WEIGHT = 1.0
DEFAULT_TOP_K = 5
MAX_TOP_K = 10
UNITS_NOTE = (
    "Filing tables are in millions of USD unless the row says otherwise; "
    "the SQL database stores raw USD."
)

EmbedFn = Callable[[Sequence[str]], Sequence[Sequence[float]]]
RerankFn = Callable[[str, Sequence[str]], Sequence[float]]  # (query, docs) -> relevance per doc


@dataclass
class Segment:
    """A run of text on one page that belongs to one section."""

    section: str
    text: str


@dataclass
class Page:
    """One PDF page after boilerplate removal, split at bold section headers."""

    number: int                          # 1-based, as printed by PDF viewers
    is_toc: bool
    segments: list[Segment] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(s.text for s in self.segments)

    @property
    def section(self) -> str:
        """Section in effect at the end of the page (what the next page inherits)."""
        return self.segments[-1].section if self.segments else OTHER_SECTION


@dataclass
class Chunk:
    company: str
    fiscal_year: int
    file: str
    section: str
    page_start: int
    page_end: int
    text: str

    @property
    def pages(self) -> str:
        return str(self.page_start) if self.page_start == self.page_end else f"{self.page_start}-{self.page_end}"


@dataclass
class SearchResult:
    """What the tool returns to the agent and what the API exposes as evidence."""

    query: str
    filters: dict[str, Any] = field(default_factory=dict)
    hits: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


@dataclass
class FilingsIndex:
    chunks: list[Chunk]
    embeddings: np.ndarray               # float32 in memory, unit-normalised, one row per chunk
    bm25: Any                            # rank_bm25.BM25Okapi over tokenize(chunk.text)
    meta: dict[str, Any]


def parse_filename(name: str) -> tuple[str, int]:
    """'AAPL_FY2025_10-K.pdf' -> ('AAPL', 2025); anything else raises ValueError."""
    try:
        m = FILENAME.match(name)
        if not m:
            raise ValueError(f"filename {name} does not match {FILENAME.pattern}")
        return m.group("company"), int(m.group("year"))
    except Exception as e:
        raise ValueError(f"filename {name} parse error: {e}") from e


def tokenize(text: str) -> list[str]:
    """BM25 tokens: lowercase alphanumeric runs. Digits stay, so '40,367' -> ['40', '367']."""
    return re.findall(r"[a-z0-9]+", text.lower())


def is_toc_page(page) -> bool:
    """True when a pymupdf Page has >= TOC_MIN_ITEM_LINES non-bold lines matching ITEM_LINE.

    Bold is span flags bit 4 (value 16) or 'bold' in the font name.
    """
    structuer = page.get_text("dict")
    item_lines = 0
    for block in structuer["blocks"]:
        if block["type"] != 0:  # text block
            continue
        for line in block["lines"]:
            line_text = "".join(span["text"] for span in line["spans"])
            if ITEM_LINE.match(line_text):
                if any(span.get("flags", 0) & 16 or "bold" in span.get("font", "").lower() for span in line["spans"]):
                    continue  # bold lines do not count toward TOC
                item_lines += 1
                if item_lines >= TOC_MIN_ITEM_LINES:
                    return True
    return False


def detect_section_starts(pdf_path: Path) -> dict[str, int]:
    """Section code -> first page whose bold 'Item <code>' header starts it.

    Codes are upper-cased ('1A'). Only bold lines count; see is_toc_page for the
    bold test. Expected on FY2025 filings: AAPL 1A->7, GOOGL 1A->9, MSFT 1A->16.
    """
    doc = pymupdf.open(pdf_path)
    section_starts = {}
    for page in doc:
        if is_toc_page(page):
            continue
        structuer = page.get_text("dict")
        for block in structuer["blocks"]:
            if block["type"] != 0:  # text block
                continue
            for line in block["lines"]:
                line_text = "".join(span["text"] for span in line["spans"])
                m = ITEM_LINE.match(line_text)
                if m:
                    code = m.group("code").upper()
                    if any(span.get("flags", 0) & 16 or "bold" in span.get("font", "").lower() for span in line["spans"]):
                        section_starts.setdefault(code, page.number + 1) # pymupdf pages are 0-based, but currently we expected 1 based
    return section_starts
    

def boilerplate_lines(page_texts: Sequence[str], fraction: float = BOILERPLATE_PAGE_FRACTION) -> set[str]:
    """Lines (trailing page number stripped) present on >= fraction of the pages.

    Finds 'Apple Inc. | 2025 Form 10-K |', 'Alphabet Inc.', 'Table of Contents',
    and MSFT's 'PART I' / 'Item' running headers. Single characters do not count.
    """
    counts: dict[str, int] = {}
    for text in page_texts:
        lines = {re.sub(r"\s+\d+$", "", line.strip()) for line in text.splitlines() if len(line.strip()) > 1}
        for line in lines:
            counts[line] = counts.get(line, 0) + 1
    threshold = int(len(page_texts) * fraction)
    return {line for line, count in counts.items() if count >= threshold}


def render_tables(page, page_text: str) -> str:
    """Rows from page.find_tables() as 'label | value | value' lines, one table per blank line.

    Cleaning: drop empty cells and cells that are just '$'; collapse whitespace;
    a cell that is digits with stray commas or newlines ('36147 ,', '64377\\n,')
    becomes an int printed with thousands separators ('36,147'); keep '(127)'
    and '15%' as they are. find_tables squashes spaces out of labels
    ('YouTubeads'): recover the original spelling by matching the label with
    spaces removed against page_text lines with spaces removed.
    """
    tables = page.find_tables().tables
    if not tables:
        return ""
    table_texts = []
    for table in tables:
        rows = []
        for row in table.extract():
            cells = [re.sub(r"\s+", " ", cell).strip() for cell in row if cell]
            cells = [cell for cell in cells if cell and cell != "$"]
            if not cells:
                continue
            # Clean up numbers with stray commas or newlines, e.g. '36147 ,' -> '36,147'
            for i, cell in enumerate(cells):
                if re.fullmatch(r"[\d,\s]+", cell) and re.search(r"\d", cell):
                    num = int(re.sub(r"[^\d]", "", cell))
                    cells[i] = f"{num:,}"
            # Recover label spelling with spaces from page_text
            label_no_space = re.sub(r"\s+", "", cells[0])
            for line in page_text.splitlines():
                if re.sub(r"\s+", "", line) == label_no_space:
                    cells[0] = line.strip()
                    break
            rows.append(" | ".join(cells))
        table_texts.append("\n".join(rows))
    return "\n\n".join(table_texts)


def extract_pages(pdf_path: Path) -> list[Page]:
    """All pages of one filing, boilerplate removed, split into section segments.

    - Sections: a bold ITEM_LINE starts a new Segment whose text begins with the
      header line itself; a page inherits the previous page's section.
      Text before Item 1 is OTHER_SECTION; codes outside SECTIONS are kept as
      their own code (e.g. '1B') so the filter enum stays small but nothing is lost.
    - TOC pages keep only text from their first bold Item header onward; with
      no bold header the page has no segments.
    - Table rows from render_tables are appended to the page's last segment.
    """
    pages: list[Page] = []
    current_section = OTHER_SECTION
    with pymupdf.open(pdf_path) as doc:
        # First pass: repetition is a document-wide property, not a property
        # of one page. Each list entry contains one page's complete text.
        page_texts = [page.get_text("text") for page in doc]
        boilerplate = boilerplate_lines(page_texts)

        # Second pass: retain font information for section detection while
        # removing individual lines found by the first pass.
        for page, raw_text in zip(doc, page_texts):
            extracted = Page(number=page.number + 1, is_toc=is_toc_page(page))
            keep_text = not extracted.is_toc
            lines: list[str] = []

            def flush_segment() -> None:
                text = "\n".join(lines).strip()
                if text:
                    extracted.segments.append(Segment(section=current_section, text=text))
                lines.clear()

            for block in page.get_text("dict")["blocks"]:
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    spans = line["spans"]
                    line_text = "".join(span["text"] for span in spans).strip()
                    if not line_text:
                        continue
                    # Match the same normalisation used by boilerplate_lines.
                    normalised = re.sub(r"\s+\d+$", "", line_text)
                    if normalised in boilerplate:
                        continue
                    match = ITEM_LINE.match(line_text)
                    first_span = next((span for span in spans if span["text"].strip()), {})
                    is_bold = bool(
                        first_span.get("flags", 0) & 16
                        or "bold" in first_span.get("font", "").lower()
                    )
                    if match and is_bold:
                        # Flush the previous section before changing its label.
                        flush_segment()
                        current_section = match.group("code").upper()
                        keep_text = True
                    if keep_text:
                        lines.append(line_text)
                if keep_text and lines:
                    lines.append("")  # Preserve text-block paragraph boundaries.
            flush_segment()

            # A pure TOC contributes no text or tables. A mixed TOC/body page
            # keeps its body, without reintroducing the TOC through table detection.
            if extracted.segments and not extracted.is_toc:
                table_text = render_tables(page, raw_text)
                if table_text:
                    extracted.segments[-1].text += "\n\n" + table_text
            pages.append(extracted)
    return pages


def chunk_pages(pages: Sequence[Page], *, company: str, fiscal_year: int, file: str) -> list[Chunk]:
    """Concatenate each section's segments across pages, then cut into chunks.

    Target CHUNK_TOKENS * CHARS_PER_TOKEN characters, overlap
    CHUNK_OVERLAP_TOKENS * CHARS_PER_TOKEN, cut at the last paragraph break
    (blank line, else newline) before the limit; a single paragraph longer than
    MAX_CHUNK_CHARS is split hard. page_start/page_end are the pages the chunk's
    text came from. Chunks never mix sections.
    """
    target = min(int(CHUNK_TOKENS * CHARS_PER_TOKEN), MAX_CHUNK_CHARS)
    overlap = int(CHUNK_OVERLAP_TOKENS * CHARS_PER_TOKEN)
    if not 0 <= overlap < target:
        raise ValueError("Chunk sizes must satisfy 0 <= overlap < target")
    chunks: list[Chunk] = []
    section: str | None = None
    parts: list[str] = []
    # Character offsets connect each source segment to its original page.
    spans: list[tuple[int, int, int]] = []
    length = 0

    def split_end(text: str, start: int, limit: int, separators: tuple[str, ...]) -> int:
        """Try paragraph boundaries, then lines, then a hard character cut."""
        if limit == len(text) or not separators:
            return limit
        separator = separators[0]
        # Leave room for overlap while ensuring the next window advances.
        boundary = text.rfind(separator, start + overlap + 1, limit)
        if boundary != -1:
            return boundary + len(separator)
        return split_end(text, start, limit, separators[1:])

    def flush_section() -> None:
        if not parts:
            return
        text = "".join(parts)
        starts = [span[0] for span in spans]
        ends = [span[1] for span in spans]
        start = 0
        while start < len(text):
            end = split_end(text, start, min(start + target, len(text)), ("\n\n", "\n"))
            window = text[start:end]
            # Exclude stripped whitespace when deciding which pages contributed.
            content_start = start + len(window) - len(window.lstrip())
            content_end = end - (len(window) - len(window.rstrip()))
            if content_start < content_end:
                first = bisect_right(ends, content_start)
                last = bisect_left(starts, content_end) - 1
                chunks.append(Chunk(
                    company=company, fiscal_year=fiscal_year, file=file,
                    section=section,
                    page_start=spans[first][2], page_end=spans[last][2],
                    text=window.strip(),
                ))
            if end == len(text):
                break
            start = end - overlap
        parts.clear()
        spans.clear()

    # Traverse in source order. Only adjacent segments with the same section
    # are combined; a later recurrence of a section never moves earlier text.
    for page in pages:
        for segment in page.segments:
            text = segment.text.strip()
            if not text:
                continue
            if segment.section != section:
                flush_section()
                section = segment.section
                length = 0
            if parts:
                parts.append("\n\n")
                length += 2
            parts.append(text)
            spans.append((length, length + len(text), page.number))
            length += len(text)
    flush_section()
    return chunks


def build_index(
    pdf_dir: Path,
    index_dir: Path,
    embed_fn: EmbedFn,
    *,
    model_name: str,
    force: bool = False,
) -> FilingsIndex:
    """Extract, chunk, embed and persist; or return load_index() when it is valid and not force.

    Embeds chunk texts bare (no QUERY_INSTRUCTION), at most EMBED_BATCH_SIZE per
    call, unit-normalises, stores EMBEDDING_DTYPE. Writes META_FILE with
    model_name, chunk parameters, embedding_dim and, per PDF, size and mtime.
    """
    raise NotImplementedError


def load_index(index_dir: Path, pdf_dir: Path, *, model_name: str) -> FilingsIndex | None:
    """Load a persisted index, or None when files are missing or META_FILE disagrees
    with model_name, the chunk parameters, or the PDFs' sizes and mtimes."""
    raise NotImplementedError


def search(
    index: FilingsIndex,
    query: str,
    embed_fn: EmbedFn,
    *,
    company: str | None = None,
    fiscal_year: int | None = None,
    section: str | None = None,
    top_k: int = DEFAULT_TOP_K,
    rerank_fn: RerankFn | None = None,
) -> SearchResult:
    """Filter, retrieve, fuse. Never raises for bad input: error starts with 'rejected: '.

    1. Validate: non-empty query, company in COMPANIES, fiscal_year in
       FISCAL_YEARS, section in SECTIONS, 1 <= top_k <= MAX_TOP_K.
    2. Candidates = chunks matching every given filter (filters before scoring,
       otherwise the other fiscal year's near-identical text takes the slots).
    3. Embed QUERY_INSTRUCTION + query once; cosine = embeddings @ q.
       BM25 scores from index.bm25 restricted to candidates.
    4. Take CANDIDATES_PER_RETRIEVER from each list; fused score =
       VECTOR_WEIGHT/(RRF_K + rank) + BM25_WEIGHT/(RRF_K + rank).
    5. If rerank_fn is given, call it once with (query, candidate texts) and
       order by its scores instead. Default None: no rerank call is ever made.
    6. hits = top_k dicts with keys company, fiscal_year, section, pages, text,
       score (rounded to 4 places), best first.
    """
    raise NotImplementedError


def format_result(result: SearchResult) -> str:
    """JSON with keys query, filters, hits, error, note (UNITS_NOTE), ensure_ascii=False."""
    raise NotImplementedError


def search_tool_spec() -> dict[str, Any]:
    """OpenAI-style function definition; the prompt that decides when PDF search is used."""
    return {
        "type": "function",
        "function": {
            "name": "search_filings",
            "description": (
                "Search the six 10-K filings (AAPL, MSFT, GOOGL; fiscal years 2024 and 2025) "
                "and return verbatim excerpts with page numbers. Use it for narrative content: "
                "risk factors, strategy, segment and geography definitions, management's "
                "explanation of why a number changed, and figures that are not in the SQL "
                "database such as YouTube ads revenue. Use run_sql for any number that is in "
                "the database and for all arithmetic.\n"
                "Always set company and fiscal_year when the question names them: the two "
                "years' filings are nearly identical in wording and only the filter separates "
                "them. For a question spanning two years, call once per year. FY2023 figures "
                "exist only in SQL.\n"
                "Sections: 1 = Business (what the company sells, segment definitions); "
                "1A = Risk Factors; 7 = MD&A (why revenue or margins changed, by segment and "
                "region); 7A = market risk; 8 = financial statements and notes (segment and "
                "geographic tables).\n"
                "Write the query in the filing's own vocabulary and include specific names "
                "(segment, region, product). If results are off-topic, rephrase or drop the "
                "section filter. Quote or closely paraphrase the excerpts and cite company, "
                "fiscal year and page. " + UNITS_NOTE
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "What to look for, phrased in the filing's wording.",
                    },
                    "company": {"type": "string", "enum": list(COMPANIES)},
                    "fiscal_year": {"type": "integer", "enum": list(FISCAL_YEARS)},
                    "section": {"type": "string", "enum": list(SECTIONS)},
                    "top_k": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": MAX_TOP_K,
                        "default": DEFAULT_TOP_K,
                    },
                    "purpose": {
                        "type": "string",
                        "description": "One sentence on what the search is for; shown as evidence.",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    }


_INDEX: FilingsIndex | None = None


def run_search(
    query: str,
    *,
    company: str | None = None,
    fiscal_year: int | None = None,
    section: str | None = None,
    top_k: int = DEFAULT_TOP_K,
    pdf_dir: Path = DEFAULT_PDF_DIR,
    index_dir: Path = DEFAULT_INDEX_DIR,
) -> SearchResult:
    """Entry point used by the agent: real embeddings, lazily loaded module-level index.

    Builds Settings + LLM from app.config/app.llm, uses settings.embedding_model
    as model_name, load_index() first and build_index() only when needed.
    """
    raise NotImplementedError


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Search the 10-K filings index")
    parser.add_argument("query", nargs="+")
    parser.add_argument("--company", choices=COMPANIES)
    parser.add_argument("--fiscal-year", type=int, choices=FISCAL_YEARS)
    parser.add_argument("--section", choices=SECTIONS)
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    args = parser.parse_args()
    print(format_result(run_search(
        " ".join(args.query), company=args.company, fiscal_year=args.fiscal_year,
        section=args.section, top_k=args.top_k,
    )))
