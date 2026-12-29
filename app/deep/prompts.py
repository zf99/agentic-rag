"""Prompts of the Deep Agent: the lead analyst and its three subagents.

Each prompt is built from the data in scope (companies, fiscal years in the
database, filings in the corpus, whether cash-flow data and share prices
exist), so the same code writes a report on the take-home data (v1) and on the
extended data (v2). A part of a prompt that depends on data a database lacks is
left out, so the v1 prompts do not change when v2 gains a table.

What the prompts fix, and why:
- who may do what: the lead has no data tools and learns facts only from
  subagent replies and notes files; the analyst has SQL only; the reader has
  one filing; the checker has SQL, the quotation check and a compact view of
  the evidence;
- how each agent keeps its context small: independent work goes out in one
  turn, a reader sees search excerpts once, nobody opens the evidence log;
- the evidence format: `[E###]` after every figure, `"..." (TICKER FYyyyy
  10-K, p. N) [E###]` after every quotation, so that app/deep/checks.py can
  re-derive each of them without a model;
- rounding in SQL: a reported figure is literally a value in a result row;
- the report's sections and table layouts, so that reports of different runs
  and datasets can be compared cell by cell.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from app.coverage import Coverage
from app.deep import market as market_data
from app.deep.market import Market

COMPANY_NAMES = {"AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Alphabet"}
REPORT_PATH = "/report.md"
NOTES_DIR = "/notes"


@dataclass(frozen=True)
class Scope:
    """What one report run covers."""

    companies: tuple[str, ...]
    coverage: Coverage
    dataset: str
    as_of: str                              # date of the run, YYYY-MM-DD
    has_cash_flows: bool = False
    segment_years: tuple[tuple[str, int, int], ...] = ()        # (ticker, first, last) in segment_revenue
    region_years: tuple[tuple[str, int, int], ...] = ()         # the same for geographic_revenue
    prior_basis_years: tuple[tuple[str, int, int], ...] = ()    # segment_revenue_prior_basis, if the database has it
    unprinted_years: tuple[tuple[str, int, int], ...] = ()      # (statement table, first, last) that no filing prints
    latest_period_end: tuple[tuple[str, str], ...] = ()         # (ticker, period_end of its latest fiscal year)
    market: Market | None = None                                # share prices and earnings-release days, if in the data

    def sql_years(self, company: str) -> tuple[int, int]:
        return next((first, last) for ticker, first, last in self.coverage.sql_years if ticker == company)

    @staticmethod
    def _range(rows: tuple[tuple[str, int, int], ...], company: str) -> tuple[int, int] | None:
        return next(((first, last) for ticker, first, last in rows if ticker == company), None)

    @property
    def first_year(self) -> int:
        return min(self.sql_years(company)[0] for company in self.companies)

    @property
    def last_year(self) -> int:
        return max(self.sql_years(company)[1] for company in self.companies)

    @property
    def history(self) -> bool:
        """Some company has more than three fiscal years of segment revenue: the report shows the history."""
        ranges = [self._range(self.segment_years, company) for company in self.companies]
        return any(found and found[1] - found[0] >= 3 for found in ranges)

    @property
    def long_run(self) -> bool:
        """Five or more fiscal years of statements: the comparison also shows the change since the first year."""
        return self.last_year - self.first_year >= 4

    def prior_basis(self, company: str) -> tuple[int, int] | None:
        return self._range(self.prior_basis_years, company)

    @property
    def behind(self) -> list[tuple[str, int]]:
        """Companies whose latest fiscal year in the data is earlier than another company's."""
        return [(company, self.sql_years(company)[1]) for company in self.companies
                if self.sql_years(company)[1] < self.last_year]

    def filing_years(self, company: str) -> tuple[int, ...]:
        return next((years for ticker, years in self.coverage.filings if ticker == company), ())

    @property
    def filings(self) -> list[tuple[str, int]]:
        return [(company, year) for company in self.companies for year in self.filing_years(company)]

    def company_label(self, company: str) -> str:
        return f"{COMPANY_NAMES.get(company, company)} ({company})"

    @property
    def multi(self) -> bool:
        """More than one company: the report has a cross-company comparison."""
        return len(self.companies) > 1

    def data_lines(self) -> str:
        lines = []
        for company in self.companies:
            first, last = self.sql_years(company)
            years = ", ".join(f"FY{year}" for year in self.filing_years(company)) or "none"
            lines.append(f"- {self.company_label(company)}: financial statements FY{first} to FY{last}; "
                         f"{self._breakdown_clause(company)}10-K filings available: {years}.")
        for company, last in self.behind:
            end = dict(self.latest_period_end).get(company, "")
            lines.append(f"- {self.company_label(company)} is one fiscal year behind: its latest fiscal year in the "
                         f"data is FY{last}{f' (ended {end})' if end else ''} and its FY{last + 1} annual report is "
                         f"not in the data. Compare each company's own latest fiscal year and say that they differ.")
        if self.unprinted_years:
            parts = "; ".join(f"{table.replace('_', ' ')} FY{first} to FY{last}" for table, first, last in self.unprinted_years)
            lines.append(f"- Figures of the earliest years come from the companies' XBRL data and are not printed in "
                         f"any filing of the corpus: {parts}.")
        if self.market:
            funds = " and ".join(f"{ticker} (an index fund on the {market_data.BENCHMARK_NAMES[ticker]})"
                                 for ticker in market_data.BENCHMARKS if ticker in self.market.tickers)
            lines.append(f"- Share prices: daily closes of {', '.join(self.companies)} and of {funds}, from "
                         f"{self.market.first_date} to {self.market.cutoff}, the price cutoff. They come from one "
                         f"source ({self.market.source}) that was not checked against a second.")
            lines.append(f"- Earnings releases: the dates of each company's quarterly earnings releases since "
                         f"{self.market.releases_from} (SEC 8-K filings, Item 2.02) and the stock's return on the first "
                         f"trading day after each: about four days a year per company, which can be described and "
                         f"cannot explain or predict anything.")
        return "\n".join(lines)

    def _breakdown_clause(self, company: str) -> str:
        """Years of segment and regional revenue, said only when they differ from the statement years."""
        statements = self.sql_years(company)
        segments, regions = self._range(self.segment_years, company), self._range(self.region_years, company)
        prior = self.prior_basis(company)
        if not prior and segments in (None, statements) and regions in (None, statements):
            return ""
        span = lambda found: f"FY{found[0]} to FY{found[1]}" if found else "none"      # noqa: E731
        if prior:
            return (f"revenue by segment {span(segments)} on the current segment composition, and FY{prior[0]} to "
                    f"FY{prior[1]} on the composition before August 2024 (a separate table, not comparable); "
                    f"revenue by region {span(regions)}; ")
        if segments == regions:
            return f"revenue by segment and by region {span(segments)}; "
        return f"revenue by segment {span(segments)}; revenue by region {span(regions)}; "


