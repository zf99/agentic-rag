"""The independent table check: cells recomputed from the database in plain Python."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.agent import coverage_of
from app.config import load_settings
from app.deep import prompts, truth

V2_DB = Path(__file__).resolve().parents[1] / "data" / "v2" / "financials.db"


def scope_of(dataset: str, companies=("AAPL", "MSFT", "GOOGL"), market=True):
    settings = load_settings(dataset)
    return prompts.read_scope(companies, coverage_of(settings), dataset, "2026-12-22", settings.db_path, market=market), settings


def render(cells, scope, change=None) -> str:
    """A report that shows every expected cell correctly rounded: one decimal, ratios two, as the prompts ask."""
    change = change or {}
    tables: dict[tuple[str, str], dict[str, dict[str, str]]] = {}
    for cell in cells:
        value = next((a for a in cell.accepted if a is not None), None)
        if cell.kind in ("year", "text"):
            text = str(value)
        elif value is None:
            text = "n/a"
        else:
            two = any(word in cell.column + cell.row for word in ("ratio", "debt to equity", "eps", "multiple"))
            text = f"{value:.2f}" if two else f"{value:.1f}"
        text = change.get((cell.company, cell.table, cell.row, cell.column), text)
        tables.setdefault((cell.company, cell.table), {}).setdefault(cell.row, {})[cell.column] = text
    out = []
    priced = ["prices"] if any(table in truth.MARKET_TABLES for _, table in tables) else []
    for company in list(scope.companies) + [""] + priced:
        out.append(f"## {scope.company_label(company)}" if company not in ("", "prices") else
                   "## Cross-company comparison" if not company else "## Share prices and earnings releases")
        for (owner, table), rows in tables.items():
            if (owner or ("prices" if table in truth.MARKET_TABLES else "")) != company:
                continue
            columns = list(next(iter(rows.values())))
            first = ("Ticker" if company == "prices" else "Metric" if not company else
                     "Fiscal year" if next(iter(rows)).startswith("fy") else
                     "Region" if "region" in table.lower() else "Segment")
            out += ["", f'Table "{table}"', "", "| " + " | ".join([first] + columns + ["Evidence"]) + " |",
                    "|" + "---|" * (len(columns) + 2)]
            out += ["| " + " | ".join([row] + [cells_.get(column, "n/a") for column in columns] + ["[E001]"]) + " |"
                    for row, cells_ in rows.items()]
    return "\n".join(out) + "\n"


def test_parse_number_reads_signs_brackets_units_and_gaps():
    assert truth.parse_number("$416.2") == (416.2, 1)
    assert truth.parse_number("**14.9%**") == (14.9, 1)
    assert truth.parse_number("(0.1)") == (-0.1, 1)
    assert truth.parse_number("−0.13") == (-0.13, 2)
    assert truth.parse_number("1,234.5 [E012]") == (1234.5, 1)
    assert truth.parse_number("2.31x") == (2.31, 2)
    assert truth.parse_number("n/a") is None and truth.parse_number("—") is None and truth.parse_number("") is None


def test_a_cell_is_right_when_it_is_a_correct_rounding_at_the_precision_shown():
    cell = truth.Cell("Revenue and growth", "AAPL", "fy2025", "revenue (usd bn)", (416.161,))
    assert truth.judge_cell(cell, "416.2") and truth.judge_cell(cell, "416.16") and truth.judge_cell(cell, "416")
    assert not truth.judge_cell(cell, "416.3") and not truth.judge_cell(cell, "416.1") and not truth.judge_cell(cell, "n/a")
    missing = truth.Cell("Profitability", "GOOGL", "fy2025", "gross margin (%)", (None, 59.65))
    assert truth.judge_cell(missing, "n/a") and truth.judge_cell(missing, "59.7") and not truth.judge_cell(missing, "58.0")


def test_a_report_rendered_from_the_database_passes_and_a_changed_cell_is_found():
    scope, settings = scope_of("v1")
    cells = truth.expected_cells(scope, settings.db_path)
    good = truth.compare(render(cells, scope), scope, settings.db_path)
    assert good["summary"]["expected"] == len(cells) == 285 and good["summary"]["correct"] == 285
    key = ("MSFT", "Revenue and growth", "fy2025", "revenue growth (%)")
    bad = truth.compare(render(cells, scope, {key: "15.9"}), scope, settings.db_path)
    assert bad["summary"]["wrong"] == 1 and bad["wrong"][0]["shown"] == "15.9" and bad["wrong"][0]["table"] == "MSFT: Revenue and growth"


def test_the_fiscal_year_end_is_right_as_the_date_or_as_its_month_and_wrong_as_another_date():
    scope, settings = scope_of("v1")
    cells = truth.expected_cells(scope, settings.db_path)
    key = ("", "Cross-company comparison", "fiscal year end", "aapl")
    for shown, wrong in (("2025-09-27", 0), ("September", 0), ("September 27, 2025", 0), ("2025-09-30", 1), ("June", 1)):
        result = truth.compare(render(cells, scope, {key: shown}), scope, settings.db_path)
        assert result["summary"]["wrong"] == wrong, shown


def test_a_missing_table_counts_all_its_cells_as_missing():
    scope, settings = scope_of("v1")
    cells = [cell for cell in truth.expected_cells(scope, settings.db_path) if cell.table != "Balance sheet"]
    result = truth.compare(render(cells, scope), scope, settings.db_path)
    assert result["summary"]["tables_missing"] == 3 and result["summary"]["missing"] == 63 and result["summary"]["wrong"] == 0


def test_expected_values_are_the_ones_the_gold_answers_state():
    """Anchors from the take-home's gold sets, so the formulas here are not circular."""
    scope, settings = scope_of("v1")
    cells = {(c.company, c.table, c.row, c.column): c.accepted[0] for c in truth.expected_cells(scope, settings.db_path)}
    assert round(cells["AAPL", "Revenue and growth", "fy2025", "revenue (usd bn)"], 1) == 416.2
    assert round(cells["", "Cross-company comparison", "revenue growth (%)", "googl"], 1) == 15.1
    assert round(cells["", "Cross-company comparison", "revenue increase (usd bn)", "googl"], 1) == 52.8
    assert round(cells["MSFT", "Revenue by region", "united states", "share of fy2025 revenue (%)"], 1) == 51.3


