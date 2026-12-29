"""Hybrid search over the 10-K PDFs of a dataset (data/pdfs for the take-home's six).

The agent (app/agent.py) calls search_filings for narrative evidence: risk
factors, segment and geography definitions, management's explanation of why a
number changed, and figures the SQLite database lacks (e.g. YouTube ads
revenue). This module owns extraction, chunking, the on-disk index and
retrieval. The only model it touches is the embedding model, through an
injected callable, so everything here is unit-testable with a fake embedder.

Spec: tests/test_pdf_tool.py. Manual checks:
    python -m app.tools.pdf_tool --build                      # build or verify data/index (add --data v2 for data/v2)
    python -m app.tools.pdf_tool "YouTube ads revenues" --company GOOGL --fiscal-year 2025

The index is built only by that command. A search never builds or rebuilds it:
embedding the corpus costs money, and a search must not spend it unannounced.

Design, measured on the real PDFs (numbers in the report):
- A section starts at a line matching "Item <n>" whose first span is bold.
  Table-of-contents entries, running headers and cross references are never
  bold, in all three filers.
- A page is a table of contents when it has >= 5 non-bold "Item" lines. Such a
  page contributes only the text from its first bold Item header onward
  (AAPL and MSFT FY2024 start Item 1 on their TOC page).
- Lines containing letters that repeat on >= 30% of a filing's pages, after
  stripping a trailing page number or item code, are boilerplate (footers,
  running headers) and are removed. Lines without letters never qualify: the
  year headers of tables ("2024", "2025") repeat just as often.
- Tables are re-extracted with pymupdf find_tables and appended to the page as
  "label | value | value" rows, so a row's label and numbers never separate.
  Labels are re-read from their cell box because find_tables squashes spaces.
  Year order differs by filer (GOOGL oldest first, AAPL/MSFT newest first); the
  narrative text with the header row is kept so the model can read it.
- Chunks are ~800 tokens with ~100 tokens of overlap, cut at paragraph
  boundaries, never crossing a section; they may span pages and always start
  on a word boundary.
- Retrieval: metadata filters first, then BM25 and cosine over the candidates,
  fused by weighted reciprocal rank fusion. A reranker hook exists and is off.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable, Sequence

import numpy as np
import pymupdf
from rank_bm25 import BM25Okapi

from app.config import DATASETS, DEFAULT_INDEX_DIR, DEFAULT_PDF_DIR
from app.coverage import V1, Coverage

log = logging.getLogger(__name__)

# ---- corpus facts -----------------------------------------------------------
COMPANIES = ("AAPL", "MSFT", "GOOGL")
FISCAL_YEARS = (2024, 2025)              # the take-home's corpus; an index reports its own years
SECTIONS = ("1", "1A", "7", "7A", "8")  # filterable 10-K items
OTHER_SECTION = "other"                  # everything before Item 1 or outside SECTIONS
FILENAME = re.compile(r"^(?P<company>AAPL|MSFT|GOOGL)_FY(?P<year>20\d\d)_10-K\.pdf$")

# ---- extraction and chunking ------------------------------------------------
ITEM_LINE = re.compile(r"^\s*Item\s*\xa0?\s*(?P<code>\d+[A-C]?)\.?", re.I)
TOC_MIN_ITEM_LINES = 5
BOILERPLATE_PAGE_FRACTION = 0.3
CHARS_PER_TOKEN = 5.7                    # measured on 10-K text with the Qwen3 tokenizer; kept so chunks stay the same
CHUNK_TOKENS = 800
CHUNK_OVERLAP_TOKENS = 100
MAX_CHUNK_CHARS = int(1000 * CHARS_PER_TOKEN)  # caps the chunk target; the hard split happens at min(target, cap)

# ---- index files ------------------------------------------------------------
META_FILE = "meta.json"
CHUNKS_FILE = "chunks.jsonl"
EMBEDDINGS_FILE = "embeddings.npy"
EMBEDDING_DTYPE = np.float16             # 639 chunks x 1536 dims = 2.0 MB on disk

# ---- retrieval --------------------------------------------------------------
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
    page_marks: list[list[int]] = field(default_factory=list)   # [offset in text, page] where each page's text begins

    @property
    def pages(self) -> str:
        return str(self.page_start) if self.page_start == self.page_end else f"{self.page_start}-{self.page_end}"

    def marked_text(self) -> str:
        """The text with "[p. N]" where each page begins, so a citation can name the exact page.

        A chunk that spans pages gives the model only a range otherwise, and it
        guessed the wrong page in about half the cases measured on the dev answers.
        """
        marks = self.page_marks or [[0, self.page_start]]
        out, previous = [], 0
        for offset, page in marks:
            out.append(self.text[previous:offset])
            out.append(f"[p. {page}] ")
            previous = offset
        out.append(self.text[previous:])
        return "".join(out)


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
    m = FILENAME.match(name)
    if not m:
        raise ValueError(f"filename {name} does not match {FILENAME.pattern}")
    return m.group("company"), int(m.group("year"))


def tokenize(text: str) -> list[str]:
    """BM25 tokens: lowercase alphanumeric runs. Digits stay, so '40,367' -> ['40', '367']."""
    return re.findall(r"[a-z0-9]+", text.lower())


def _line_is_bold(spans: Sequence[dict]) -> bool:
    """A line counts as a header when its first non-empty span is bold.

    Bold is span flags bit 4 (value 16) or 'bold' in the font name. The same
    test serves TOC detection, section starts and extraction.
    """
    first = next((span for span in spans if span["text"].strip()), None)
    return bool(first and (first.get("flags", 0) & 16 or "bold" in first.get("font", "").lower()))


def is_toc_page(page, structure: dict | None = None) -> bool:
    """True when a pymupdf Page has >= TOC_MIN_ITEM_LINES non-bold lines matching ITEM_LINE.

    structure is page.get_text("dict"), passed in by callers that already have it.
    """
    if structure is None:
        structure = page.get_text("dict")
    item_lines = 0
    for block in structure["blocks"]:
        if block["type"] != 0:  # text block
            continue
        for line in block["lines"]:
            line_text = "".join(span["text"] for span in line["spans"])
            if ITEM_LINE.match(line_text) and not _line_is_bold(line["spans"]):
                item_lines += 1
                if item_lines >= TOC_MIN_ITEM_LINES:
                    return True
    return False


def detect_section_starts(pdf_path: Path) -> dict[str, int]:
    """Section code -> first page whose bold 'Item <code>' header starts it.

    Codes are upper-cased ('1A'). Only bold lines count, so TOC pages need no
    special treatment: their entries are not bold, while a bold Item 1 header
    at the bottom of a TOC page (AAPL and MSFT FY2024) is a real start.
    Expected on FY2025 filings: AAPL 1A->7, GOOGL 1A->9, MSFT 1A->16.
    """
    section_starts: dict[str, int] = {}
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            for block in page.get_text("dict")["blocks"]:
                if block["type"] != 0:  # text block
                    continue
                for line in block["lines"]:
                    line_text = "".join(span["text"] for span in line["spans"])
                    m = ITEM_LINE.match(line_text)
                    if m and _line_is_bold(line["spans"]):
                        # pymupdf pages are 0-based; everything here is 1-based like a viewer
                        section_starts.setdefault(m.group("code").upper(), page.number + 1)
    return section_starts


def _boilerplate_key(line: str) -> str:
    """Normalise a line for repetition counting: drop a trailing page number or item code.

    'Apple Inc. | 2025 Form 10-K | 22' -> 'Apple Inc. | 2025 Form 10-K |';
    MSFT's running headers 'Item 7' and 'Item 1A' both -> 'Item'.
    """
    return re.sub(r"\s+\d+[A-C]?$", "", line.strip())


def boilerplate_lines(page_texts: Sequence[str], fraction: float = BOILERPLATE_PAGE_FRACTION) -> set[str]:
    """Keys (see _boilerplate_key) of lines present on >= fraction of the pages.

    Finds 'Apple Inc. | 2025 Form 10-K |', 'Alphabet Inc.', 'Table of Contents',
    and MSFT's 'PART I' / 'Item' running headers. A line must contain a letter:
    table year headers like '2025' repeat on a third of the pages too and must
    stay. A key must also appear on at least two pages.
    """
    counts: dict[str, int] = {}
    for text in page_texts:
        keys = {_boilerplate_key(line) for line in text.splitlines()}
        for key in keys:
            if len(key) > 1 and re.search(r"[A-Za-z]", key):
                counts[key] = counts.get(key, 0) + 1
    threshold = max(2, int(len(page_texts) * fraction))
    return {key for key, count in counts.items() if count >= threshold}


def _clean_cell(cell: str) -> str:
    """Collapse whitespace; turn a number with stray commas or newlines into one with separators.

    '36147 ,' and '64377\\n,' -> '36,147' / '64,377'; '(11596) ,' -> '(11,596)'.
    Plain integers such as the year headers '2025' (or '2025 2024' in one cell)
    are left alone, as are '(127)', '15%' and '1.5'.
    """
    cell = re.sub(r"\s+", " ", cell).strip()
    if re.fullmatch(r"\d+( \d+)*", cell):
        return cell
    if re.fullmatch(r"[\d,\s]+", cell) and re.search(r"\d", cell):
        return f"{int(re.sub(r'\D', '', cell)):,}"
    negative = re.fullmatch(r"\(\s*(\d[\d,\s]*)\)\s*,?", cell)      # '(11596) ,' -> '(11,596)'; '(17)' stays
    if negative:
        digits = re.sub(r"\D", "", negative.group(1))
        return f"({int(digits):,})" if "," in cell else f"({digits})"
    return cell


def _cell_text(words: Sequence[tuple], rect: tuple[float, float, float, float]) -> str:
    """Text of the words whose centre lies inside a cell box, in reading order.

    page.get_text("words") keeps the spaces that find_tables' extract() drops
    ('YouTubeads'); the centre test keeps the next row's words out of the box.
    """
    x0, y0, x1, y1 = rect
    inside = [w for w in words if x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1]
    inside.sort(key=lambda w: (w[5], w[6], w[7]))  # block, line, word order
    return re.sub(r"\s+", " ", " ".join(w[4] for w in inside)).strip()


def render_tables(page, page_text: str) -> str:
    """Rows from page.find_tables() as 'label | value | value' lines, one table per blank line.

    Cleaning: drop empty cells and cells that are just '$'; a '%' cell is glued
    to the number before it ('10 | %' -> '10%'); numbers are cleaned by
    _clean_cell. Every cell with letters (row labels, column headers such as
    'Percentage Change') is re-read from its cell box with _cell_text, falling
    back to the page_text line that matches it with spaces removed, then to
    find_tables' own text.
    """
    tables = page.find_tables().tables
    if not tables:
        return ""
    words = page.get_text("words")
    page_lines = {re.sub(r"\s+", "", line): line.strip() for line in page_text.splitlines()}
    rendered = []
    for table in tables:
        rows = []
        for row_boxes, row in zip(table.rows, table.extract()):
            cells: list[str] = []
            for j, raw in enumerate(row):
                cell = _clean_cell(raw) if raw else ""
                if not cell or cell == "$":
                    continue
                if re.search(r"[A-Za-z]", cell):           # labels and column headers: re-read with spaces
                    box = row_boxes.cells[j] if j < len(row_boxes.cells) else None
                    cell = (_cell_text(words, box) if box else "") or page_lines.get(re.sub(r"\s+", "", cell)) or cell
                if cell == "%" and cells and re.fullmatch(r"\(?[\d,.]+\)?", cells[-1]):
                    cells[-1] += "%"
                    continue
                cells.append(cell)
            if cells:
                rows.append(" | ".join(cells))
        if rows:
            rendered.append("\n".join(rows))
    return "\n\n".join(rendered)


def extract_pages(pdf_path: Path) -> list[Page]:
    """All pages of one filing, boilerplate removed, split into section segments.

    - Sections: a bold ITEM_LINE starts a new Segment whose text begins with the
      header line itself; a page inherits the previous page's section.
      Text before Item 1 is OTHER_SECTION; codes outside SECTIONS are kept as
      their own code (e.g. '1B') so the filter enum stays small but nothing is lost.
    - TOC pages keep only text from their first bold Item header onward; with
      no bold header the page has no segments.
    - A bold header is recognised before the boilerplate test, so a running
      header such as MSFT's 'Item 7' can never swallow a real 'ITEM 7.' line.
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
            structure = page.get_text("dict")
            extracted = Page(number=page.number + 1, is_toc=is_toc_page(page, structure))
            keep_text = not extracted.is_toc
            lines: list[str] = []

            def flush_segment() -> None:
                text = "\n".join(lines).strip()
                if text:
                    extracted.segments.append(Segment(section=current_section, text=text))
                lines.clear()

            for block in structure["blocks"]:
                if block["type"] != 0:
                    continue
                for line in block["lines"]:
                    line_text = "".join(span["text"] for span in line["spans"]).strip()
                    if not line_text:
                        continue
                    match = ITEM_LINE.match(line_text)
                    if match and _line_is_bold(line["spans"]):
                        # Flush the previous section before changing its label.
                        flush_segment()
                        current_section = match.group("code").upper()
                        keep_text = True
                    elif _boilerplate_key(line_text) in boilerplate:
                        continue
                    if keep_text:
                        lines.append(line_text)
                if keep_text and lines and lines[-1]:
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

    Target min(CHUNK_TOKENS * CHARS_PER_TOKEN, MAX_CHUNK_CHARS) characters,
    overlap CHUNK_OVERLAP_TOKENS * CHARS_PER_TOKEN, cut at the last paragraph
    break (blank line, else newline) before the limit; text without one is
    split hard at the target. The next chunk starts at the first whitespace
    inside the overlap, so chunks begin on a word boundary and the overlap is
    at most the nominal size. page_start/page_end are the pages the chunk's
    text came from, and page_marks records the offset in the chunk's text where
    each page begins. Chunks never mix sections.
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
                marks: list[list[int]] = []
                for k in range(first, last + 1):
                    if not marks or marks[-1][1] != spans[k][2]:
                        marks.append([max(spans[k][0], content_start) - content_start, spans[k][2]])
                chunks.append(Chunk(
                    company=company, fiscal_year=fiscal_year, file=file,
                    section=section,
                    page_start=spans[first][2], page_end=spans[last][2],
                    text=window.strip(), page_marks=marks,
                ))
            if end == len(text):
                break
            start = end - overlap
            # Begin on a word boundary: the first whitespace inside the overlap.
            cuts = [i for i in (text.find("\n", start, end - 1), text.find(" ", start, end - 1)) if i != -1]
            if cuts:
                start = min(cuts) + 1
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


