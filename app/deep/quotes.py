"""Verbatim-quotation check against the pages of a filing.

The rule is the one of scripts/check_quotes.py (which imports from here): a
quotation counts when its words appear consecutively in the extracted text of
the filing, with whitespace, quote marks, dashes and letter case normalised,
and the page is the one on which the passage starts or ends. The text is the
chunk text of the filings index, so a passage copied from a search_filings
excerpt matches exactly. Used by the verify_quote tool (app/deep/tools.py) and
by the deterministic report checks (app/deep/checks.py). No model, no network.

QuoteIndex adds one reading to that rule (QUOTE_RULE_VERSION 2, DL-34): where
the extracted text breaks a compound word at a line end ("half-billion-" and
"user" on two lines), the word also counts as the filing prints it,
"half-billion-user". Without it, 32 of the 52 quotations that verify_quote
rejected as not verbatim in the stored runs were correct.
scripts/check_quotes.py keeps the rule of the take-home, so that the counts
it produced then can be reproduced.
"""
from __future__ import annotations

import json
import re
from bisect import bisect_right
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterator

MIN_WORDS = 5                    # shorter passages match too easily to prove anything
CLOSEST_MIN_WORDS = 4
QUOTE_RULE_VERSION = 2           # 2: a compound word broken at a line end also counts as one word (QuoteIndex)
Filing = tuple[str, int]
FilingWords = dict[Filing, list[tuple[list[str], list[int]]]]


def norm(text: str) -> str:
    for old, new in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-")):
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text).strip().lower()


def page_set(expression: str) -> set[int]:
    """'pp. 10–11 and p. 13' -> {10, 11, 13}; 'pp. 20, 24, 33' -> {20, 24, 33}."""
    pages: set[int] = set()
    for first, last in re.findall(r"(\d+)(?:\s?[–-]\s?(\d+))?", expression):
        pages.update(range(int(first), int(last or first) + 1))
    return pages


def chunk_words(chunks_file: Path) -> Iterator[tuple[Filing, list[str], list[int], list[int]]]:
    """Per chunk of the index: its filing, its words as the extracted text has them, the page of each
    word, and the positions of the words that end a line with a hyphen and go on in the next line."""
    for line in Path(chunks_file).read_text(encoding="utf-8").splitlines():
        chunk = json.loads(line)
        text = chunk["text"]
        marks = chunk.get("page_marks") or [[0, chunk["page_start"]]]
        offsets = [mark[0] for mark in marks]
        matches = list(re.finditer(r"\S+", text))
        printed = [match.group(0) for match in matches]
        pages = [marks[max(0, bisect_right(offsets, match.start()) - 1)][1] for match in matches]
        broken = [i for i, (match, after) in enumerate(zip(matches, matches[1:]))
                  if re.search(r"\w-$", match.group(0)) and re.match(r"\w", after.group(0))
                  and "\n" in text[match.end():after.start()]]
        yield (chunk["company"], chunk["fiscal_year"]), printed, pages, broken


def joined(printed: list[str], pages: list[int], broken: list[int]) -> tuple[list[str], list[int]]:
    """The same words with every compound that is broken at a line end as one word, on the page where it starts.

    The hyphen stays. In the 32 rejected quotations of the stored runs that this reading accepts,
    the line always broke at a hyphen the word already has ("cloud-" and "based"), never inside a
    word split by the typesetter, so a reading without the hyphen is not added.
    """
    marks, words, word_pages, i = set(broken), [], [], 0
    while i < len(printed):
        word, page = printed[i], pages[i]
        while i in marks and i + 1 < len(printed):
            i += 1
            word += printed[i]
        words.append(word)
        word_pages.append(page)
        i += 1
    return words, word_pages


def load_filings(chunks_file: Path) -> FilingWords:
    """Per filing, every chunk as (normalised words, page of each word): the reading of scripts/check_quotes.py."""
    filings: FilingWords = {}
    for filing, printed, pages, _ in chunk_words(chunks_file):
        filings.setdefault(filing, []).append(([norm(word) for word in printed], pages))
    return filings


