"""Read single pages of the 10-K PDFs as table rows, to check database values against what a filing prints.

Used by build_sqlite_v2.py (to fill the verified_values table) and by
tests/test_data_v2.py. Only the pages that are asked for are opened; nothing
here extracts a whole filing.

The text layer of these PDFs puts a row's label on one line and each of its
numbers on a line of its own, so a "row" is a label line followed by number
lines:

    Total net sales            ->  ("Total net sales", ["383,285", "394,328", "365,817"])
    383,285
    394,328
    365,817
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pymupdf

# A line made only of digits, separators, brackets, currency and percent signs, or dashes.
NUMBER_LINE = re.compile(r"[\(\)\d,.\s%$—–-]+")
# "(44,477 )" is how the Microsoft filings print a negative amount: tolerate the inner space.
NUMBER_TOKEN = re.compile(r"\(\s*\d[\d,]*(?:\.\d+)?\s*\)|\d[\d,]*(?:\.\d+)?|—")
FOOTNOTE_MARK = re.compile(r"\s*\((?:\d|[a-z])\)$")       # "EMEA (1)", "United States (a)"


@lru_cache(maxsize=256)
def page_text(pdf_path: str, page: int) -> str:
    """Text of one 1-based page."""
    with pymupdf.open(pdf_path) as doc:
        if not 1 <= page <= doc.page_count:
            raise ValueError(f"{Path(pdf_path).name} has {doc.page_count} pages, page {page} was asked for")
        return doc.load_page(page - 1).get_text("text")


def page_count(pdf_path: Path) -> int:
    with pymupdf.open(pdf_path) as doc:
        return doc.page_count


def normalise(text: str) -> str:
    """Collapse all whitespace (including non-breaking spaces) to single spaces."""
    return " ".join(text.replace("\xa0", " ").split())


def page_rows(text: str) -> list[tuple[str, list[str]]]:
    """(label, number tokens) for every text line of a page, in reading order.

    Number lines are attached to the nearest text line above them. Tokens keep
    the printed form except that spaces inside brackets are dropped:
    "(44,477 )" -> "(44,477)". Lines holding only "$", ")" or "%" are skipped.
    """
    rows: list[tuple[str, list[str]]] = []
    label: str | None = None
    numbers: list[str] = []
    for raw in text.splitlines():
        line = normalise(raw)
        if not line:
            continue
        if NUMBER_LINE.fullmatch(line):
            if label is not None:
                numbers.extend(token.replace(" ", "") for token in NUMBER_TOKEN.findall(line))
            continue
        if label is not None:
            rows.append((label, numbers))
        label, numbers = line, []
    if label is not None:
        rows.append((label, numbers))
    return rows


def label_matches(line: str, label: str) -> bool:
    """True when a printed line is the wanted label.

    A footnote mark after the label is ignored ("EMEA (1)"). A label ending in
    "*" matches by prefix, for lines that carry amounts or note references of
    their own ("Accounts receivable, net of allowance for doubtful accounts of
    $650 and $633").
    """
    if label.endswith("*"):
        return line.startswith(label[:-1])
    return line == label or FOOTNOTE_MARK.sub("", line) == label


def rows_labelled(text: str, label: str, min_values: int = 1) -> list[list[str]]:
    """Number tokens of every row on the page whose label matches and that has at least min_values numbers."""
    return [numbers for line, numbers in page_rows(text) if label_matches(line, label) and len(numbers) >= min_values]


def parse_number(token: str) -> float:
    """'383,285' -> 383285.0, '(10,959)' -> -10959.0, '6.16' -> 6.16, '—' -> 0.0."""
    if token in ("—", "–", "-"):
        return 0.0
    negative = token.startswith("(")
    value = float(token.strip("()").replace(",", ""))
    return -value if negative else value


def format_millions(value: int) -> str:
    """Raw USD as a filing prints it, in millions: 383285000000 -> '383,285', -127000000 -> '(127)'."""
    if value % 1_000_000:
        raise ValueError(f"{value} is not a whole number of millions")
    millions = abs(value) // 1_000_000
    return f"({millions:,})" if value < 0 else f"{millions:,}"


def numbers_after_label(text: str, label: str, window: int = 12) -> list[str]:
    """Number tokens printed within `window` lines after each line that reads `label`.

    Covers both table layouts in the corpus: a row whose numbers follow its
    label directly, and Microsoft's segment note from fiscal 2025, where the
    segment name is a heading and its "Revenue" row follows.
    """
    lines = [normalise(raw) for raw in text.splitlines()]
    lines = [line for line in lines if line]
    found: list[str] = []
    for index, line in enumerate(lines):
        if label_matches(line, label):
            for following in lines[index + 1:index + 1 + window]:
                if NUMBER_LINE.fullmatch(following):
                    found.extend(token.replace(" ", "") for token in NUMBER_TOKEN.findall(following))
    return found


def nested_row(text: str, heading: str, row: str, window: int = 14) -> list[str]:
    """Number tokens of the first line reading `row` that follows a line reading `heading`.

    For tables that print a segment name as a heading with rows under it:

        Intelligent Cloud
        Revenue             106,265   87,464   72,944
        Cost of revenue     ...
    """
    lines = [normalise(raw) for raw in text.splitlines()]
    lines = [line for line in lines if line]
    for index, line in enumerate(lines):
        if not label_matches(line, heading):
            continue
        for offset, following in enumerate(lines[index + 1:index + 1 + window], start=index + 1):
            if label_matches(following, row):
                tokens: list[str] = []
                for value_line in lines[offset + 1:]:
                    if not NUMBER_LINE.fullmatch(value_line):
                        break
                    tokens.extend(token.replace(" ", "") for token in NUMBER_TOKEN.findall(value_line))
                return tokens
    return []


def tail_lines(text: str, count: int = 8) -> str:
    """The last `count` non-empty lines of a page: where a table that continues overleaf leaves its heading."""
    lines = [line for line in text.splitlines() if line.strip()]
    return "\n".join(lines[-count:])