_DIGESTS: dict[tuple[str, int, int], str] = {}


def _file_digest(path: Path) -> tuple[int, str]:
    """(size, sha256) of a file. Cached per (path, size, mtime) so repeated checks cost a stat."""
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    digest = _DIGESTS.get(key)
    if digest is None:
        digest = _DIGESTS[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return stat.st_size, digest


def _index_signature(pdf_dir: Path, model_name: str) -> dict[str, Any]:
    """Inputs that must match before an index can be reused.

    PDFs are identified by content hash, not mtime: a git checkout or an
    unzipped submission gives every file a new mtime, and the shipped index
    must still be a cache hit there.
    """
    files = {}
    for path in sorted(Path(pdf_dir).glob("*.pdf")):
        parse_filename(path.name)
        size, digest = _file_digest(path)
        files[path.name] = {"size": size, "sha256": digest}
    return {
        "version": 3, "model_name": model_name, "files": files,
        "chunk_tokens": CHUNK_TOKENS, "chunk_overlap_tokens": CHUNK_OVERLAP_TOKENS,
        "chars_per_token": CHARS_PER_TOKEN, "max_chunk_chars": MAX_CHUNK_CHARS,
        "boilerplate_fraction": BOILERPLATE_PAGE_FRACTION,
        "toc_min_item_lines": TOC_MIN_ITEM_LINES,
    }


def _normalise_vectors(values, expected_rows: int) -> np.ndarray:
    vectors = np.asarray(values, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[0] != expected_rows or not vectors.shape[1]:
        raise ValueError("Embedding response has an unexpected shape")
    if not np.isfinite(vectors).all():
        raise ValueError("Embedding response contains non-finite values")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms <= 0).any():
        raise ValueError("Embedding response contains invalid or zero-length vectors")
    return vectors / norms


def build_index(
    pdf_dir: Path,
    index_dir: Path,
    embed_fn: EmbedFn,
    *,
    model_name: str,
    force: bool = False,
) -> FilingsIndex:
    """Extract, chunk, embed and persist; or return load_index() when it is valid and not force.

    Hands all chunk texts to embed_fn in one call; splitting them into requests
    that fit the provider's limits is the embedder's job (app.llm.Embedder
    batches by tokens and logs the estimated cost first). Unit-normalises,
    stores EMBEDDING_DTYPE. Writes META_FILE with model_name, chunk parameters,
    embedding_dim and, per PDF, size and sha256.
    """
    pdf_dir, index_dir = Path(pdf_dir), Path(index_dir)
    if not force:
        cached = load_index(index_dir, pdf_dir, model_name=model_name)
        if cached is not None:
            return cached
    signature = _index_signature(pdf_dir, model_name)
    if not signature["files"]:
        raise ValueError(f"No PDF filings found in {pdf_dir}")
    chunks = []
    for name in signature["files"]:
        company, year = parse_filename(name)
        chunks.extend(chunk_pages(extract_pages(pdf_dir / name),
                                  company=company, fiscal_year=year, file=name))
    if not chunks:
        raise ValueError("PDF filings contain no indexable text")
    vectors = _stored_vectors_for(index_dir, chunks, model_name)
    if vectors is not None:
        log.info("rebuilding index at %s: %d chunks with unchanged texts, stored embeddings reused",
                 index_dir, len(chunks))
    else:
        log.info("building index at %s: %d chunks from %d PDFs, embedding with %s",
                 index_dir, len(chunks), len(signature["files"]), model_name)
        vectors = _normalise_vectors(embed_fn([chunk.text for chunk in chunks]), len(chunks))
    if signature != _index_signature(pdf_dir, model_name):
        raise ValueError("PDF files changed during index construction; retry the build")
    meta = {**signature, "embedding_dim": vectors.shape[1], "chunk_count": len(chunks)}
    index = FilingsIndex(chunks, vectors, BM25Okapi([tokenize(c.text) for c in chunks]), meta)
    index_dir.mkdir(parents=True, exist_ok=True)
    # Publish metadata last. Hashes make partial or mixed writes a cache miss.
    with TemporaryDirectory(dir=index_dir) as staging:
        staging = Path(staging)
        (staging / CHUNKS_FILE).write_text(
            "".join(json.dumps(asdict(c), ensure_ascii=False) + "\n" for c in chunks),
            encoding="utf-8",
        )
        np.save(staging / EMBEDDINGS_FILE, vectors.astype(EMBEDDING_DTYPE), allow_pickle=False)
        meta["checksums"] = {
            name: hashlib.sha256((staging / name).read_bytes()).hexdigest()
            for name in (CHUNKS_FILE, EMBEDDINGS_FILE)
        }
        (staging / META_FILE).write_text(json.dumps(meta, indent=2), encoding="utf-8")
        for name in (CHUNKS_FILE, EMBEDDINGS_FILE, META_FILE):
            os.replace(staging / name, index_dir / name)
    return index


def _stored_vectors_for(index_dir: Path, chunks: Sequence[Chunk], model_name: str) -> np.ndarray | None:
    """Embeddings already on disk for exactly these chunk texts and this model, else None.

    A metadata-only change (page marks, a new index version) then costs no
    embedding call. The stored index may be stale by its own signature; only the
    texts, their order and the model have to match.
    """
    try:
        meta = json.loads((index_dir / META_FILE).read_text(encoding="utf-8"))
        if meta.get("model_name") != model_name:
            return None
        stored_texts = [json.loads(line)["text"] for line in
                        (index_dir / CHUNKS_FILE).read_text(encoding="utf-8").splitlines()]
        if len(stored_texts) != len(chunks) or any(a != c.text for a, c in zip(stored_texts, chunks)):
            return None
        stored = np.load(index_dir / EMBEDDINGS_FILE, allow_pickle=False)
        if stored.shape[0] != len(chunks):
            return None
        return _normalise_vectors(stored, len(chunks))
    except (OSError, ValueError, TypeError, KeyError, EOFError):
        return None


def _valid_marks(chunk: Chunk) -> bool:
    """page_marks: offsets strictly increasing from 0 inside the text, pages within the chunk's range, in order."""
    marks = chunk.page_marks
    if not marks:
        return True
    previous_offset, previous_page = -1, chunk.page_start - 1
    for mark in marks:
        if not (isinstance(mark, (list, tuple)) and len(mark) == 2 and all(type(v) is int for v in mark)):
            return False
        offset, page = mark
        if not (previous_offset < offset < len(chunk.text)) or not (previous_page < page <= chunk.page_end):
            return False
        previous_offset, previous_page = offset, page
    return marks[0][0] == 0 and marks[0][1] == chunk.page_start


def _reject(level: int, message: str, *args) -> None:
    """Log why a persisted index is not reused and return None for load_index."""
    log.log(level, "not reusing index: " + message, *args)
    return None


def load_index(index_dir: Path, pdf_dir: Path, *, model_name: str) -> FilingsIndex | None:
    """Load a persisted index, or None when files are missing or META_FILE disagrees
    with model_name, the chunk parameters, or the PDFs' sizes and hashes.

    Every refusal is logged (INFO when the index is simply absent or stale,
    WARNING when its files are damaged), so a rebuild never happens silently.
    """
    index_dir, pdf_dir = Path(index_dir), Path(pdf_dir)
    try:
        if not (index_dir / META_FILE).is_file():
            return _reject(logging.INFO, "no %s in %s", META_FILE, index_dir)
        meta = json.loads((index_dir / META_FILE).read_text(encoding="utf-8"))
        signature = _index_signature(pdf_dir, model_name)
        if not signature["files"]:
            return _reject(logging.INFO, "no PDFs in %s", pdf_dir)
        stale = [key for key, value in signature.items() if meta.get(key) != value]
        if stale:
            return _reject(logging.INFO, "%s is stale, differs in %s", index_dir, ", ".join(stale))
        for name in (CHUNKS_FILE, EMBEDDINGS_FILE):
            if hashlib.sha256((index_dir / name).read_bytes()).hexdigest() != meta["checksums"][name]:
                return _reject(logging.WARNING, "%s does not match its checksum", index_dir / name)
        chunks = [Chunk(**json.loads(line)) for line in
                  (index_dir / CHUNKS_FILE).read_text(encoding="utf-8").splitlines()]
        if not chunks or len(chunks) != meta["chunk_count"]:
            return _reject(logging.WARNING, "%s holds %d chunks, meta says %s",
                           index_dir / CHUNKS_FILE, len(chunks), meta["chunk_count"])
        for chunk in chunks:
            company, year = parse_filename(chunk.file)
            if (chunk.file not in signature["files"] or chunk.company != company
                    or chunk.fiscal_year != year or not chunk.section
                    or not chunk.text.strip() or not 1 <= chunk.page_start <= chunk.page_end
                    or not _valid_marks(chunk)):
                return _reject(logging.WARNING, "malformed chunk %s p%s", chunk.file, chunk.pages)
        stored = np.load(index_dir / EMBEDDINGS_FILE, allow_pickle=False)
        if stored.dtype != EMBEDDING_DTYPE or stored.shape != (len(chunks), meta["embedding_dim"]):
            return _reject(logging.WARNING, "%s has dtype %s and shape %s",
                           index_dir / EMBEDDINGS_FILE, stored.dtype, stored.shape)
        vectors = _normalise_vectors(stored, len(chunks))
        return FilingsIndex(chunks, vectors, BM25Okapi([tokenize(c.text) for c in chunks]), meta)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, EOFError) as exc:
        return _reject(logging.WARNING, "%s could not be read: %s", index_dir, exc)