@pytest.mark.skipif(not V2_DB.exists(), reason="the v2 database has not been built")
def test_v2_adds_cash_flow_history_and_the_two_microsoft_segment_tables():
    scope, settings = scope_of("v2")
    cells = truth.expected_cells(scope, settings.db_path)
    by = {(c.company, c.table, c.row, c.column): c.accepted for c in cells}
    assert round(by["MSFT", "Cash flow and capital expenditure", "fy2026", "capital expenditures (usd bn)"][0], 1) == 115.9
    assert round(by["AAPL", "Cash flow and capital expenditure", "fy2026", "free cash flow (usd bn)"][0], 1) == 136.1
    assert by["GOOGL", "Revenue and growth", "fy2019", "diluted eps (usd)"] == (None,)
    assert round(by["MSFT", "Segment revenue history", "intelligent cloud", "fy2023"][0], 1) == 72.9         # current composition
    assert round(by["MSFT", "Segment revenue before the August 2024 change", "intelligent cloud", "fy2023"][0], 1) == 87.9
    assert ("MSFT", "Segment revenue history", "intelligent cloud", "fy2022") not in by                      # not on the current basis
    assert round(by["", "Change since FY2019", "capex multiple (x)", "msft"][0], 2) == 8.33
    assert by["", "Cross-company comparison", "latest fiscal year", "googl"] == (2025,)
    result = truth.compare(render(cells, scope), scope, settings.db_path)
    assert result["summary"]["correct"] == result["summary"]["expected"] == len(cells)


@pytest.mark.skipif(not V2_DB.exists(), reason="the v2 database has not been built")
def test_v2_share_price_tables_are_recomputed_from_the_price_rows():
    scope, settings = scope_of("v2")
    cells = truth.expected_cells(scope, settings.db_path)
    by = {(c.table, c.row, c.column): c.accepted[0] for c in cells if c.table in truth.MARKET_TABLES}
    returns, moves = truth.MARKET_TABLES
    assert len(by) == 5 * 8 + 3 * 7                                        # five tickers x eight years; three companies x seven columns
    assert round(by[returns, "aapl", "2019"], 2) == 88.96 and round(by[returns, "spy", "2022"], 2) == -18.18
    assert round(by[returns, "msft", "2026 to 2026-12-21"], 2) == -4.35      # the year the data end in, up to the cutoff
    assert by[moves, "googl", "releases"] == 32 and by[moves, "googl", "days up"] + by[moves, "googl", "days down"] == 32
    assert round(by[moves, "msft", "largest rise (%)"], 2) == 15.51 and round(by[moves, "googl", "largest fall (%)"], 2) == -12.64
    assert by[moves, "aapl", "mean absolute move (%)"] > 2 * by[moves, "aapl", "mean absolute move on all trading days (%)"]

    report = render(cells, scope)
    assert truth.compare(report, scope, settings.db_path)["summary"]["missing"] == 0
    assert truth.layout_problems(report, scope, settings.db_path) == []
    before, heading, prices = report.partition("## Share prices and earnings releases")
    named = before + heading + prices.replace("| aapl |", "| Apple (AAPL) |").replace("| spy |", "| SPY (S&P 500) |")   # as a writer names rows
    assert truth.compare(named, scope, settings.db_path)["summary"]["correct"] == len(cells)
    changed = before + heading + prices.replace(f"| {by[returns, 'aapl', '2019']:.1f} |", "| 98.0 |", 1)
    wrong = truth.compare(changed, scope, settings.db_path)
    assert wrong["summary"]["wrong"] == 1 and wrong["wrong"][0]["table"] == returns and wrong["wrong"][0]["column"] == "2019"


@pytest.mark.skipif(not V2_DB.exists(), reason="the v2 database has not been built")
def test_a_report_without_the_share_price_tables_is_told_their_shape_and_never_a_value():
    scope, settings = scope_of("v2")
    cells = [c for c in truth.expected_cells(scope, settings.db_path) if c.table not in truth.MARKET_TABLES]
    problems = truth.layout_problems(render(cells, scope), scope, settings.db_path)
    assert [p["table"] for p in problems] == list(truth.MARKET_TABLES)
    assert problems[0]["expected"].startswith("| Ticker | 2019 | 2020 |") and "2026 to 2026-12-21 | Evidence |" in problems[0]["expected"]
    assert "(rows: AAPL; MSFT; GOOGL; SPY; QQQ)" in problems[0]["expected"]
    assert "| Ticker | Releases | Days up | Days down | Mean absolute move (%) |" in problems[1]["expected"]
    assert not any(character.isdigit() for character in problems[1]["expected"])           # a shape, no figures

    earlier, _ = scope_of("v2", market=False)                              # the reports written before the prices were added
    assert earlier.market is None
    assert truth.layout_problems(render(cells, earlier), earlier, settings.db_path) == []
    assert len(truth.expected_cells(earlier, settings.db_path)) == len(cells) == 870
