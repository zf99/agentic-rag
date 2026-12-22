"""Spec for app/tools/pdf_tool.py. Run: pytest tests/test_pdf_tool.py

No network: embeddings come from a deterministic bag-of-words fake. Page numbers
below were read off the real PDFs with pymupdf (bold Item headers, TOC pages,
table rows); if the PDFs are rebuilt they must still hold.

Extraction is the slow step (find_tables), so pages_of() caches it per PDF for
the whole session and the index fixture builds through the same cache.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import re
import shutil
from pathlib import Path

import numpy as np
import pymupdf
import pytest

from app.tools import pdf_tool
from app.tools.pdf_tool import Chunk, SearchResult

PDF_DIR = Path(__file__).resolve().parents[1] / "data" / "pdfs"
FILES = sorted(p.name for p in PDF_DIR.glob("*.pdf"))
AAPL25, AAPL24, GOOGL25, MSFT25 = "AAPL_FY2025_10-K.pdf", "AAPL_FY2024_10-K.pdf", "GOOGL_FY2025_10-K.pdf", "MSFT_FY2025_10-K.pdf"
DIM = 256


def fake_embed(texts):
    """Hashed bag of words, unit length: lexical overlap looks like cosine similarity."""
    vectors = []
    for text in texts:
        v = np.zeros(DIM)
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(token.encode()).hexdigest(), 16) % DIM] += 1.0
        norm = np.linalg.norm(v)
        vectors.append((v / norm if norm else v).tolist())
    return vectors


class RecordingEmbedder:
    def __init__(self):
        self.calls: list[list[str]] = []

    def __call__(self, texts):
        self.calls.append(list(texts))
        return fake_embed(texts)


@pytest.fixture(scope="session")
def embedder():
    return RecordingEmbedder()


@pytest.fixture(scope="session")
def index_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("index")


_PAGES: dict[Path, list[pdf_tool.Page]] = {}
_extract_pages = pdf_tool.extract_pages


def pages_of(name_or_path) -> list[pdf_tool.Page]:
    """extract_pages, once per PDF per session."""
    path = Path(name_or_path)
    if not path.is_absolute():
        path = PDF_DIR / path
    path = path.resolve()
    if path not in _PAGES:
        _PAGES[path] = _extract_pages(path)
    return _PAGES[path]


@pytest.fixture(scope="session")
def index(index_dir, embedder):
    pdf_tool.extract_pages = pages_of                          # build through the session cache
    try:
        built = pdf_tool.build_index(PDF_DIR, index_dir, embedder, model_name="fake-bow-256")
    finally:
        pdf_tool.extract_pages = _extract_pages
    embedder.build_calls = list(embedder.calls)
    return built


def by_file(index, name) -> list[Chunk]:
    return [c for c in index.chunks if c.file == name]


# ---- filenames and tokens ----------------------------------------------------

@pytest.mark.parametrize("name,expected", [
    (AAPL25, ("AAPL", 2025)),
    ("GOOGL_FY2024_10-K.pdf", ("GOOGL", 2024)),
])
def test_parse_filename(name, expected):
    assert pdf_tool.parse_filename(name) == expected


@pytest.mark.parametrize("bad", ["notes.pdf", "TSLA_FY2025_10-K.pdf", "AAPL_2025.pdf"])
def test_parse_filename_rejects_other_files(bad):
    with pytest.raises(ValueError):
        pdf_tool.parse_filename(bad)


def test_tokenize_keeps_digits_and_lowercases():
    assert pdf_tool.tokenize("YouTube ads: $40,367 (2025)") == ["youtube", "ads", "40", "367", "2025"]


# ---- section detection -------------------------------------------------------

@pytest.mark.parametrize("name,expected,toc_page", [
    (AAPL25, {"1": 4, "1A": 7, "1B": 19, "7": 22, "7A": 28, "8": 29}, 3),
    (GOOGL25, {"1": 4, "1A": 9, "1B": 26, "7": 29, "7A": 44, "8": 46}, 3),
    (MSFT25, {"1": 3, "1A": 16, "1B": 29, "7": 33, "7A": 47, "8": 47}, 2),
    # FY2024: AAPL and MSFT print the bold Item 1 header at the bottom of the TOC page.
    (AAPL24, {"1": 3, "1A": 7, "1B": 19, "7": 23, "7A": 29, "8": 29}, 3),
    ("MSFT_FY2024_10-K.pdf", {"1": 3, "1A": 20, "1B": 35, "7": 39, "7A": 54, "8": 55}, 2),
    ("GOOGL_FY2024_10-K.pdf", {"1": 5, "1A": 12, "1B": 28, "7": 32, "7A": 48, "8": 51}, 3),
])
def test_section_starts_come_from_bold_headers_only(name, expected, toc_page):
    starts = pdf_tool.detect_section_starts(PDF_DIR / name)
    for code, page in expected.items():
        assert starts[code] == page, (name, code, starts.get(code))
    # The table of contents lists every Item; its entries are not section starts.
    assert toc_page not in {starts[c] for c in ("1A", "1B", "7", "7A", "8")}


@pytest.mark.parametrize("name,page,expected", [
    (AAPL25, 3, True), (GOOGL25, 3, True), (MSFT25, 2, True),
    (AAPL25, 7, False), (AAPL25, 10, False), (MSFT25, 3, False),
])
def test_toc_pages_are_recognised(name, page, expected):
    doc = pymupdf.open(PDF_DIR / name)
    assert pdf_tool.is_toc_page(doc.load_page(page - 1)) is expected


# ---- boilerplate -------------------------------------------------------------

def page_texts(name):
    doc = pymupdf.open(PDF_DIR / name)
    return [doc.load_page(i).get_text("text") for i in range(doc.page_count)]


def test_boilerplate_lines_are_the_running_headers_and_footers():
    apple = pdf_tool.boilerplate_lines(page_texts(AAPL25))
    assert any(line.startswith("Apple Inc. | 2025 Form 10-K") for line in apple)
    assert len(apple) <= 3
    alphabet = pdf_tool.boilerplate_lines(page_texts(GOOGL25))
    assert {"Alphabet Inc.", "Table of Contents"} <= alphabet
    assert len(alphabet) <= 4
    microsoft = pdf_tool.boilerplate_lines(page_texts(MSFT25))
    assert {"PART I", "PART II", "Item"} <= microsoft           # 'Item 7', 'Item 1A' running headers
    # Table year headers repeat on a third of the pages too; they are not boilerplate.
    assert not any(re.fullmatch(r"\d{4}", line) for line in apple | alphabet | microsoft)


# ---- page extraction ---------------------------------------------------------

@pytest.fixture(scope="module")
def aapl25_pages():
    return pages_of(AAPL25)


def test_extract_pages_covers_every_page_and_tags_sections(aapl25_pages):
    assert len(aapl25_pages) == 58
    assert [p.number for p in aapl25_pages] == list(range(1, 59))
    page = {p.number: p for p in aapl25_pages}
    assert page[3].is_toc and not page[3].segments          # pure TOC: nothing kept
    assert page[4].segments[0].section == "1"
    assert page[10].section == "1A"
    assert page[24].section == "7"
    assert page[2].section == pdf_tool.OTHER_SECTION         # before Item 1


def test_extract_pages_removes_footers_but_keeps_text(aapl25_pages):
    for page in aapl25_pages:
        assert "Apple Inc. | 2025 Form 10-K" not in page.text
    assert "Risk Factors" in {p.number: p for p in aapl25_pages}[7].text


def test_table_year_headers_survive_boilerplate_removal(aapl25_pages):
    page = {p.number: p for p in aapl25_pages}[24]              # net sales by segment: 2025 / 2024 / 2023
    assert re.search(r"^2025$", page.text, re.M) and re.search(r"^2024$", page.text, re.M)
    googl = {p.number: p for p in pages_of(GOOGL25)}[36]        # revenues by type: 2024 / 2025
    assert re.search(r"^2024$", googl.text, re.M) and re.search(r"^2025$", googl.text, re.M)


def test_section_header_opens_a_new_segment():
    pages = {p.number: p for p in pages_of(MSFT25)}
    sections = [s.section for s in pages[47].segments]
    assert sections[-2:] == ["7A", "8"]                       # two headers on one page
    assert pages[47].segments[-2].text.lstrip().startswith("ITEM 7A")
    assert pages[16].segments[-1].text.lstrip().startswith("ITEM 1A")


def test_toc_page_keeps_text_after_its_first_bold_header():
    # AAPL FY2024 starts Item 1 at the bottom of its table-of-contents page.
    pages = {p.number: p for p in pages_of(AAPL24)}
    page = pages[3]
    assert page.is_toc
    assert page.segments and page.segments[0].section == "1"
    assert page.text.lstrip().startswith("Item 1")
    assert "9A" not in page.text                              # the TOC entries are gone


@pytest.mark.parametrize("raw,expected", [
    ("36147 ,", "36,147"), ("64377\n,", "64,377"), ("1,234", "1,234"),     # find_tables' displaced commas
    ("2025", "2025"), ("2025 2024", "2025 2024"), ("12", "12"),             # years and small counts stay
    ("(11596) ,", "(11,596)"), ("(17)", "(17)"), ("15%", "15%"), ("1.5", "1.5"), ("$", "$"),
])
def test_clean_cell_fixes_displaced_commas_but_leaves_years(raw, expected):
    assert pdf_tool._clean_cell(raw) == expected


def test_tables_are_rendered_as_rows_with_labels_and_numbers():
    googl = {p.number: p for p in pages_of(GOOGL25)}
    assert re.search(r"YouTube ads \| 36,147 \| 40,367", googl[36].text)
    assert "Google subscriptions, platforms, and devices |" in googl[36].text   # label read from its cell box
    assert "Other Americas (1) |" in googl[37].text
    aapl = {p.number: p for p in pages_of(AAPL25)}
    assert re.search(r"Greater China \| 64,377 \| \(4\)% \| 66,952", aapl[24].text)
    assert "Wearables, Home and Accessories |" in aapl[24].text
    msft = {p.number: p for p in pages_of(MSFT25)}
    assert re.search(r"\| 2025 \| 2024 \| Percentage Change", msft[37].text)  # years are years, not '2,025'
    assert "2,025" not in msft[37].text


# ---- chunks ------------------------------------------------------------------

def test_chunks_carry_metadata_and_respect_the_size_cap(index):
    assert index.chunks
    for chunk in index.chunks:
        assert chunk.company in pdf_tool.COMPANIES
        assert chunk.fiscal_year in pdf_tool.FISCAL_YEARS
        assert chunk.file in FILES
        assert chunk.section in pdf_tool.SECTIONS or chunk.section not in ("", None)
        assert 1 <= chunk.page_start <= chunk.page_end
        assert chunk.text.strip()
        assert len(chunk.text) <= pdf_tool.MAX_CHUNK_CHARS, (chunk.file, chunk.pages, len(chunk.text))
    for name in FILES:
        assert len(by_file(index, name)) >= 30, name


def test_chunks_start_at_section_headers(index):
    assert any(c.section == "1A" and c.text.lstrip().startswith("ITEM 1A") for c in by_file(index, MSFT25))
    assert any(c.section == "1A" and c.text.lstrip().startswith("Item 1A") for c in by_file(index, AAPL25))


def test_chunks_from_toc_pages(index):
    assert not [c for c in by_file(index, AAPL25) if c.page_start == 3]
    assert not [c for c in by_file(index, MSFT25) if c.page_start == 2]
    from_toc = [c for c in by_file(index, AAPL24) if c.page_start == 3]
    assert from_toc and all(c.section == "1" and "9A" not in c.text for c in from_toc)


def test_chunks_contain_no_boilerplate(index):
    for chunk in index.chunks:
        assert "Apple Inc. | 2025 Form 10-K" not in chunk.text
        assert "Table of Contents" not in chunk.text


def test_chunks_start_on_word_boundaries(index):
    """The overlap begins at whitespace, so no chunk opens with the tail of a word."""
    checked = 0
    for a, b in zip(index.chunks, index.chunks[1:]):
        if (a.file, a.section) != (b.file, b.section):
            continue
        head = b.text[:40]
        at = a.text.rfind(head)
        if at > 0:
            checked += 1
            assert a.text[at - 1].isspace(), (b.file, b.pages, head)
    assert checked > len(index.chunks) // 2


def test_chunk_pages_records_where_each_page_begins():
    pages = [pdf_tool.Page(4, False, [pdf_tool.Segment("1", "First section")]),
             pdf_tool.Page(5, False, [pdf_tool.Segment("1", "Continuation")])]
    (chunk,) = pdf_tool.chunk_pages(pages, company="AAPL", fiscal_year=2025, file=AAPL25)
    assert chunk.text == "First section\n\nContinuation" and chunk.page_marks == [[0, 4], [15, 5]]
    assert chunk.marked_text() == "[p. 4] First section\n\n[p. 5] Continuation"
    assert Chunk("AAPL", 2025, AAPL25, "1", 9, 9, "one page").marked_text() == "[p. 9] one page"


def test_page_marks_point_at_text_that_is_really_on_that_page(index):
    doc = pymupdf.open(PDF_DIR / AAPL25)
    squeeze = lambda s: re.sub(r"\s+", "", s)
    page_text = {i + 1: squeeze(doc.load_page(i).get_text("text")) for i in range(doc.page_count)}
    checked = 0
    for chunk in by_file(index, AAPL25):
        assert chunk.page_marks[0] == [0, chunk.page_start] and chunk.page_marks[-1][1] == chunk.page_end
        for offset, page in chunk.page_marks[1:]:
            probe = squeeze(chunk.text[offset:offset + 60])
            assert probe[:40] in page_text[page], (chunk.pages, page, probe)
            checked += 1
    assert checked > 50


def test_hits_mark_every_page_start(index):
    result = pdf_tool.search(index, "Greater China net sales", fake_embed, company="AAPL", fiscal_year=2025, section="7")
    assert result.ok and all(h["text"].startswith("[p. ") for h in result.hits)
    spanning = [h for h in result.hits if "-" in h["pages"]]
    assert spanning and all(h["text"].count("[p. ") >= 2 for h in spanning)


def test_pages_label_is_a_range_when_a_chunk_spans_pages():
    assert Chunk("AAPL", 2025, AAPL25, "1A", 10, 10, "x").pages == "10"
    assert Chunk("AAPL", 2025, AAPL25, "1A", 10, 11, "x").pages == "10-11"


# ---- index persistence -------------------------------------------------------

def test_index_files_dtype_and_normalisation(index, index_dir):
    meta = json.loads((index_dir / pdf_tool.META_FILE).read_text())
    assert meta["model_name"] == "fake-bow-256"
    assert meta["chunk_tokens"] == pdf_tool.CHUNK_TOKENS
    assert set(meta["files"]) == set(FILES)
    stored = np.load(index_dir / pdf_tool.EMBEDDINGS_FILE)
    assert stored.dtype == pdf_tool.EMBEDDING_DTYPE
    assert stored.shape == (len(index.chunks), DIM)
    assert np.allclose(np.linalg.norm(stored.astype(np.float32), axis=1), 1.0, atol=1e-2)
    lines = (index_dir / pdf_tool.CHUNKS_FILE).read_text().splitlines()
    assert len(lines) == len(index.chunks)


def test_build_hands_every_chunk_text_to_the_embedder_once_and_bare(index, embedder):
    # Splitting into requests that fit the provider's limits is the embedder's job (tests/test_llm.py).
    assert embedder.build_calls == [[chunk.text for chunk in index.chunks]]


def test_load_index_roundtrip_and_meta_validation(tmp_path):
    pdfs, idx = tmp_path / "pdfs", tmp_path / "index"
    pdfs.mkdir()
    shutil.copy(PDF_DIR / AAPL25, pdfs / AAPL25)
    rec = RecordingEmbedder()
    built = pdf_tool.build_index(pdfs, idx, rec, model_name="fake-bow-256")
    calls_after_build = len(rec.calls)

    loaded = pdf_tool.load_index(idx, pdfs, model_name="fake-bow-256")
    assert loaded is not None
    assert len(loaded.chunks) == len(built.chunks)
    assert loaded.embeddings.shape == built.embeddings.shape
    assert pdf_tool.load_index(idx, pdfs, model_name="some-other-model") is None

    again = pdf_tool.build_index(pdfs, idx, rec, model_name="fake-bow-256")
    assert len(again.chunks) == len(built.chunks)
    assert len(rec.calls) == calls_after_build                # cache hit: nothing re-embedded

    # A fresh checkout or an unzipped submission gives every PDF a new mtime; content decides.
    os.utime(pdfs / AAPL25, ns=(10**9, 10**9))
    assert pdf_tool.load_index(idx, pdfs, model_name="fake-bow-256") is not None
    meta = json.loads((idx / pdf_tool.META_FILE).read_text())
    assert set(meta["files"][AAPL25]) == {"size", "sha256"}

    with open(pdfs / AAPL25, "ab") as handle:
        handle.write(b"\n")                                   # file changed: index is stale
    assert pdf_tool.load_index(idx, pdfs, model_name="fake-bow-256") is None


# ---- search ------------------------------------------------------------------

@pytest.mark.parametrize("company,fiscal_year", [("AAPL", 2025), ("AAPL", 2024), ("MSFT", 2025), ("GOOGL", 2024)])
def test_filters_are_applied_before_ranking(index, company, fiscal_year):
    result = pdf_tool.search(index, "revenue growth and risk", fake_embed,
                             company=company, fiscal_year=fiscal_year, top_k=pdf_tool.MAX_TOP_K)
    assert result.ok, result.error
    assert len(result.hits) == pdf_tool.MAX_TOP_K
    assert all(h["company"] == company and h["fiscal_year"] == fiscal_year for h in result.hits)


def test_section_filter_is_exact(index):
    result = pdf_tool.search(index, "supply chain", fake_embed, company="AAPL", fiscal_year=2025, section="1A")
    assert result.ok and result.hits
    assert all(h["section"] == "1A" for h in result.hits)


def test_q017_youtube_ads_rows_are_among_the_default_hits(index):
    # With the bag-of-words fake the order inside the top five is not meaningful
    # (a three-word query is mostly hash noise); what the agent needs is that the
    # revenue table on pages 36-37 is among the excerpts it receives. Ranking with
    # the real embedding model is measured by the retrieval metric of the evaluation.
    result = pdf_tool.search(index, "YouTube ads revenues", fake_embed, company="GOOGL", fiscal_year=2025)
    assert result.ok and len(result.hits) == pdf_tool.DEFAULT_TOP_K
    assert any("YouTube ads | 36,147 | 40,367" in h["text"] and h["pages"] == "36-37" for h in result.hits)


def test_bm25_gives_no_rank_credit_for_zero_scores():
    chunks = [Chunk("AAPL", 2025, AAPL25, "1", 4, 4, "apple"),
              Chunk("AAPL", 2025, AAPL25, "1", 5, 5, "banana"),
              Chunk("AAPL", 2025, AAPL25, "1", 6, 6, "cherry")]
    vectors = np.array([[1.0, 0.0], [0.6, 0.8], [0.0, 1.0]], dtype=np.float32)   # cosine with [1, 0]: 1, .6, 0
    index = pdf_tool.FilingsIndex(chunks, vectors, pdf_tool.BM25Okapi([["apple"], ["banana"], ["cherry"]]), {})
    result = pdf_tool.search(index, "zzzz", lambda texts: [[1.0, 0.0]], top_k=3)
    assert result.ok and [h["pages"] for h in result.hits] == ["4", "5", "6"]
    # No query term occurs anywhere, so only the vector list contributes: 2/(60+rank).
    assert [h["score"] for h in result.hits] == [round(2 / 61, 4), round(2 / 62, 4), round(2 / 63, 4)]


def test_hits_carry_citation_fields(index):
    result = pdf_tool.search(index, "Greater China net sales", fake_embed, company="AAPL", fiscal_year=2025)
    assert result.ok and len(result.hits) == pdf_tool.DEFAULT_TOP_K
    for hit in result.hits:
        assert {"company", "fiscal_year", "section", "pages", "text", "score"} <= set(hit)
        assert re.fullmatch(r"\d+(-\d+)?", hit["pages"])
    scores = [h["score"] for h in result.hits]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.parametrize("kwargs", [
    dict(top_k=0), dict(top_k=pdf_tool.MAX_TOP_K + 1),
    dict(company="TSLA"), dict(fiscal_year=2023), dict(section="2"),
])
def test_bad_arguments_are_rejected_without_raising(index, kwargs):
    result = pdf_tool.search(index, "anything", fake_embed, **kwargs)
    assert not result.ok
    assert result.error.startswith("rejected")
    assert result.hits == []


def test_empty_query_is_rejected(index):
    assert not pdf_tool.search(index, "   ", fake_embed).ok


def test_query_is_embedded_once_as_it_is(index):
    rec = RecordingEmbedder()
    pdf_tool.search(index, "supply chain", rec, company="AAPL", fiscal_year=2025)
    assert rec.calls == [["supply chain"]]            # no instruction prefix: that was a qwen embedding convention
    assert not hasattr(pdf_tool, "QUERY_INSTRUCTION")


def test_a_filing_the_corpus_lacks_is_rejected_with_the_years_it_has():
    chunks = [Chunk("AAPL", 2026, "AAPL_FY2026_10-K.pdf", "1", 4, 4, "apple"),
              Chunk("GOOGL", 2025, GOOGL25, "1", 5, 5, "alphabet")]
    index = pdf_tool.FilingsIndex(chunks, np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
                                  pdf_tool.BM25Okapi([["apple"], ["alphabet"]]), {})
    embed = lambda texts: [[1.0, 0.0]]
    missing = pdf_tool.search(index, "anything", embed, company="GOOGL", fiscal_year=2026)
    assert missing.error.startswith("rejected: there is no GOOGL 10-K for fiscal year 2026") and "(2025,)" in missing.error
    assert pdf_tool.search(index, "anything", embed, fiscal_year=2026).ok        # the year exists for another company
    assert pdf_tool.search(index, "anything", embed, fiscal_year=2024).error.startswith("rejected: fiscal_year must be one of (2025, 2026)")


def test_rerank_hook_is_off_by_default_and_honoured_when_given(index):
    assert inspect.signature(pdf_tool.search).parameters["rerank_fn"].default is None
    seen = []

    def rerank_fn(query, docs):
        seen.append((query, list(docs)))
        return list(range(len(docs)))                         # the last candidate scores highest

    result = pdf_tool.search(index, "supply chain", fake_embed, company="AAPL", fiscal_year=2025,
                             top_k=3, rerank_fn=rerank_fn)
    assert result.ok and len(seen) == 1
    query, docs = seen[0]
    assert query == "supply chain" and 3 <= len(docs) <= 2 * pdf_tool.CANDIDATES_PER_RETRIEVER
    chunk = next(c for c in index.chunks if c.text == docs[-1])      # the reranker sees raw text
    assert result.hits[0]["text"] == chunk.marked_text()


# ---- output and tool spec ----------------------------------------------------

def test_format_result_is_json_with_a_units_note(index):
    result = pdf_tool.search(index, "YouTube ads revenues", fake_embed, company="GOOGL", fiscal_year=2025)
    payload = json.loads(pdf_tool.format_result(result))
    assert set(payload) == {"query", "filters", "hits", "error", "note"}
    assert "millions" in payload["note"]
    assert payload["filters"] == {"company": "GOOGL", "fiscal_year": 2025}
    assert payload["hits"][0]["pages"]


def test_format_result_carries_errors():
    payload = json.loads(pdf_tool.format_result(SearchResult(query="x", error="rejected: bad")))
    assert payload["error"] == "rejected: bad" and payload["hits"] == []


def test_tool_spec_is_complete():
    spec = pdf_tool.search_tool_spec()
    fn = spec["function"]
    assert fn["name"] == "search_filings"
    params = fn["parameters"]
    assert params["required"] == ["query"]
    assert params["additionalProperties"] is False
    assert params["properties"]["company"]["enum"] == list(pdf_tool.COMPANIES)
    assert params["properties"]["fiscal_year"]["enum"] == list(pdf_tool.FISCAL_YEARS)
    assert params["properties"]["section"]["enum"] == list(pdf_tool.SECTIONS)
    assert params["properties"]["top_k"]["maximum"] == pdf_tool.MAX_TOP_K
    for must in ("run_sql", "fiscal_year", "millions", "1A", "page", "comparative", "[p. N]",
                 "the six 10-K filings (AAPL, MSFT, GOOGL; fiscal years 2024 and 2025)",
                 "the FY2024 filing can supply FY2023 and FY2022 amounts; the FY2023 10-K itself is not available"):
        assert must in fn["description"], must
    assert "TODO" not in fn["description"]


def test_tool_spec_states_the_bounds_of_another_corpus():
    from app.coverage import Coverage
    wider = Coverage(sql_years=(("AAPL", 2019, 2026), ("MSFT", 2019, 2026), ("GOOGL", 2019, 2025)),
                     filings=(("AAPL", (2023, 2024, 2025, 2026)), ("MSFT", (2023, 2024, 2025, 2026)),
                              ("GOOGL", (2023, 2024, 2025))))
    fn = pdf_tool.search_tool_spec(wider)["function"]
    assert fn["parameters"]["properties"]["fiscal_year"]["enum"] == [2023, 2024, 2025, 2026]
    for must in ("the eleven 10-K filings", "GOOGL: fiscal years 2023 to 2025", "spanning several years",
                 "the FY2023 filing can supply FY2022 and FY2021 amounts; the FY2022 10-K itself is not available"):
        assert must in fn["description"], must
    assert "the two years' filings" not in fn["description"]


# ---- integration (real embeddings) -------------------------------------------

@pytest.mark.skipif(
    not (os.environ.get("RUN_INTEGRATION") and os.environ.get("OPENAI_API_KEY")),
    reason="set RUN_INTEGRATION=1 and OPENAI_API_KEY to hit the embedding API",
)
def test_integration_q017_with_real_embeddings():
    result = pdf_tool.run_search("YouTube ads revenues", company="GOOGL", fiscal_year=2025)
    assert result.ok, result.error
    assert "YouTube ads" in result.hits[0]["text"]


# Direct chunking checks isolate splitting behavior from index construction.
def test_chunk_pages_preserves_order_and_separates_recurring_sections():
    pages = [
        pdf_tool.Page(4, False, [pdf_tool.Segment('1', 'First section')]),
        pdf_tool.Page(5, False, [
            pdf_tool.Segment('1', 'Continuation'),
            pdf_tool.Segment('1A', 'Risk Factors'),
            pdf_tool.Segment('1', 'Later reference'),
        ]),
    ]
    chunks = pdf_tool.chunk_pages(pages, company='AAPL', fiscal_year=2025, file=AAPL25)
    assert [(c.section, c.pages) for c in chunks] == [('1', '4-5'), ('1A', '5'), ('1', '5')]
    assert [c.text for c in chunks] == [
        'First section\n\nContinuation', 'Risk Factors', 'Later reference',
    ]
    assert all((c.company, c.fiscal_year, c.file) == ('AAPL', 2025, AAPL25) for c in chunks)


def test_chunk_pages_hard_splits_with_overlap_and_no_lost_text(monkeypatch):
    monkeypatch.setattr(pdf_tool, 'CHARS_PER_TOKEN', 1)
    monkeypatch.setattr(pdf_tool, 'CHUNK_TOKENS', 12)
    monkeypatch.setattr(pdf_tool, 'CHUNK_OVERLAP_TOKENS', 3)
    monkeypatch.setattr(pdf_tool, 'MAX_CHUNK_CHARS', 10)
    text = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    chunks = pdf_tool.chunk_pages(
        [pdf_tool.Page(7, False, [pdf_tool.Segment('1A', text)])],
        company='AAPL', fiscal_year=2025, file=AAPL25,
    )
    assert all(0 < len(c.text) <= 10 and c.pages == '7' for c in chunks)
    assert all(a.text[-3:] == b.text[:3] for a, b in zip(chunks, chunks[1:]))
    assert chunks[0].text + ''.join(c.text[3:] for c in chunks[1:]) == text


def test_chunk_pages_recurses_to_line_boundaries_and_tracks_overlap_pages(monkeypatch):
    monkeypatch.setattr(pdf_tool, 'CHARS_PER_TOKEN', 1)
    monkeypatch.setattr(pdf_tool, 'CHUNK_TOKENS', 12)
    monkeypatch.setattr(pdf_tool, 'CHUNK_OVERLAP_TOKENS', 3)
    pages = [
        pdf_tool.Page(1, False, [pdf_tool.Segment('7', 'abcdef\nghijklmnop')]),
        pdf_tool.Page(2, True, []),
        pdf_tool.Page(3, False, [pdf_tool.Segment('7', 'qrstuv')]),
    ]
    chunks = pdf_tool.chunk_pages(pages, company='AAPL', fiscal_year=2025, file=AAPL25)
    assert chunks[0].text == 'abcdef'  # No paragraph break fits; use a newline.
    assert any(c.pages == '1-3' for c in chunks)
    assert chunks[-1].page_end == 3
    assert all(len(c.text) <= 12 for c in chunks)


def test_chunk_pages_starts_each_chunk_on_a_word_boundary(monkeypatch):
    monkeypatch.setattr(pdf_tool, 'CHARS_PER_TOKEN', 1)
    monkeypatch.setattr(pdf_tool, 'CHUNK_TOKENS', 20)
    monkeypatch.setattr(pdf_tool, 'CHUNK_OVERLAP_TOKENS', 7)    # 20 - 7 lands inside a word
    words = [f"w{i:03d}" for i in range(40)]
    text = " ".join(words)
    chunks = pdf_tool.chunk_pages([pdf_tool.Page(1, False, [pdf_tool.Segment('7', text)])],
                                  company='AAPL', fiscal_year=2025, file=AAPL25)
    assert len(chunks) > 5
    for chunk in chunks:
        assert set(chunk.text.split()) <= set(words), chunk.text   # no word is cut in two
    assert [w for c in chunks for w in c.text.split()][-1] == words[-1]


def test_chunk_pages_empty_input():
    assert pdf_tool.chunk_pages([], company='AAPL', fiscal_year=2025, file=AAPL25) == []
    assert pdf_tool.chunk_pages(
        [pdf_tool.Page(3, True, [])], company='AAPL', fiscal_year=2025, file=AAPL25,
    ) == []


def test_build_reuses_stored_embeddings_when_texts_are_unchanged(tmp_path, monkeypatch):
    pdfs, idx = tmp_path / 'pdfs', tmp_path / 'index'
    pdfs.mkdir()
    (pdfs / AAPL25).write_bytes(b'fake PDF for stub extraction')
    pages = [pdf_tool.Page(4, False, [pdf_tool.Segment('1', 'Apple products and revenue')]),
             pdf_tool.Page(5, False, [pdf_tool.Segment('1A', 'Supply chain risk factors')])]
    monkeypatch.setattr(pdf_tool, 'extract_pages', lambda path: pages)
    rec = RecordingEmbedder()
    built = pdf_tool.build_index(pdfs, idx, rec, model_name='test')
    assert len(rec.calls) == 1
    # A metadata-only change: the stored index is stale by its signature, the texts are not.
    meta = json.loads((idx / pdf_tool.META_FILE).read_text())
    meta["version"] = 1
    (idx / pdf_tool.META_FILE).write_text(json.dumps(meta))
    assert pdf_tool.load_index(idx, pdfs, model_name='test') is None
    again = pdf_tool.build_index(pdfs, idx, rec, model_name='test')
    assert len(rec.calls) == 1 and np.allclose(again.embeddings, built.embeddings)
    assert pdf_tool.load_index(idx, pdfs, model_name='test') is not None
    # Another model's vectors are never reused.
    assert pdf_tool.build_index(pdfs, idx, rec, model_name='other', force=True) and len(rec.calls) == 2
    # A changed text is embedded again.
    pages[0].segments[0].text = 'Apple products, services and revenue'
    pdf_tool.build_index(pdfs, idx, rec, model_name='test', force=True)
    assert len(rec.calls) == 3


def test_load_index_rejects_inconsistent_page_marks(tmp_path, monkeypatch):
    pdfs, idx = tmp_path / 'pdfs', tmp_path / 'index'
    pdfs.mkdir()
    (pdfs / AAPL25).write_bytes(b'fake PDF for stub extraction')
    monkeypatch.setattr(pdf_tool, 'extract_pages', lambda path: [
        pdf_tool.Page(4, False, [pdf_tool.Segment('1', 'Apple products and revenue')]),
        pdf_tool.Page(5, False, [pdf_tool.Segment('1', 'Supply chain risk factors')]),
    ])
    pdf_tool.build_index(pdfs, idx, RecordingEmbedder(), model_name='test')
    assert pdf_tool.load_index(idx, pdfs, model_name='test').chunks[0].page_marks == [[0, 4], [28, 5]]
    for bad in ([[0, 4], [500, 5]], [[0, 4], [28, 7]], [[3, 4], [28, 5]], [[0, 4], [28, 5], [20, 5]]):
        lines = [json.loads(l) for l in (idx / pdf_tool.CHUNKS_FILE).read_text().splitlines()]
        lines[0]["page_marks"] = bad
        (idx / pdf_tool.CHUNKS_FILE).write_text("".join(json.dumps(l) + "\n" for l in lines))
        meta = json.loads((idx / pdf_tool.META_FILE).read_text())
        meta["checksums"][pdf_tool.CHUNKS_FILE] = __import__("hashlib").sha256((idx / pdf_tool.CHUNKS_FILE).read_bytes()).hexdigest()
        (idx / pdf_tool.META_FILE).write_text(json.dumps(meta))
        assert pdf_tool.load_index(idx, pdfs, model_name='test') is None, bad


def test_small_index_rejects_corrupt_cache_and_rebuilds(tmp_path, monkeypatch):
    pdfs, idx = tmp_path / 'pdfs', tmp_path / 'index'
    pdfs.mkdir()
    (pdfs / AAPL25).write_bytes(b'fake PDF for stub extraction')
    monkeypatch.setattr(pdf_tool, 'extract_pages', lambda path: [
        pdf_tool.Page(4, False, [pdf_tool.Segment('1', 'Apple products and revenue')]),
        pdf_tool.Page(5, False, [pdf_tool.Segment('1A', 'Supply chain risk factors')]),
    ])
    rec = RecordingEmbedder()
    built = pdf_tool.build_index(pdfs, idx, rec, model_name='test')
    assert len(built.chunks) == 2
    calls = len(rec.calls)
    assert pdf_tool.build_index(pdfs, idx, rec, model_name='test').chunks == built.chunks
    assert len(rec.calls) == calls
    (idx / pdf_tool.EMBEDDINGS_FILE).write_bytes(b'corrupted')
    assert pdf_tool.load_index(idx, pdfs, model_name='test') is None
    pdf_tool.build_index(pdfs, idx, rec, model_name='test')
    assert len(rec.calls) == calls + 1
    assert pdf_tool.load_index(idx, pdfs, model_name='test') is not None


def test_search_reports_embedding_errors_and_skips_empty_candidates():
    chunks = [Chunk('AAPL', 2025, AAPL25, '1', 4, 4, 'Apple revenue')]
    index = pdf_tool.FilingsIndex(
        chunks, np.array([[1., 0.]], dtype=np.float32),
        pdf_tool.BM25Okapi([['apple', 'revenue']]), {},
    )
    calls = []
    def bad_embed(texts):
        calls.append(texts)
        return [[0., 0.]]
    result = pdf_tool.search(index, 'revenue', bad_embed, company='MSFT')
    assert result.ok and not result.hits and not calls
    result = pdf_tool.search(index, 'revenue', bad_embed)
    assert not result.ok and 'zero-length' in result.error
    assert not pdf_tool.search(index, 'revenue', bad_embed, top_k=True).ok


@pytest.fixture
def run_search_setup(tmp_path, monkeypatch):
    """One stub PDF, no index yet, and a fake Embedder behind run_search."""
    from app import config, llm
    pdfs, idx = tmp_path / 'pdfs', tmp_path / 'index'
    pdfs.mkdir()
    (pdfs / AAPL25).write_bytes(b'fake PDF for stub extraction')
    monkeypatch.setattr(pdf_tool, 'extract_pages', lambda path: [
        pdf_tool.Page(4, False, [pdf_tool.Segment('1', 'Apple products and revenue')]),
    ])
    monkeypatch.setattr(pdf_tool, '_INDEXES', {})
    monkeypatch.setattr(pdf_tool, '_EMBEDDER', None)
    monkeypatch.setattr(config, 'load_settings', lambda: config.Settings(
        deepseek_api_key='test-only', openai_api_key='test-only', embedding_model='fake-model',
    ))
    calls = {'documents': [], 'queries': []}

    class FakeEmbedder:
        def __init__(self, settings):
            pass

        def embed_documents(self, texts):
            calls['documents'].append(list(texts))
            return fake_embed(texts)

        def embed_queries(self, texts):
            calls['queries'].append(list(texts))
            return fake_embed(texts)

    monkeypatch.setattr(llm, 'Embedder', FakeEmbedder)
    return pdfs, idx, calls


def test_run_search_never_builds_the_index_and_names_the_build_command(run_search_setup):
    pdfs, idx, calls = run_search_setup
    result = pdf_tool.run_search('Apple revenue', pdf_dir=pdfs, index_dir=idx)
    assert not result.ok and result.hits == []
    assert 'python -m app.tools.pdf_tool --build' in result.error and str(idx) in result.error
    assert calls == {'documents': [], 'queries': []} and not idx.exists()      # nothing embedded, nothing written
    payload = json.loads(pdf_tool.format_result(result))
    assert 'pdf_tool --build' in payload['error']                              # the model and the user both see it


def test_run_search_loads_a_built_index_and_reuses_the_memory_cache(run_search_setup, monkeypatch):
    pdfs, idx, calls = run_search_setup
    pdf_tool.build_index(pdfs, idx, fake_embed, model_name='fake-model')       # the explicit build step
    loads = []
    real_load = pdf_tool.load_index
    monkeypatch.setattr(pdf_tool, 'load_index', lambda *a, **k: (loads.append(1), real_load(*a, **k))[1])
    for _ in range(2):
        result = pdf_tool.run_search('Apple revenue', pdf_dir=pdfs, index_dir=idx)
        assert result.ok and result.hits
    assert calls['queries'] == [['Apple revenue']] * 2 and calls['documents'] == [] and len(loads) == 1
    monkeypatch.setattr(pdf_tool, '_INDEXES', {})
    assert pdf_tool.run_search('Apple revenue', pdf_dir=pdfs, index_dir=idx).ok and len(loads) == 2
    # A changed PDF makes the index stale: the search reports it instead of re-embedding.
    with open(pdfs / AAPL25, 'ab') as handle:
        handle.write(b'changed')
    stale = pdf_tool.run_search('Apple revenue', pdf_dir=pdfs, index_dir=idx)
    assert not stale.ok and 'pdf_tool --build' in stale.error and calls['documents'] == []


def test_build_command_names_the_dataset():
    from app.config import DATASETS
    assert pdf_tool.build_command(DATASETS['v1'].pdf_dir, DATASETS['v1'].index_dir) == 'python -m app.tools.pdf_tool --build'
    assert pdf_tool.build_command(DATASETS['v2'].pdf_dir, DATASETS['v2'].index_dir).endswith('--build --data v2')
    assert '--pdf-dir /p --index-dir /i' in pdf_tool.build_command(Path('/p'), Path('/i'))