def _validate_search(query, company, fiscal_year, section, top_k,
                     filings: set[tuple[str, int]] | None = None) -> None:
    """Raise ValueError for arguments the tool does not accept.

    filings is the set of (company, fiscal_year) the index holds; None checks
    only the types, for a caller that has not loaded the index yet.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if company is not None and company not in COMPANIES:
        raise ValueError(f"company must be one of {COMPANIES}")
    if fiscal_year is not None and type(fiscal_year) is not int:
        raise ValueError("fiscal_year must be an integer")
    if filings is not None and fiscal_year is not None:
        years = tuple(sorted({year for _, year in filings}))
        if fiscal_year not in years:
            raise ValueError(f"fiscal_year must be one of {years}")
        if company is not None and (company, fiscal_year) not in filings:
            held = tuple(sorted(year for ticker, year in filings if ticker == company))
            raise ValueError(f"there is no {company} 10-K for fiscal year {fiscal_year} in the corpus; "
                             f"{company} filings held: {held}")
    if section is not None and section not in SECTIONS:
        raise ValueError(f"section must be one of {SECTIONS}")
    if type(top_k) is not int or not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be an integer from 1 to {MAX_TOP_K}")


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

    1. Validate: non-empty query, company in COMPANIES, fiscal_year among the
       index's years (and that company's filing for it present), section in
       SECTIONS, 1 <= top_k <= MAX_TOP_K.
    2. Candidates = chunks matching every given filter (filters before scoring,
       otherwise the other fiscal year's near-identical text takes the slots).
    3. Embed the query once, as it is; cosine = embeddings @ q.
       BM25 scores from index.bm25 restricted to candidates; a BM25 score of
       zero (no query term in the chunk) earns no rank credit.
    4. Take CANDIDATES_PER_RETRIEVER from each list; fused score =
       VECTOR_WEIGHT/(RRF_K + rank) + BM25_WEIGHT/(RRF_K + rank).
    5. If rerank_fn is given, call it once with (query, candidate texts) and
       order by its scores instead. Default None: no rerank call is ever made.
    6. hits = top_k dicts with keys company, fiscal_year, section, pages, text
       (Chunk.marked_text: "[p. N]" where each page begins), score (rounded to
       4 places), best first.
    """
    result = SearchResult(query=query, filters={
        key: value for key, value in
        (("company", company), ("fiscal_year", fiscal_year), ("section", section))
        if value is not None
    })
    try:
        _validate_search(query, company, fiscal_year, section, top_k,
                         {(c.company, c.fiscal_year) for c in index.chunks})
    except ValueError as exc:
        result.error = f"rejected: {exc}"
        return result
    try:
        candidates = [i for i, c in enumerate(index.chunks)
                      if (company is None or c.company == company)
                      and (fiscal_year is None or c.fiscal_year == fiscal_year)
                      and (section is None or c.section == section)]
        if not candidates:
            return result
        q = _normalise_vectors(embed_fn([query]), 1)[0]
        if q.shape[0] != index.embeddings.shape[1]:
            raise ValueError("Query embedding dimension differs from the index")
        cosine = index.embeddings[candidates] @ q
        lexical = np.asarray(index.bm25.get_scores(tokenize(query)))[candidates]
        scores: dict[int, float] = {}
        for values, weight, skip_zero in ((cosine, VECTOR_WEIGHT, False), (lexical, BM25_WEIGHT, True)):
            order = np.argsort(-values, kind="stable")[:CANDIDATES_PER_RETRIEVER]
            if skip_zero:
                order = order[values[order] > 0]
            for rank, local in enumerate(order, 1):
                i = candidates[int(local)]
                scores[i] = scores.get(i, 0.0) + weight / (RRF_K + rank)
        ranked = sorted(scores, key=lambda i: (-scores[i], i))
        if rerank_fn is not None:
            reranked = np.asarray(rerank_fn(query, [index.chunks[i].text for i in ranked]), dtype=float)
            if reranked.shape != (len(ranked),) or not np.isfinite(reranked).all():
                raise ValueError("Reranker must return one finite score per candidate")
            scores = dict(zip(ranked, reranked.tolist()))
            ranked = sorted(ranked, key=lambda i: (-scores[i], i))
        for i in ranked[:top_k]:
            c = index.chunks[i]
            result.hits.append({
                "company": c.company, "fiscal_year": c.fiscal_year,
                "section": c.section, "pages": c.pages, "text": c.marked_text(),
                "score": round(float(scores[i]), 4),
            })
    except Exception as exc:
        result.hits.clear()
        result.error = f"search failed: {exc}"
    return result


