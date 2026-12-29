"""Check the quotations in evaluation answers against the filings index.

For every double-quoted passage of five or more words in an answer, look the
passage up in the chunks of the filings cited in the same paragraph, with
whitespace and quote marks normalised, and compare the page it sits on with the
pages that paragraph cites. A short citation such as "(p. 5)" inherits the
filing of the nearest full citation ("AAPL FY2025 10-K, p. 24"). The rule is
per paragraph because answers cite both after a quotation and once at the head
of a paragraph.

Per results file it reports how many quotations are verbatim on a cited page,
verbatim on another page, not verbatim in the cited filing (reworded or
invented), and how many have no citation in their paragraph.

Usage, from the project root (no network, needs data/index/chunks.jsonl):
    python scripts/check_quotes.py eval/dev_results.json [more results files]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import DEFAULT_INDEX_DIR  # noqa: E402
from app.deep.quotes import MIN_WORDS, load_filings, locate, norm, page_set  # noqa: E402,F401

PAGES = r"pp?\.\s*\d+(?:\s?[–-]\s?\d+)?(?:(?:,\s*|\s+and\s+)(?:pp?\.\s*)?\d+(?:\s?[–-]\s?\d+)?)*"
TICKERS = {"aapl": "AAPL", "apple": "AAPL", "msft": "MSFT", "microsoft": "MSFT",
           "googl": "GOOGL", "alphabet": "GOOGL", "google": "GOOGL"}
# "AAPL FY2025 10-K, p. 24", "MSFT FY2025 10-K, Item 1, p. 5", "Microsoft (FY2025 10-K, MD&A, p. 38)"
FULL = re.compile(r"(AAPL|MSFT|GOOGL|Apple|Microsoft|Alphabet|Google)(?:['’]s)?\s*\(?\s*FY(20\d\d) 10-K,?\s+"
                  r"(?:(?:Item [0-9]+[A-C]?|MD&A),?\s+)?(" + PAGES + ")")
SHORT = re.compile(r"\((" + PAGES + r")(?=[);])")
Filing = tuple[str, int]



def citations(paragraph: str, inherited: Filing | None) -> list[tuple[int, Filing, set[int]]]:
    """(offset, filing, pages) of every citation in a paragraph, in order."""
    full = [(m.start(), (TICKERS[m.group(1).lower()], int(m.group(2))), page_set(m.group(3)))
            for m in FULL.finditer(paragraph)]
    out = list(full)
    for match in SHORT.finditer(paragraph):
        before = [c for c in full if c[0] < match.start()]
        filing = before[-1][1] if before else (full[0][1] if full else inherited)
        if filing is not None:
            out.append((match.start(), filing, page_set(match.group(1))))
    return sorted(out, key=lambda c: c[0])


def check_answer(answer: str, filings) -> tuple[dict[str, int], list[tuple]]:
    counts = {"right_page": 0, "other_page": 0, "not_verbatim": 0, "uncited": 0}
    problems: list[tuple] = []
    inherited: Filing | None = None
    for paragraph in re.split(r"\n\s*\n", answer):
        cites = citations(paragraph, inherited)
        named = [(TICKERS[m.group(1).lower()], int(m.group(2))) for m in FULL.finditer(paragraph)]
        if named:
            inherited = named[-1]            # later paragraphs may cite this filing as "(p. N)"
        marks = [m.start() for m in re.finditer(r'["“”]', paragraph)]
        for i in range(0, len(marks) - 1, 2):
            start, end = marks[i], marks[i + 1]
            for part in re.split(r"\.\.\.|…|\[[^\]]*\]", paragraph[start + 1:end]):
                part = part.strip()
                if len(part.split()) < MIN_WORDS:
                    continue
                if not cites:
                    counts["uncited"] += 1
                    continue
                cited: dict[Filing, set[int]] = {}
                for _, filing, pages in cites:
                    cited.setdefault(filing, set()).update(pages)
                located = {filing: locate(filings, filing, part) for filing in cited}
                if any(located[filing] & pages for filing, pages in cited.items()):
                    counts["right_page"] += 1
                elif any(located.values()):
                    counts["other_page"] += 1
                    problems.append(("other page", {f: sorted(pg) for f, pg in cited.items()},
                                     sorted(set().union(*located.values())), part[:70]))
                else:
                    counts["not_verbatim"] += 1
                    problems.append(("not verbatim", {f: sorted(pg) for f, pg in cited.items()}, part[:70]))
    return counts, problems


def main(paths: list[str]) -> int:
    if not paths:
        print(__doc__)
        return 1
    filings = load_filings(DEFAULT_INDEX_DIR / "chunks.jsonl")
    for path in paths:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
        total = {"right_page": 0, "other_page": 0, "not_verbatim": 0, "uncited": 0}
        problems = []
        runs = 0
        for question in report["questions"]:
            for run in question["runs"]:
                runs += 1
                counts, found = check_answer(run["answer"], filings)
                for key, value in counts.items():
                    total[key] += value
                problems += [(question["id"], run["run"]) + item for item in found]
        cited = total["right_page"] + total["other_page"] + total["not_verbatim"]
        print(f"{Path(path).name}: {runs} runs, {cited} cited quotations: {total['right_page']} verbatim on a cited page, "
              f"{total['other_page']} on another page, {total['not_verbatim']} not verbatim; "
              f"{total['uncited']} more with no citation in their paragraph")
        for problem in problems:
            print("   ", problem)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