def locate(filings: FilingWords, filing: Filing, quote: str) -> set[int]:
    """Pages on which the quotation starts or ends, in any chunk of the filing; empty when absent."""
    words = norm(quote).strip(".,;:").split()
    found: set[int] = set()
    if not words:
        return found
    for chunk_words, pages in filings.get(filing, []):
        for i in range(len(chunk_words) - len(words) + 1):
            window = chunk_words[i:i + len(words)]
            if (window[0].endswith(words[0]) and window[-1].startswith(words[-1])
                    and window[1:-1] == words[1:-1]):
                found.update((pages[i], pages[i + len(words) - 1]))
    return found


def split_quote(quote: str) -> list[str]:
    """The parts of a quotation between ellipses and bracketed insertions that are long enough to check."""
    parts = [part.strip().strip('"“”') for part in re.split(r"\.\.\.|…|\[[^\]]*\]", quote)]
    return [part for part in parts if len(part.split()) >= MIN_WORDS]


@dataclass
class QuoteCheck:
    verified: bool
    status: str                              # verified | other_page | not_verbatim | too_short | no_filing
    company: str
    fiscal_year: int
    page: int
    pages_found: list[int] = field(default_factory=list)
    message: str = ""
    closest: str | None = None               # longest run of the quotation's words found on the cited page

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class QuoteIndex:
    """The filings of one dataset, loaded once from the index's chunks.jsonl."""

    def __init__(self, chunks_file: Path):
        self.chunks_file = Path(chunks_file)
        self.filings: FilingWords = {}
        self.printed: dict[Filing, list[list[str]]] = {}     # the same words before normalisation, for the hint
        for filing, printed, pages, broken in chunk_words(self.chunks_file):
            self._add(filing, printed, pages)
            if broken:                                       # a second reading of the chunk, words joined
                self._add(filing, *joined(printed, pages, broken))

    def _add(self, filing: Filing, printed: list[str], pages: list[int]) -> None:
        self.filings.setdefault(filing, []).append(([norm(word) for word in printed], pages))
        self.printed.setdefault(filing, []).append(printed)

    def has(self, company: str, fiscal_year: int) -> bool:
        return (company, fiscal_year) in self.filings

    def _closest(self, filing: Filing, page: int, part: str) -> str | None:
        """The longest run of the quotation's words on the cited page, in the filing's own letters.

        The reader is told to quote this run when it still says what is needed, so it
        must not be the normalised text: a hint in lower case was copied into two
        reports as "gemini" (DL-34).
        """
        wanted = norm(part).split()
        best: list[str] = []
        for (words, pages), printed in zip(self.filings.get(filing, []), self.printed.get(filing, [])):
            on_page = [i for i, p in enumerate(pages) if p == page]
            if not on_page:
                continue
            match = SequenceMatcher(None, [words[i] for i in on_page], wanted, autojunk=False).find_longest_match()
            if match.size > len(best):
                best = [printed[i] for i in on_page[match.a:match.a + match.size]]
        return " ".join(best) if len(best) >= CLOSEST_MIN_WORDS else None

    def verify(self, company: str, fiscal_year: int, page: int, quote: str) -> QuoteCheck:
        filing = (company, fiscal_year)
        check = QuoteCheck(False, "not_verbatim", company, fiscal_year, page)
        if filing not in self.filings:
            check.status = "no_filing"
            held = ", ".join(f"{c} FY{y}" for c, y in sorted(self.filings))
            check.message = f"there is no {company} FY{fiscal_year} 10-K in the corpus; filings held: {held}"
            return check
        parts = split_quote(quote)
        if not parts:
            check.status = "too_short"
            check.message = f"give at least {MIN_WORDS} consecutive words of the filing; shorter passages cannot be verified"
            return check
        located = [locate(self.filings, filing, part) for part in parts]
        check.pages_found = sorted(set().union(*located))
        if all(located) and all(page in pages for pages in located):
            check.verified, check.status = True, "verified"
            check.message = f"verbatim on page {page} of the {company} FY{fiscal_year} 10-K"
        elif all(located):
            check.status = "other_page"
            check.message = (f"the passage is verbatim in the {company} FY{fiscal_year} 10-K on page(s) "
                             f"{', '.join(map(str, check.pages_found))}, not on page {page}; cite that page")
        else:
            missing = next(part for part, pages in zip(parts, located) if not pages)
            check.closest = self._closest(filing, page, missing)
            check.message = (f"not verbatim in the {company} FY{fiscal_year} 10-K: copy the passage exactly from a "
                             f"search_filings excerpt, without changing a word"
                             + (f"; the longest run found on page {page} is: \"{check.closest}\"" if check.closest else ""))
        return check