def format_result(result: SearchResult) -> str:
    """JSON with keys query, filters, hits, error, note (UNITS_NOTE), ensure_ascii=False."""
    return json.dumps({
        "query": result.query, "filters": result.filters, "hits": result.hits,
        "error": result.error, "note": UNITS_NOTE,
    }, ensure_ascii=False)


def search_tool_spec(coverage: Coverage = V1) -> dict[str, Any]:
    """OpenAI-style function definition; the prompt that decides when PDF search is used.

    coverage supplies the corpus bounds stated in the description and the
    fiscal_year enum; the default is the take-home's six filings.
    """
    two = coverage.years_are_two()
    return {
        "type": "function",
        "function": {
            "name": "search_filings",
            "description": (
                f"Search {coverage.filings_phrase()} "
                "and return verbatim excerpts in which every page start is marked as [p. N]. "
                "Use it for narrative content: "
                "risk factors, strategy, segment and geography definitions, management's "
                "explanation of why a number changed, and figures that are not in the SQL "
                "database such as YouTube ads revenue. Use run_sql for any number that is in "
                "the database and for all arithmetic.\n"
                "Always set company and fiscal_year when the question names them: "
                + ("the two years' filings" if two else "a company's filings for different years")
                + " are nearly identical in wording and only the filter separates "
                f"them. For a question spanning {'two' if two else 'several'} years, call once per year. A filing's "
                "financial tables also show earlier years as comparative columns, "
                f"{coverage.comparatives_sentence()}\n"
                "Sections: 1 = Business (what the company sells, segment definitions); "
                "1A = Risk Factors; 7 = MD&A (why revenue or margins changed, by segment and "
                "region); 7A = market risk; 8 = financial statements and notes (segment and "
                "geographic tables).\n"
                "Write the query in the filing's own vocabulary and include specific names "
                "(segment, region, product). If results are off-topic, rephrase or drop the "
                "section filter. Quote or closely paraphrase the excerpts and cite company, "
                "fiscal year and the page whose [p. N] marker precedes the quoted text, e.g. "
                "\"AAPL FY2025 10-K, p. 24\"; never cite a range when a marker names the page. "
                + UNITS_NOTE
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "What to look for, phrased in the filing's wording.",
                    },
                    "company": {"type": "string", "enum": list(COMPANIES)},
                    "fiscal_year": {"type": "integer", "enum": list(coverage.filing_years)},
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


_INDEXES: dict[tuple[str, str, str], FilingsIndex] = {}   # (pdf_dir, index_dir, model) -> loaded index
_INDEX_LOCK = threading.Lock()
_EMBEDDER: tuple[Any, Any] | None = None  # (Settings, Embedder): one client per settings, not per call

BUILD_COMMAND = "python -m app.tools.pdf_tool --build"


def _embedder() -> tuple[Any, Any]:
    """Settings and the Embedder for queries and documents; cached while settings are unchanged."""
    global _EMBEDDER
    from app.config import load_settings
    from app.llm import Embedder

    settings = load_settings()
    if _EMBEDDER is None or _EMBEDDER[0] != settings:
        _EMBEDDER = (settings, Embedder(settings))
    return _EMBEDDER


def build_command(pdf_dir: Path, index_dir: Path) -> str:
    """The command that builds the index for these directories."""
    for name, data in DATASETS.items():
        if Path(pdf_dir).resolve() == data.pdf_dir.resolve() and Path(index_dir).resolve() == data.index_dir.resolve():
            return BUILD_COMMAND + ("" if name == "v1" else f" --data {name}")
    return f"{BUILD_COMMAND} --pdf-dir {pdf_dir} --index-dir {index_dir}"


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

    Uses settings.embedding_model as model_name and load_index() only. When
    the index on disk is missing or does not match the PDFs and the model, the
    result is an error naming the build command: building embeds the whole
    corpus, and that spend belongs to an explicit command, not to a search.
    Query vectors come from the embedder's local cache when the same text was
    searched before.
    """
    filters = {key: value for key, value in
               (("company", company), ("fiscal_year", fiscal_year), ("section", section))
               if value is not None}
    try:
        _validate_search(query, company, fiscal_year, section, top_k)
    except ValueError as exc:
        return SearchResult(query=query, filters=filters, error=f"rejected: {exc}")
    try:
        with _INDEX_LOCK:
            settings, embedder = _embedder()
            model = settings.embedding_model
            key = (str(Path(pdf_dir).resolve()), str(Path(index_dir).resolve()), model)
            signature = _index_signature(Path(pdf_dir), model)
            index = _INDEXES.get(key)
            if index is None or any(index.meta.get(k) != v for k, v in signature.items()):
                _INDEXES.pop(key, None)
                index = load_index(index_dir, pdf_dir, model_name=model)
                if index is None:
                    return SearchResult(query=query, filters=filters, error=(
                        f"search failed: the filings index in {index_dir} is missing or does not match "
                        f"the PDFs in {pdf_dir} and the embedding model {model}. Build it once with: "
                        f"{build_command(pdf_dir, index_dir)}"))
                _INDEXES[key] = index
        return search(index, query, embedder.embed_queries, company=company, fiscal_year=fiscal_year,
                      section=section, top_k=top_k)
    except Exception as exc:
        return SearchResult(query=query, filters=filters, error=f"search failed: {exc}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Search the 10-K filings index, or build it with --build")
    parser.add_argument("query", nargs="*")
    parser.add_argument("--company", choices=COMPANIES)
    parser.add_argument("--fiscal-year", type=int)
    parser.add_argument("--section", choices=SECTIONS)
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--data", choices=sorted(DATASETS), help="dataset whose filings to use (default: v1, or DATASET)")
    parser.add_argument("--pdf-dir", type=Path, help="filings directory, instead of --data")
    parser.add_argument("--index-dir", type=Path, help="index directory, instead of --data")
    parser.add_argument("--build", action="store_true",
                        help="build the index (reused when current) and exit; this is the only step that embeds the corpus")
    parser.add_argument("--force", action="store_true", help="with --build: rebuild even when current")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from app.config import dataset as _dataset

    data = _dataset(args.data)
    pdf_dir, index_dir = args.pdf_dir or data.pdf_dir, args.index_dir or data.index_dir
    if args.build:
        settings, embedder = _embedder()
        built = build_index(pdf_dir, index_dir, embedder.embed_documents,
                            model_name=settings.embedding_model, force=args.force)
        print(json.dumps({
            "index_dir": str(index_dir), "chunks": len(built.chunks),
            "embedding_dim": int(built.embeddings.shape[1]), "model_name": built.meta["model_name"],
            "openai_spent_usd": round(embedder.ledger.spent_usd(), 6),
        }))
    elif args.query:
        print(format_result(run_search(
            " ".join(args.query), company=args.company, fiscal_year=args.fiscal_year,
            section=args.section, top_k=args.top_k, pdf_dir=pdf_dir, index_dir=index_dir,
        )))
    else:
        parser.error("give a query, or --build")
