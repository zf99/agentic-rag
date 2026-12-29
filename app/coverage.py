"""What the data covers: fiscal years in the database and filings in the corpus.

The system prompt and both tool descriptions state these bounds, because a
model that does not know them answers out-of-range questions from memory.
They used to be written into the prompt text; with a second dataset they are
read from the data and turned into the same sentences here.

Spec: tests/test_coverage.py.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

COMPANIES = ("AAPL", "MSFT", "GOOGL")
FILING_NAME = re.compile(r"^(?P<company>AAPL|MSFT|GOOGL)_FY(?P<year>20\d\d)_10-K\.pdf$")
_NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                 "eleven", "twelve")


def _years_phrase(years: tuple[int, ...], prefix: str = "") -> str:
    """(2024, 2025) -> '2024 and 2025'; a longer consecutive run -> '2023 to 2026'; otherwise a list."""
    labels = [f"{prefix}{year}" for year in years]
    if len(years) >= 3 and list(years) == list(range(years[0], years[-1] + 1)):
        return f"{labels[0]} to {labels[-1]}"
    if len(labels) <= 2:
        return " and ".join(labels)
    return ", ".join(labels[:-1]) + " and " + labels[-1]


@dataclass(frozen=True)
class Coverage:
    sql_years: tuple[tuple[str, int, int], ...]      # (ticker, first, last fiscal year in income_statements)
    filings: tuple[tuple[str, tuple[int, ...]], ...]  # (ticker, fiscal years with a 10-K in the corpus)
    prices: tuple[str, str, tuple[str, ...]] | None = None   # (first day, last day, tickers) of prices_daily, if any

    # ---- facts ---------------------------------------------------------------
    @property
    def filing_years(self) -> tuple[int, ...]:
        """Every fiscal year for which at least one filing exists, ascending."""
        return tuple(sorted({year for _, years in self.filings for year in years}))

    @property
    def filing_count(self) -> int:
        return sum(len(years) for _, years in self.filings)

    def has_filing(self, company: str, fiscal_year: int) -> bool:
        return any(ticker == company and fiscal_year in years for ticker, years in self.filings)

    @property
    def sql_first(self) -> int:
        return min(first for _, first, _ in self.sql_years)

    @property
    def sql_last(self) -> int:
        return max(last for _, _, last in self.sql_years)

    # ---- sentences -----------------------------------------------------------
    def sql_years_phrase(self) -> str:
        """'2023-2025', with companies whose range differs named: '2019-2026 (GOOGL 2019-2025)'."""
        overall = (self.sql_first, self.sql_last)
        odd = [f"{ticker} {first}-{last}" for ticker, first, last in self.sql_years if (first, last) != overall]
        return f"{overall[0]}-{overall[1]}" + (f" ({', '.join(odd)})" if odd else "")

    def filings_phrase(self) -> str:
        """'the six 10-K filings (AAPL, MSFT, GOOGL; fiscal years 2024 and 2025)'."""
        count = self.filing_count
        word = _NUMBER_WORDS[count] if count < len(_NUMBER_WORDS) else str(count)
        groups: dict[tuple[int, ...], list[str]] = {}
        for ticker, years in self.filings:
            groups.setdefault(years, []).append(ticker)
        if len(groups) == 1:
            (years, tickers), = groups.items()
            inside = f"{', '.join(tickers)}; fiscal years {_years_phrase(years)}"
        else:
            inside = "; ".join(f"{' and '.join(tickers)}: fiscal years {_years_phrase(years)}"
                               for years, tickers in groups.items())
        return f"the {word} 10-K filings ({inside})"

    def filing_years_label(self) -> str:
        """'FY2024 and FY2025' or 'FY2023 to FY2026'."""
        return _years_phrase(self.filing_years, prefix="FY")

    def uncovered_example(self) -> str:
        """An example of a question the data cannot answer, for the prompt's refusal rule."""
        first_filing = self.filing_years[0]
        if self.sql_first == first_filing - 1:
            return f"FY{self.sql_first} narrative"
        if self.sql_first < first_filing:
            return f"narrative from before FY{first_filing}"
        return f"anything before FY{self.sql_first}"

    def comparatives_sentence(self) -> str:
        """Which earlier years the oldest filing's tables still show, and which filing is absent."""
        first = self.filing_years[0]
        return (f"so the FY{first} filing can supply FY{first - 1} and FY{first - 2} amounts; "
                f"the FY{first - 1} 10-K itself is not available.")

    def years_are_two(self) -> bool:
        return all(len(years) == 2 for _, years in self.filings)

    def prices_sentence(self) -> str:
        """What the database holds on share prices; empty when it holds none (the take-home data)."""
        if not self.prices:
            return ""
        first, last, tickers = self.prices
        return (f" It also holds daily closing share prices of {', '.join(tickers)} (SPY and QQQ are index funds) "
                f"from {first} to {last} and the dates of the three companies' quarterly earnings releases: prices "
                f"in USD per share, returns in percent, by calendar date. No price after {last} exists in the data.")


# The take-home's data. Kept as a constant so prompts and tests for v1 need no disk access.
V1 = Coverage(
    sql_years=tuple((ticker, 2023, 2025) for ticker in COMPANIES),
    filings=tuple((ticker, (2024, 2025)) for ticker in COMPANIES),
)


def filings_in(pdf_dir: Path) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """(ticker, years) for the PDFs named <TICKER>_FY<year>_10-K.pdf in pdf_dir, in COMPANIES order."""
    found: dict[str, set[int]] = {}
    for path in Path(pdf_dir).glob("*.pdf"):
        match = FILING_NAME.match(path.name)
        if match:
            found.setdefault(match.group("company"), set()).add(int(match.group("year")))
    return tuple((ticker, tuple(sorted(found[ticker]))) for ticker in COMPANIES if ticker in found)


def read_coverage(db_path: Path, pdf_dir: Path) -> Coverage:
    """Coverage of a dataset on disk: annual rows of income_statements and the PDF file names."""
    with closing(sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        rows = conn.execute(
            "SELECT company_ticker, MIN(fiscal_year), MAX(fiscal_year) FROM income_statements "
            "WHERE period_type = 'FY' GROUP BY company_ticker"
        ).fetchall()
        prices = None
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'prices_daily'").fetchone():
            first_day, last_day = conn.execute("SELECT MIN(date), MAX(date) FROM prices_daily").fetchone()
            listed = [ticker for (ticker,) in conn.execute("SELECT DISTINCT ticker FROM prices_daily")]
            ordered = [t for t in COMPANIES if t in listed] + sorted(t for t in listed if t not in COMPANIES)
            prices = (first_day, last_day, tuple(ordered))
    by_ticker = {ticker: (int(first), int(last)) for ticker, first, last in rows}
    filings = filings_in(pdf_dir)
    if not by_ticker or not filings:
        raise ValueError(f"no annual income statements in {db_path} or no filings in {pdf_dir}")
    return Coverage(
        sql_years=tuple((ticker, *by_ticker[ticker]) for ticker in COMPANIES if ticker in by_ticker),
        filings=filings,
        prices=prices,
    )