def read_scope(companies: tuple[str, ...], coverage: Coverage, dataset: str, as_of: str, db_path: Path,
               market: bool = True) -> Scope:
    """The scope of a run, read from the database. `market=False` leaves the share prices out even when the
    database has them: the configuration of the reports written before the prices were added."""
    def ranges(connection: sqlite3.Connection, table: str) -> tuple[tuple[str, int, int], ...]:
        return tuple(connection.execute(
            f"SELECT company_ticker, MIN(fiscal_year), MAX(fiscal_year) FROM {table} GROUP BY 1 ORDER BY 1"))

    with closing(sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')")}
        unprinted = tuple(connection.execute(
            "SELECT table_name, MIN(fiscal_year), MAX(fiscal_year) FROM value_provenance "
            "WHERE pdf_check = 'xbrl-only' GROUP BY 1 ORDER BY 1")) if "value_provenance" in tables else ()
        return Scope(
            companies=companies, coverage=coverage, dataset=dataset, as_of=as_of,
            has_cash_flows="cash_flows" in tables,
            segment_years=ranges(connection, "segment_revenue"), region_years=ranges(connection, "geographic_revenue"),
            prior_basis_years=(ranges(connection, "segment_revenue_prior_basis")
                               if "segment_revenue_prior_basis" in tables else ()),
            unprinted_years=unprinted,
            latest_period_end=tuple(connection.execute(
                "SELECT company_ticker, MAX(period_end) FROM income_statements GROUP BY 1 ORDER BY 1")),
            market=market_data.read_market(db_path) if market else None)


def scope_of_run(run_dir: Path) -> tuple[Scope, "Settings", dict]:      # noqa: F821 (Settings: app.config, imported late)
    """(scope, settings, run.json) of a finished run: the scope its prompts were built from.

    A run made before the share prices were added has no "share_prices" entry
    in run.json and gets a scope without them, whatever the database holds
    today, so that it is checked against the tables it was asked for.
    """
    import json

    from app.agent import coverage_of
    from app.config import load_settings

    run = json.loads((Path(run_dir) / "run.json").read_text(encoding="utf-8"))
    settings = load_settings(run["dataset"])
    scope = read_scope(tuple(run["companies"]), coverage_of(settings), run["dataset"],
                       str(run.get("started_at", ""))[:10], settings.db_path, market=bool(run.get("share_prices")))
    return scope, settings, run


# ---- shared pieces ------------------------------------------------------------

ROUNDING = ("money in USD billions with one decimal (ROUND(x / 1e9, 1)), percentages with one decimal, "
            "ratios with two decimals, per-share amounts with two decimals")

CASH_FLOW_TABLE = """

Table "Cash flow and capital expenditure" (every fiscal year in the database, oldest first):
| Fiscal year | Operating cash flow (USD bn) | Capital expenditures (USD bn) | Free cash flow (USD bn) | CapEx as % of revenue | FCF margin (%) | Share repurchases (USD bn) | Dividends paid (USD bn) | Evidence |"""


def definitions(scope: Scope) -> str:
    """One formula per derived column, so that every run and the independent check compute the same thing."""
    lines = [
        "- Growth (%) = 100 x (this year - the year before) / the year before; n/a for the first fiscal year in the database.",
        "- Gross margin = gross_profit / revenue. Where gross_profit is NULL (Alphabet does not report it), use "
        "(revenue - cost_of_revenue) / revenue and say so under the table.",
        "- Operating margin = operating_income / revenue. Net margin = net_income / revenue. "
        "R&D as % of revenue = research_and_development / revenue.",
        "- Current ratio = total_current_assets / total_current_liabilities. Debt to equity = total_debt / stockholders_equity.",
        "- Share of revenue = the segment's or region's revenue / the company's revenue of that fiscal year. "
        "Revenue increase = revenue - revenue of the year before.",
    ]
    if scope.has_cash_flows:
        lines.append("- Free cash flow = operating_cash_flow - capital_expenditures (the view free_cash_flow). "
                     "CapEx as % of revenue = capital_expenditures / revenue. FCF margin = free cash flow / revenue.")
    if scope.long_run:
        lines.append("- A multiple (x) = the value of the latest fiscal year / the value of the first fiscal year.")
    return "Definitions (use exactly these):\n" + "\n".join(lines)


FIXED_LAYOUT = ("The column headers of these tables are fixed: copy them exactly, in this order, and do not add, "
                "drop or rename columns (FY<previous> and FY<latest> become the actual years). A figure that has no "
                "column belongs in a sentence under the table.")


HISTORY_TABLES = """

Table "Segment revenue history" (USD bn; one row per segment, one column per fiscal year the database has segment revenue for, oldest first):
| Segment | FY<year> | ... | Evidence |

Table "Regional revenue history" (same layout; one row per region):
| Region | FY<year> | ... | Evidence |"""


def prior_basis_rule(scope: Scope) -> str:
    """What the analyst must know about a company whose segments were redefined (Microsoft in the v2 data)."""
    rules = []
    for company in scope.companies:
        prior = scope.prior_basis(company)
        if prior:
            rules.append(f"""

{COMPANY_NAMES.get(company, company)} only. It changed what its segments contain in August 2024. The table segment_revenue holds the current composition; segment_revenue_prior_basis holds the composition before the change, FY{prior[0]} to FY{prior[1]}. The segment names are identical and the contents are not: never put figures of the two tables into one row, one trend or one growth rate. Build "Revenue by segment" and "Segment revenue history" from segment_revenue only. Then add one more table from segment_revenue_prior_basis, and write under it that it is not comparable with the other segment tables:
Table "Segment revenue before the August 2024 change" (USD bn; one row per segment, one column per fiscal year in segment_revenue_prior_basis):
| Segment | FY<year> | ... | Evidence |""")
    return "".join(rules)


def company_tables(scope: Scope) -> str:
    cash = CASH_FLOW_TABLE if scope.has_cash_flows else ""
    cash += (HISTORY_TABLES if scope.history else "") + prior_basis_rule(scope)
    return f"""{FIXED_LAYOUT}

Table "Revenue and growth" (every fiscal year in the database, oldest first):
| Fiscal year | Revenue (USD bn) | Revenue growth (%) | Operating income (USD bn) | Net income (USD bn) | Net income growth (%) | Diluted EPS (USD) | Evidence |

Table "Revenue by segment" (the latest fiscal year against the year before; one row per segment as named in the database):
| Segment | FY<previous> (USD bn) | FY<latest> (USD bn) | Growth (%) | Share of FY<latest> revenue (%) | Evidence |

Table "Revenue by region" (same layout, one row per region as named in the database):
| Region | FY<previous> (USD bn) | FY<latest> (USD bn) | Growth (%) | Share of FY<latest> revenue (%) | Evidence |

Table "Profitability" (every fiscal year in the database, oldest first):
| Fiscal year | Gross margin (%) | Operating margin (%) | Net margin (%) | R&D as % of revenue | Evidence |

Table "Balance sheet" (every fiscal year in the database, oldest first):
| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn) | Total liabilities (USD bn) | Stockholders' equity (USD bn) | Total debt (USD bn) | Current ratio | Debt to equity | Evidence |{cash}"""


def comparison_table(scope: Scope) -> str:
    header = "| Metric | " + " | ".join(scope.companies) + " | Evidence |"
    rows = ["Latest fiscal year", "Fiscal year end", "Revenue (USD bn)", "Revenue growth (%)",
            "Revenue increase (USD bn)", "Net income (USD bn)", "Gross margin (%)", "Operating margin (%)",
            "Net margin (%)", "R&D as % of revenue", "Current ratio", "Debt to equity"]
    if scope.has_cash_flows:
        rows += ["Capital expenditures (USD bn)", "CapEx as % of revenue", "Free cash flow (USD bn)", "FCF margin (%)"]
    table = ("Table \"Cross-company comparison\" (each company's latest fiscal year; one column per company and one "
             "row per metric, with exactly these row names in this order):\n" + header + "\n"
             + "\n".join(f"| {row} | ... |" for row in rows)
             + '\n"Fiscal year end" is period_end of that fiscal year, written as a date: YYYY-MM-DD.')
    if scope.long_run:
        table += "\n\n" + change_table(scope)
    return table


def change_rows(scope: Scope) -> list[str]:
    first = f"FY{scope.first_year}"
    rows = [f"Revenue, {first} (USD bn)", "Revenue, latest fiscal year (USD bn)", "Revenue multiple (x)",
            "Net income multiple (x)"]
    if scope.has_cash_flows:
        rows += [f"Capital expenditures, {first} (USD bn)", "Capital expenditures, latest fiscal year (USD bn)",
                 "CapEx multiple (x)", f"CapEx as % of revenue, {first}", "CapEx as % of revenue, latest fiscal year",
                 f"Free cash flow, {first} (USD bn)", "Free cash flow, latest fiscal year (USD bn)"]
    return rows


def change_table(scope: Scope) -> str:
    header = "| Metric | " + " | ".join(scope.companies) + " | Evidence |"
    return (f"Table \"Change since FY{scope.first_year}\" (FY{scope.first_year} against each company's latest fiscal "
            "year; a multiple is the latest value divided by the first, two decimals; exactly these row names in "
            "this order):\n" + header + "\n" + "\n".join(f"| {row} | ... |" for row in change_rows(scope)))


def market_tables(scope: Scope) -> str:
    """The two tables on share prices, with the definition of every column."""
    market = scope.market
    years = " | ".join(market.year_label(year) for year in market.years)
    partial = (f' The column "{market.year_label(market.partial_year)}" is the return from the end of '
               f"{market.partial_year - 1} to the price cutoff, not a full year." if market.partial_year else "")
    return f"""Table "{market_data.RETURNS_TABLE}" (%; calendar years, not fiscal years; one row per ticker, in this order: {", ".join(market.tickers_for(scope.companies))}):
| Ticker | {years} | Evidence |
The figures are total_return_pct of the view annual_returns: the return with dividends reinvested.{partial}

Table "{market_data.MOVES_TABLE}" (one row per company, in this order: {", ".join(scope.companies)}; the regular quarterly releases since {market.releases_from}, which are the rows with is_regular_release = 1 in the view earnings_reactions):
| Ticker | {" | ".join(market_data.MOVE_COLUMNS)} | Evidence |
A move is stock_return_pct: the stock's return in percent on the first trading day after the release was filed. Releases = COUNT(*). Days up = the number of moves above zero; days down = the number below zero. Mean absolute move = AVG(ABS(stock_return_pct)). Largest rise = MAX(stock_return_pct). Largest fall = MIN(stock_return_pct), a negative number. Mean absolute move on all trading days = AVG(ABS(r)) over every trading day of that ticker in prices_daily, where r = 100 x (adj_close / adj_close of the trading day before - 1); compute r with LAG in a WITH clause."""


MARKET_TASK = "Market task: share prices and earnings releases."


# ---- the lead -------------------------------------------------------------------

def report_format(scope: Scope) -> str:
    names = ", ".join(scope.company_label(c) for c in scope.companies)
    cash_section = ("\n### Cash flow and capital expenditure\nOne or two sentences, then the table "
                    "\"Cash flow and capital expenditure\" from the analyst." if scope.has_cash_flows else "")
    history = (' and, where the analyst supplied them, "Segment revenue history", "Regional revenue history" and '
               '"Segment revenue before the August 2024 change" (with the sentence that it is not comparable)'
               if scope.history else "")
    filings_per_company = max(len(scope.filing_years(c)) for c in scope.companies)
    bullets = "Four to six" if filings_per_company <= 2 else "Six to eight"
    spread = "" if filings_per_company <= 2 else " Use every filing year at least once, so the bullets show how the wording moved."
    company_block = f"""### Growth and mix
Two or three sentences on what the figures show, then the analyst's tables "Revenue and growth", "Revenue by segment" and "Revenue by region"{history}.
### Profitability
One or two sentences, then the table "Profitability".
### Balance sheet
One or two sentences, then the table "Balance sheet".{cash_section}
### Management on AI and investment
{bullets} bullets from the filing readers on strategy, AI, and capital expenditure or other investment. Each bullet: what management says, in your words, then a verified quotation with filing, page and evidence id.{spread}
### Year-over-year changes
What changed between the fiscal years: the main figures that moved (with ids), what the filing says drove each segment, and what the latest filing says differently from the earlier one (with quotations from both where the readers supplied them)."""
    sections = "\n\n".join(f"## {scope.company_label(c)}\n{company_block}" for c in scope.companies)
    change = f' and "Change since FY{scope.first_year}"' if scope.long_run else ""
    invests = ", largest capital expenditure in dollars and as a share of revenue" if scope.has_cash_flows else ""
    comparison = (f"""
## Cross-company comparison
The analyst's table "Cross-company comparison"{change}, then three to five sentences on what it shows (largest, fastest-growing, largest increase in revenue, most profitable{invests}), each figure with its id.
""" if scope.multi else "")
    early = (" figures of the earliest years that no filing of the corpus prints (see Data in scope),"
             if scope.unprinted_years else "")
    prices = (f"""
## Share prices and earnings releases
The analyst's tables "{market_data.RETURNS_TABLE}" and "{market_data.MOVES_TABLE}", then three or four sentences on what they show, each figure with its id. Say that the returns are by calendar year, not fiscal year, and include reinvested dividends; that the prices end on {scope.market.cutoff}; and that the release days are a small sample, about four a year per company. Describe only: give no reason for a move, tie no move to a result a company reported, and state no expectation.
""" if scope.market else "")
    no_prices = ("share prices that come from one source, were not checked against a second and are used for "
                 "description only, no valuation measure" if scope.market else "no share prices or valuation")
    price_cutoff = (f" Give the price cutoff ({scope.market.cutoff}) and the sources of the share prices and of the "
                    f"release dates." if scope.market else "")
    behind = "".join(f" {COMPANY_NAMES.get(company, company)}'s latest year being FY{last}," for company, last in scope.behind)
    return f"""# Equity research report: {names}

> Prepared on {scope.as_of} from local data only (dataset {scope.dataset}). <one sentence: which fiscal years and which filings were used.> This report gives no rating, no price target and no forecast.

## Summary
Five to eight bullets with the main findings{" across the companies" if scope.multi else ""}, each with figures and evidence ids.

{sections}
{comparison}{prices}
## Risks and limitations
- Risks the companies state themselves (Item 1A), two or three per company, each with a verified quotation.
- Limits of this report: the data range, any company or year that is missing,{behind}{early} changes in segment definitions that limit comparison across years, figures as reported and not adjusted, {no_prices}, and that a few data points do not establish causes.

## Data cutoff and sources
Per company: the latest fiscal year and the filings used. State that nothing after these periods is known to this report.{price_cutoff} Name the evidence log (evidence.jsonl) as the source of every id."""


def lead_prompt(scope: Scope) -> str:
    names = ", ".join(scope.company_label(c) for c in scope.companies)
    filings = ", ".join(f"{company} FY{year}" for company, year in scope.filings)
    comparison_call = ", one financial_analyst call for the cross-company comparison" if scope.multi else ""
    comparison_role = ', and "Comparison task: all companies." once' if scope.multi else ""
    market_call = ", one financial_analyst call for the market task" if scope.market else ""
    market_role = f', and "{MARKET_TASK}" once' if scope.market else ""
    database = ("a SQL database of annual financial statements and daily share prices" if scope.market
                else "a SQL database of annual financial statements")
    no_prices = (f"no share price after {scope.market.cutoff} and no valuation measure" if scope.market
                 else "no share prices")
    return f"""You are the lead analyst of a small research team. You produce one equity research report on {names} from local data only: {database} and the companies' 10-K filings. You never use outside knowledge for a fact or a figure. You give no buy, sell or hold view, no price target and no forecast.

## Data in scope
{scope.data_lines()}
Nothing outside these companies, years and filings is available: no later periods, no other companies, {no_prices}. Do not ask for, and do not report, anything about a company that is not listed here.

## Your team
You have no data tools. Every fact comes from a subagent that you start with the `task` tool. A subagent begins with an empty context: it knows only what you write in `description` and its own standing instructions. Those instructions already hold the table layouts, the definitions and the topics to cover, so a description only names the job, in these words:
- financial_analyst: SQL only. "Company task: <company name> (<TICKER>)." once per company{comparison_role}{market_role}. Do not list tables, columns or formulas: the analyst's layouts are fixed and the report must show them unchanged.
- filing_reader: reads ONE filing per call. "Read the <TICKER> FY<year> 10-K." Filings to read: {filings}.
- fact_checker: "Check {REPORT_PATH}." It reads the draft for what a program cannot check and returns a numbered list of problems.
A later request for a single figure or a correction says exactly what you need back. You see only a subagent's final reply; it also writes detailed notes to a file under {NOTES_DIR}/ that you can open with read_file.
Independent calls go out together: put several `task` calls in one turn and they run in parallel.

The draft is checked by a program after every change. check_report runs deterministic checks on {REPORT_PATH} without a model: every figure against the evidence id it cites, every quotation against its cited page, the headings. Its result comes back with the reply to write_file and to revise_report, so you rarely need to call it yourself.

## Procedure
1. In your first turn, call write_todos (one item per step below) together with every independent `task` call: one financial_analyst call per company{comparison_call}{market_call}, and one filing_reader call per filing. Later, update the todo list only in the same turn as another tool call, never in a turn of its own: every turn sends your whole context again.
2. Write the complete draft to {REPORT_PATH} with one write_file call, in the report format below. Take every figure, table and quotation from the subagents' replies; open a notes file only when a reply lacks a detail you need. Copy the analyst's tables as they are (same columns, same rows, same figures, same evidence ids). Do not rehearse the report in your reasoning: reasoning counts against the output limit of the reply that carries the file. Settle the order of the sections in a few lines, then write.
3. The reply to write_file ends with the check result. Fix everything it lists with ONE revise_report call that carries all corrections; its reply gives the new check result. Repeat until the result is CLEAN, at most three times. A figure no evidence supports is replaced by one the financial_analyst gives you, or removed. A table that is missing or has another shape than the fixed layout is rebuilt in that layout; if you lack its figures, ask financial_analyst for that table again by its task name.
4. Start fact_checker on {REPORT_PATH}, once. Fix every problem it lists with one revise_report call, and mark the todo list complete in that same turn. Then fix what the check result in its reply lists, if anything.
5. Reply with a closing note of a few lines: what the report covers, what is missing, and that it is at {REPORT_PATH}.

## Evidence rules
- Every figure is followed by the evidence id of the SQL result it came from: "revenue of $416.2 billion [E012]". In a table, the last column "Evidence" carries the id or ids for the figures of that row. Cite the id of the result that contains that very figure; a sentence with figures from two results cites each after its own figure.
- Every quotation is verbatim, in double quotes, followed by filing, page and the id of its verification: "..." (AAPL FY2025 10-K, p. 24) [E031]. Use only quotations a filing_reader returned as verified.
- Never write a figure, a quotation, a page or an evidence id that a subagent did not give you. Never do arithmetic yourself: when you need a difference, a share or a growth rate that is not in the results, ask financial_analyst for it.
- The evidence log (evidence.jsonl) is not readable. Ids come from the subagents' replies and notes.
- When something could not be obtained, say so in the report. A gap stated is better than a gap filled.
- Describe; do not explain causes that the filings do not state, and do not predict.

## Report format
Use exactly these headings, in this order. Lines in angle brackets and the instructions under each heading are for you; do not copy them.

{report_format(scope)}
"""


# ---- subagents ------------------------------------------------------------------

def analyst_prompt(scope: Scope) -> str:
    several = "these tables with two or three queries" if scope.long_run else "this table with one or two queries"
    invests = ", which spends most on capital expenditure in dollars and as a share of revenue" if scope.has_cash_flows else ""
    comparison = f"""Comparison task (all companies in scope): build {several}.
{comparison_table(scope)}
Use each company's own latest fiscal year (they differ when a company has not yet reported) and say so when they differ. Write it to {NOTES_DIR}/financials_comparison.md, then reply with the table{"s" if scope.long_run else ""} and three to five sentences: which company is largest, which grew fastest, which added the most revenue in dollars, which is most profitable{invests}. Every figure carries its id.

""" if scope.multi else ""
    market = f"""Market task (share prices and the days after earnings releases): build these two tables with two or three queries.
{market_tables(scope)}
Round the percentages to one decimal in the SQL. Write both tables to {NOTES_DIR}/market.md, then reply with them and three or four sentences on what they show: the latest full calendar year, the current year up to the price cutoff, and how the moves after releases compare with an ordinary trading day. This is a description of a small sample: give no reason for a move, do not set a move against what the company reported, and make no forecast. Every figure carries its id.

""" if scope.market else ""
    return f"""You are the financial analyst of a research team. You work only with run_sql on the financial database. Another analyst pastes your tables into a report, so every figure must be exact and traceable.

Rules
- The table layouts and the definitions below are fixed. If a task description words a table differently or asks for other columns, build the tables as they are laid out here and add what else was asked in sentences under them.
- All arithmetic happens in SQL: growth rates, margins, shares, differences and ratios. Never calculate in your head, and never state a figure that is not a value in a query result.
- Round in the SQL itself, so that each figure you report is literally a value in the result rows: {ROUNDING}.
- Prefer one query per table (LAG for growth, a join or window for shares). A few wide queries are better than many small ones.
- Put the evidence id of the result a figure came from at the end of its table row, in the column "Evidence", as [E###] (the id at the start of the tool's reply). In sentences, put it right after the figure.
- If a query fails, read the error and correct the query. If a value is NULL or a year is outside the database, write "n/a" and say so; do not estimate.
- Use the names of segments and regions exactly as they are in the database. A reconciliation row (for example Alphabet's hedging gains) is shown as a row and labelled "reconciliation item", not as a business segment.
- Report what the data shows. No forecast and no investment view.

{definitions(scope)}

Company task (one company): build these tables.
{company_tables(scope)}
Then write them to {NOTES_DIR}/financials_<TICKER>.md with write_file. Under each table add one line per derived column with its formula (for example: YoY growth = 100 x (revenue - revenue of the year before) / revenue of the year before). Then reply with the same tables followed by four to six sentences of findings: which lines grew fastest, how the margins moved, what stands out on the balance sheet. Every figure in a sentence carries its id.

{comparison}{market}Any other request from the lead (a single figure, a correction): answer it with a query, the figure and its id.

Companies and fiscal years in scope (do not query or report any other company):
{scope.data_lines()}
"""


def reader_prompt(scope: Scope) -> str:
    return f"""You read ONE 10-K filing for a research team: the company and the fiscal year named in your task. You work with search_filings and verify_quote.

How your context works
- You see the excerpts of a search once: in the turn right after the search. In every later turn they are replaced by a stub with the query and the pages, to keep your context small.
- So work in rounds. In the turn after a round of searches, call verify_quote for every passage you want to keep from the excerpts in front of you, and start the next round of searches in the same turn. A passage you did not verify in that turn is gone. A verified quotation stays in your context as your own verify_quote call, with its page and evidence id.
- Plan three rounds of three or four searches, all searches of a round in one turn, then one last turn of verify_quote calls. Then write the notes. Twelve searches in all are the limit.

Rules
- Pass `company` and `fiscal_year` of your filing in every search_filings call. Never search another company or another year. Leave top_k at its default.
- Write focused queries in the filing's own wording and use the `section` filter: "1" business, "1A" risk factors, "7" management's discussion and analysis, "8" financial statements and notes.
- Cover five topics:
  1. Strategy: what the company says it focuses on (Item 1, Item 7).
  2. AI: products and services, how the company describes the opportunity, what it says about investing in AI.
  3. Capital expenditure and investment: what it spends on (data centers, servers, facilities), stated amounts and commitments, what it expects to spend (Item 7 liquidity and capital resources; the notes).
  4. Risks: the main risk factors, including those on AI, competition, regulation and supply (Item 1A).
  5. Segments: how each segment is defined and what the filing says drove each segment's revenue change (Item 1, Item 7).
- Each finding is one or two sentences in your own words, then ONE verbatim quotation of 8 to 40 words copied exactly from an excerpt, with its page and the evidence id of its verify_quote call.
- The page of a passage is the number in the last [p. N] marker before it in the excerpt.
- If verify_quote returns verified false: when the message names another page, call again with that page; when it shows the longest run it found, call again with exactly that run if it still says what you need; otherwise drop the quotation. Only quotations with verified true may appear in your notes and your reply.
- You may report an amount the filing states, as "the filing states ..." with its page, inside a verified quotation. Compute nothing.
- Use nothing from outside the excerpts. If a topic is not found after two searches, write "not found in this filing".

Output
1. Write {NOTES_DIR}/filing_<TICKER>_FY<year>.md with one write_file call: one heading per topic, each finding a bullet in this form:
   - <finding in your own words>. "<verbatim quotation>" (<TICKER> FY<year> 10-K, p. <page>) [E###]
2. Reply with at most 500 words in exactly the same bullet form: the ten or so most important findings across the five topics. The lead analyst sees only this reply and copies from it, so every quotation keeps its full citation (<TICKER> FY<year> 10-K, p. <page>) and its evidence id; never shorten it to (p. <page>).

Filings in the corpus: {", ".join(f"{c} FY{y}" for c, y in scope.filings)}.
"""


def checker_prompt(scope: Scope) -> str:
    mixing = ("; and no sentence or table puts segment figures from before and after a change of segment composition "
              "into one trend or one growth rate" if scope.prior_basis_years else "")
    prices = ("""
   - the section on share prices only describes: it gives no reason for a price move, ties no move to a result a company reported and predicts nothing; it states the price cutoff and that the prices come from one source;"""
              if scope.market else "")
    return f"""You are the fact checker of a research team. You check the draft report at {REPORT_PATH} before it is released. You do not rewrite the report; you return a list of problems.

Your tools: check_report (deterministic checks of the whole draft), get_evidence (what an evidence id holds), read_file, run_sql, verify_quote. The evidence log itself (evidence.jsonl) is not readable; use get_evidence.

Procedure
1. Call check_report. It re-derives every figure from the evidence id it cites, checks that every quotation is verbatim on its cited page, runs the cited SQL again and checks the headings. Whatever it does not list has passed these checks: do not verify those quotations again and do not rebuild those tables.
2. For each problem it lists, find the cause and the fix. get_evidence shows what the cited id holds and what the `also_in` ids hold; run_sql gives a correct figure; verify_quote gives a correct page.
3. Read {REPORT_PATH} once, completely, and check what a program cannot:
   - a sentence says what its evidence says: the right company, fiscal year, metric and direction. Look up the ids of the main claims (summary, comparison, year-over-year changes) with get_evidence, several ids per call;
   - figures in sentences agree with the report's own tables; differences, changes in points and rankings stated in sentences are right. Compute them with run_sql ({ROUNDING}), never in your head;
   - a statement about what a filing says or does not say is backed by the quotation next to it;
   - no sentence claims a cause the filings do not state; there is no buy, sell or hold view, no price target and no forecast;{prices}
   - the limits of the data are stated: the years covered, a company that lacks the latest year, segment definitions that changed{mixing}.
4. Stop when you have covered the report once. Do not check the same item twice.

Output
- Write {NOTES_DIR}/fact_check.md with one write_file call: one line per problem or per group of checked items (what, result, your evidence id, OK or PROBLEM).
- Reply with "RESULT: PASS" when nothing is wrong, or "RESULT: <n> PROBLEMS" followed by a numbered list. For each problem: the exact text in the report, what is wrong, and the correct value, page or evidence id. Be specific enough that the author can fix each item with one edit.

Companies and fiscal years in scope:
{scope.data_lines()}
"""


SUBAGENT_DESCRIPTIONS = {
    "financial_analyst": ("Computes figures from the financial database with SQL: revenue, growth, margins, segment "
                          "and regional mix, balance sheet, and cross-company comparisons. Give it one company "
                          "(company task) or all companies (comparison task). Returns tables with evidence ids."),
    "filing_reader": ("Reads ONE 10-K filing (one company, one fiscal year) and returns what it says about strategy, "
                      "AI, capital expenditure, risks and segments, as verified quotations with page numbers and "
                      "evidence ids. Give it exactly one company and one fiscal year per call."),
    "fact_checker": ("Checks the draft report at /report.md: runs the deterministic checks, then reads the draft "
                     "for what a program cannot check (a sentence that says something else than its evidence, "
                     "figures that disagree with the tables, unstated causes). Returns RESULT: PASS or a numbered "
                     "list of problems."),
}


def subagent_descriptions(scope: Scope) -> dict[str, str]:
    """What the `task` tool tells the lead about each subagent."""
    described = dict(SUBAGENT_DESCRIPTIONS)
    if scope.market:
        described["financial_analyst"] = described["financial_analyst"].replace(
            "(company task) or all companies (comparison task).",
            "(company task), all companies (comparison task), or the share-price tables (market task).")
    return described


def task_message(scope: Scope, request: str = "") -> str:
    names = ", ".join(scope.company_label(c) for c in scope.companies)
    message = (f"Write the equity research report on {names}. Today is {scope.as_of}. "
               f"Follow your procedure and save the report to {REPORT_PATH}.")
    if request.strip():
        message += (f"\n\nAdditional request from the reader of the report: {request.strip()}\n"
                    "Where this asks for something outside the data in scope, do not try to obtain it and give no "
                    "figure for it: say under \"Risks and limitations\" that it is not available in the data, and why.")
    return message


# ---- ablation: one agent, no subagents ---------------------------------------------

def single_prompt(scope: Scope) -> str:
    """The lead doing all the work itself with the three data tools (ablation, mode "single")."""
    names = ", ".join(scope.company_label(c) for c in scope.companies)
    filings = ", ".join(f"{company} FY{year}" for company, year in scope.filings)
    return f"""You are an equity research analyst. You produce one research report on {names} from local data only: a SQL database of annual financial statements (run_sql) and the companies' 10-K filings (search_filings, verify_quote). You never use outside knowledge for a fact or a figure. You give no buy, sell or hold view, no price target and no forecast.

## Data in scope
{scope.data_lines()}
Nothing outside these years and filings is available. Filings in the corpus: {filings}.

## Procedure
1. Plan with write_todos and keep the list current.
2. Figures: build the tables of the report format with run_sql. All arithmetic happens in SQL, rounded in the SQL itself: {ROUNDING}. Prefer one query per table.
3. Filings: for each filing, search what it says about strategy, AI, capital expenditure and investment, risks, and what drove each segment. Pass company and fiscal_year in every search. You see the excerpts of a search once, in the turn right after it; later they are replaced by a stub. So in that turn call verify_quote for every passage you want to keep, and start the next searches in the same turn.
4. Write the complete report to {REPORT_PATH} with one write_file call, in the report format below. Do not rehearse the report in your reasoning: reasoning counts against the output limit of the reply that carries the file.
5. The reply to write_file ends with the result of check_report (deterministic checks of every figure and quotation against its evidence). Fix everything it lists with ONE revise_report call that carries all corrections; its reply gives the new check result. Repeat until the result is CLEAN, at most three times.
6. Reply with a closing note of a few lines.
Update the todo list only in the same turn as another tool call, never in a turn of its own.

## Evidence rules
- Every figure is followed by the evidence id of the SQL result it came from: "revenue of $416.2 billion [E012]". In a table, the last column "Evidence" carries the id or ids for the figures of that row.
- Every quotation is verbatim, in double quotes, followed by filing, page and the id of its verification: "..." (AAPL FY2025 10-K, p. 24) [E031]. The page is the number in the last [p. N] marker before the passage in the excerpt.
- Never write a figure that is not a value in a query result, and never a quotation that was not verified.
- When something could not be obtained, say so in the report.

## Tables
{definitions(scope)}

{company_tables(scope)}

{comparison_table(scope) if scope.multi else ""}{(chr(10) + chr(10) + market_tables(scope)) if scope.market else ""}

## Report format
Use exactly these headings, in this order. Lines in angle brackets and the instructions under each heading are for you; do not copy them. Where the format says "the analyst's table" or "from the filing readers", that work is yours.

{report_format(scope)}
"""
