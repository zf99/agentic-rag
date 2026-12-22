"""Deterministic report checks: figures against cited evidence, quotations, structure (offline)."""
import pytest

from app.agent import coverage_of
from app.config import load_settings
from app.deep import checks, prompts
from app.deep.quotes import QuoteIndex
from app.tools import pdf_tool

QUOTE = "Azure and other cloud services, comprising cloud and AI consumption-based services, GitHub cloud services"


def sql_record(identifier, rows, sql="SELECT 1"):
    return {"id": identifier, "tool": "run_sql", "ok": True, "args": {"sql": sql}, "result": {"rows": rows}}


@pytest.fixture(scope="module")
def settings():
    return load_settings("v1")


@pytest.fixture(scope="module")
def index(settings):
    return QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)


@pytest.fixture(scope="module")
def scope(settings):
    return prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)


# ---- figure extraction -----------------------------------------------------------

def test_the_factor_of_a_formula_is_not_a_figure_to_check():
    """A report may state a definition, "100 x (a / b - 1)"; the 100 is no figure from the data (DL-31)."""
    line = "Total return = 100 x (adjusted close at year end / adjusted close a year before - 1), 26.2% in the partial year [E047]."
    assert [f["value"] for f in checks.figures(line)] == [26.2]
    assert [f["value"] for f in checks.figures("Growth (%) = 100 × (this year - the year before) / the year before [E001].")] == []
    assert [f["value"] for f in checks.figures("Capital expenditure rose 100x over the period [E002].")] == [100.0]      # a multiple is a figure


def test_figures_in_a_sentence_belong_to_the_next_evidence_id():
    line = "Revenue rose 6.4% to $416.2 billion [E012], and Services reached $109.2 billion [E013][E014]."
    found = checks.figures(line)
    assert [(f["text"], f["cited"]) for f in found] == [
        ("6.4%", ["E012"]), ("$416.2 billion", ["E012"]), ("$109.2 billion", ["E013", "E014"])]


def test_a_figure_after_the_last_id_falls_back_to_the_id_before_it():
    assert checks.figures("Net margin [E020] was 26.9%.")[0]["cited"] == ["E020"]
    assert checks.figures("Net margin was 26.9%.")[0]["cited"] == []


def test_table_row_figures_belong_to_every_id_in_the_row():
    found = checks.figures("| 2025 | 416.2 | 6.4 | [E012], [E015] |")
    assert [(f["text"], f["cited"]) for f in found] == [("416.2", ["E012", "E015"]), ("6.4", ["E012", "E015"])]


def test_years_pages_citations_quotations_and_small_counts_are_not_figures():
    line = ('In FY2025 and 2024 (three segments, 5 regions), Item 1A says "we spent $64.6 billion on 365 things" '
            "(MSFT FY2025 10-K, p. 42) [E031]; see pp. 10-11 of the 10-K dated 2025-06-30 and Microsoft 365.")
    assert checks.figures(line) == []


def test_a_figure_in_parentheses_is_not_negative_and_keeps_no_bracket():
    found = checks.figures("It grew more slowly (6.4%) than Alphabet (15.1%) [E120].")
    assert [(f["text"], f["cited"]) for f in found] == [("6.4%", ["E120"]), ("15.1%", ["E120"])]


def test_negative_and_thousands_separated_figures_are_read():
    found = checks.figures("Other Bets fell by $0.1 billion to 1,537 million [E007].")
    assert [f["value"] for f in found] == [0.1, 1537.0]


# ---- figure matching -------------------------------------------------------------

def test_direct_match_needs_the_value_as_displayed():
    figure = checks.figures("Revenue was $416.2 billion [E001].")[0]
    assert checks.match_figure(figure, [416.2, 6.4])[0] == "direct"
    assert checks.match_figure(figure, [416161000000.0])[0] == "direct"          # raw USD, shown in billions
    assert checks.match_figure(figure, [391.0, 6.4]) is None


def test_percentage_matches_a_fraction_and_a_negative_value_matches_a_decline():
    assert checks.match_figure(checks.figures("Margin of 46.9% [E001].")[0], [0.469])[0] == "direct"
    assert checks.match_figure(checks.figures("It declined 2.1% [E001].")[0], [-2.1])[0] == "direct"


def test_figure_computed_from_two_cited_values_is_derived_not_direct():
    figure = checks.figures("Revenue grew 6.4% [E001].")[0]
    status, how = checks.match_figure(figure, [391035000000.0, 416161000000.0])
    assert status == "derived" and "growth" in how


def test_a_derivation_needs_two_values_of_one_row_or_one_column():
    rows = [["AAPL", 391.0, 416.2], ["MSFT", 245.1, 281.7]]          # company, revenue last year, revenue this year
    record = sql_record("E001", rows)
    growth, change, across = (checks.figures(text)[0] for text in
                              ("Apple grew 6.4% [E001].", "Apple added $25.2 billion [E001].", "A gap of $171.1 billion [E001]."))
    values, pairs = checks.numeric_values(record), checks.value_pairs(record)
    assert checks.match_figure(growth, values, pairs)[0] == "derived"           # same row: 416.2 against 391.0
    assert checks.match_figure(change, values, pairs)[0] == "derived"
    assert checks.match_figure(checks.figures("Microsoft was $134.5 billion smaller [E001].")[0], values, pairs)[0] == "derived"  # same column
    assert checks.match_figure(across, values, pairs) is None                   # 416.2 - 245.1: another row and another column
    statuses = [e["status"] for e in checks.check_figures("A gap of $171.1 billion [E001], growth of 6.4% [E001].", {"E001": record})]
    assert statuses == ["unsupported", "derived"]


def test_check_figures_statuses():
    records = {"E001": sql_record("E001", [[2025, 416.2, 6.4]]),
               "E002": {"id": "E002", "tool": "verify_quote", "ok": True, "args": {}, "result": {"verified": True}}}
    report = "\n".join([
        "## Apple (AAPL)",
        "Revenue was $416.2 billion [E001], up 6.4% [E001].",
        "Revenue was $999.9 billion [E001].",
        "Revenue was $416.2 billion.",
        "Revenue was $416.2 billion [E777].",
        "| 2025 | 416.2 | 6.4 | [E001] |",
    ])
    statuses = [entry["status"] for entry in checks.check_figures(report, records)]
    assert statuses == ["direct", "direct", "unsupported", "uncited", "unknown_id", "direct", "direct"]


def test_an_amount_stated_in_a_verified_quotation_supports_the_figure():
    quoted = {"id": "E057", "tool": "verify_quote", "ok": True, "result": {"verified": True},
              "args": {"quote": "Payments for acquisition of property, plant and equipment (12,715) (9,447) (10,959)"}}
    failed = dict(quoted, id="E058", ok=False, result={"verified": False})
    report = "Capital expenditure was $12,715 million [E057], up from $9,447 million [E058] and $99,999 million [E057]."
    statuses = [(entry["figure"], entry["status"]) for entry in checks.check_figures(report, {"E057": quoted, "E058": failed})]
    assert statuses == [("$12,715 million", "direct"), ("$9,447 million", "unsupported"), ("$99,999 million", "unsupported")]


# ---- the lint the agents call ----------------------------------------------------

def test_lint_lists_only_problems_and_points_to_the_result_that_holds_the_figure(settings, index, scope):
    growth = "SELECT ROUND(100.0 * (416161 - 391035) / 391035, 1)"
    revenue = "SELECT ROUND(revenue / 1e9, 1) FROM income_statements WHERE company_ticker = 'AAPL' AND fiscal_year = 2025"
    records = [sql_record("E001", [[416.2]], revenue), sql_record("E002", [[6.4]], growth),
               {"id": "E003", "tool": "verify_quote", "ok": True, "args": {"quote": QUOTE}, "result": {"verified": True}}]
    report = "\n".join([
        "## Summary",
        "- Revenue was $416.2 billion [E001] and grew 6.4% [E001], after 2.0% growth [E001].",       # 6.4 is in E002
        "- Margin was 46.9%.",
        f'- Azure includes GitHub. "{QUOTE}" (MSFT FY2025 10-K, p. 9) [E003]',
        '- Invented. "Azure is the best cloud in the whole wide world today" (MSFT FY2025 10-K, p. 7) [E003]',
        f'- Unverified id. "{QUOTE}" (MSFT FY2025 10-K, p. 7) [E001]',
        "- We recommend the shares [E001].",
    ])
    lint = checks.lint(report, records, index, settings.db_path, scope)
    assert lint["result"].endswith("PROBLEMS") and lint["checked"]["figures"] == 4 and lint["checked"]["figures_supported"] == 1
    by_line = {}
    for problem in lint["problems"]:
        by_line.setdefault(problem.get("line"), []).append(problem)
    assert [(p["figure"], p.get("also_in")) for p in by_line[2]] == [("6.4%", ["E002"]), ("2.0%", None)]
    assert by_line[3][0]["problem"].startswith("no evidence id")
    assert by_line[4][0]["found_on_pages"] == [7, 78] or 7 in by_line[4][0]["found_on_pages"]
    assert "not verbatim" in by_line[5][0]["problem"]
    assert "not a verify_quote call" in by_line[6][0]["problem"]
    assert by_line[7][0]["phrase"].lower() == "we recommend"
    assert any(p.get("heading") == "AAPL: company section" for p in by_line[None])
    assert all("status" not in p for p in lint["problems"])


def sound_report(scope, db_path, change=None):
    """A complete one-company report: every table of the fixed layout, and one SQL record that holds every figure."""
    from test_deep_truth import render

    from app.deep import truth

    cells = truth.expected_cells(scope, db_path)
    tables = render(cells, scope, change).replace("## Cross-company comparison", "\n".join(
        f"### {name}" for name in checks.COMPANY_SECTIONS))
    report = "\n".join(["## Summary", "- Revenue was $416.2 billion [E001].", tables,
                        "## Risks and limitations", "## Data cutoff and sources"])
    shown = sorted({cell for line in tables.splitlines() if line.startswith("|") for cell in line.strip("|").split("|")[1:-1]
                    if cell.strip().lstrip("-").replace(".", "", 1).isdigit()})
    values = [float(text) for text in shown]
    return report, sql_record("E001", [values], "SELECT " + ", ".join(repr(value) for value in values))


def test_lint_of_a_sound_report_is_clean(settings, index):
    one = prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    report, record = sound_report(one, settings.db_path)
    lint = checks.lint(report, [record], index, settings.db_path, one)
    assert lint["result"] == "CLEAN" and lint["problems"] == [] and lint["problems_not_shown"] == 0
    assert lint["checked"]["figures"] == lint["checked"]["figures_supported"] > 80 and lint["checked"]["evidence_ids_cited"] == 1


def test_lint_names_a_table_that_is_missing_or_has_another_shape_without_saying_what_it_must_contain(settings, index):
    one = prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    report, record = sound_report(one, settings.db_path)
    lines = report.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith('Table "Balance sheet"'))
    end = next(i for i in range(start + 2, len(lines)) if not lines[i].startswith("|") and lines[i].strip())
    transposed = ["| Company | FY2023 cash | FY2024 cash | FY2025 cash | Evidence |", "|---|---|---|---|---|",
                  "| AAPL | 30.0 | 29.9 | 35.9 | [E001] |", ""]
    lint = checks.lint("\n".join(lines[:start + 2] + transposed + lines[end:]), [record], index, settings.db_path, one)
    layout = [problem for problem in lint["problems"] if problem["problem"].startswith("a table of the fixed layout")]
    assert len(layout) == 1 and layout[0]["table"] == "AAPL: Balance sheet"
    assert layout[0]["expected"].startswith("| Fiscal year | Cash and equivalents (USD bn) | Total assets (USD bn)")
    assert not any(character.isdigit() for character in layout[0]["expected"].replace("FY", ""))      # names only, no values


def test_extra_columns_in_a_table_are_not_a_layout_problem(settings, index):
    one = prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    report, record = sound_report(one, settings.db_path)
    wider = "\n".join(line.replace("| Evidence |", "| Comment | Evidence |").replace("|---|", "|---|---|", 1)
                      if line.startswith("| Fiscal year") or line.startswith("|---") else
                      (line.replace("| [E001] |", "| ok | [E001] |") if line.startswith("| fy") else line)
                      for line in report.splitlines())
    assert checks.lint(wider, [record], index, settings.db_path, one)["result"] == "CLEAN"


def test_a_one_company_report_needs_no_comparison_section(settings):
    one = prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    three = prompts.read_scope(("AAPL", "MSFT", "GOOGL"), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    assert "Cross-company comparison" not in checks.check_structure("## Summary", one)["missing_sections"]
    assert "Cross-company comparison" in checks.check_structure("## Summary", three)["missing_sections"]
    assert "## Cross-company comparison" not in prompts.lead_prompt(one) and "## Cross-company comparison" in prompts.lead_prompt(three)


def test_a_report_on_data_with_share_prices_needs_their_section(settings):
    from app.config import load_settings
    v2 = load_settings("v2")
    if not v2.db_path.exists():
        pytest.skip("the v2 database has not been built")
    priced = prompts.read_scope(("AAPL",), coverage_of(v2), "v2", "2026-12-22", v2.db_path)
    earlier = prompts.read_scope(("AAPL",), coverage_of(v2), "v2", "2026-12-22", v2.db_path, market=False)
    name = checks.PRICES_SECTION
    assert name in checks.check_structure("## Summary", priced)["missing_sections"]
    assert name not in checks.check_structure(f"## Summary\n## {name}\n", priced)["missing_sections"]
    assert name not in checks.check_structure("## Summary", earlier)["missing_sections"]       # reports from before the prices
    one = prompts.read_scope(("AAPL",), coverage_of(settings), "v1", "2026-12-22", settings.db_path)
    assert name not in checks.check_structure("## Summary", one)["missing_sections"]


# ---- quotations ------------------------------------------------------------------

def test_quote_statuses(index):
    records = {"E031": {"id": "E031", "tool": "verify_quote", "ok": True, "args": {}, "result": {"verified": True}}}
    report = "\n".join([
        f'- Azure includes GitHub. "{QUOTE}" (MSFT FY2025 10-K, p. 7) [E031]',
        f'- Wrong page. "{QUOTE}" (MSFT FY2025 10-K, p. 9) [E031]',
        '- Invented. "Azure is the best cloud in the whole wide world today" (MSFT FY2025 10-K, p. 7) [E031]',
        f'- No citation. "{QUOTE}"',
        '- A term such as "Intelligent Cloud" is not a quotation.',
    ])
    results = checks.check_quotes(report, index, records)
    assert [r["status"] for r in results] == ["verbatim_on_page", "other_page", "not_verbatim", "uncited"]
    assert results[0]["evidence"] == ["E031"] and results[0]["evidence_verified"] is True
    assert results[1]["found_on"] and 7 in results[1]["found_on"]


# ---- structure, tables, evidence -------------------------------------------------

def test_structure_lists_missing_sections_and_advice_but_not_the_disclaimer(scope):
    report = "\n".join([
        "# Equity research report: Apple (AAPL)",
        "> This report gives no rating, no price target and no forecast.",
        "## Summary", "- We recommend investors buy the stock [E001].",
        "## Apple (AAPL)", "### Growth and mix", "### Profitability",
        "## Risks and limitations",
    ])
    structure = checks.check_structure(report, scope)
    assert "Data cutoff and sources" in structure["missing_sections"]
    assert "AAPL: Balance sheet" in structure["missing_sections"] and "AAPL: Profitability" not in structure["missing_sections"]
    assert {a["phrase"].lower() for a in structure["advice_phrases"]} == {"we recommend", "buy"}
    assert all(a["line"] == 4 for a in structure["advice_phrases"])


def test_tables_are_returned_with_their_headings():
    report = "\n".join([
        "## Apple (AAPL)", "### Growth and mix",
        "| Fiscal year | Revenue (USD bn) | Evidence |", "|---|---|---|", "| 2024 | 391.0 | [E001] |", "| 2025 | 416.2 | [E001] |",
        "", "## Cross-company comparison", "| Metric | AAPL | Evidence |", "|---|---|---|", "| Revenue (USD bn) | 416.2 | [E002] |",
    ])
    found = checks.tables(report)
    assert [(t["section"], t["subsection"], t["header"][0], len(t["rows"])) for t in found] == [
        ("Apple (AAPL)", "Growth and mix", "Fiscal year", 2), ("Cross-company comparison", "", "Metric", 1)]
    assert found[0]["rows"][1] == ["2025", "416.2", "[E001]"]


def test_cited_sql_is_rerun_and_a_changed_result_is_reported(settings):
    sql = "SELECT ROUND(revenue / 1e9, 1) FROM income_statements WHERE company_ticker = 'AAPL' AND fiscal_year = 2025"
    good, stale = sql_record("E001", [[416.2]], sql), sql_record("E002", [[999.9]], sql)
    assert checks.rerun_sql(["E001", "E002", "E404"], {"E001": good, "E002": stale}, settings.db_path) == [
        {"id": "E002", "error": None}]


def test_check_report_summary_counts(settings, index, scope):
    sql = "SELECT 2025, ROUND(revenue / 1e9, 1) FROM income_statements WHERE company_ticker = 'AAPL' AND fiscal_year = 2025"
    records = [sql_record("E001", [[2025, 416.2]], sql)]
    report = "## Summary\n- Apple's revenue was $416.2 billion [E001] and its margin was 99.9% [E001].\n"
    summary = checks.check_report(report, records, index, settings.db_path, scope)["summary"]
    assert (summary["figures"], summary["figures_direct"], summary["figures_unsupported"]) == (2, 1, 1)
    assert summary["figures_supported_pct"] == 50.0 and summary["sql_rerun_mismatches"] == 0
    assert summary["evidence_ids_cited"] == 1 and summary["incomplete_banner"] is False


# ---- corrections to the draft ----------------------------------------------------

def test_apply_edits_replaces_unique_passages_in_order_and_explains_what_it_skipped():
    from app.deep.review import apply_edits

    text, statuses = apply_edits("Revenue was $1 [E001]. Margin was 2% [E001]. Margin was 2% [E001].", [
        {"old": "$1 [E001]", "new": "$3 [E002]"},
        {"old": "Margin was 2% [E001].", "new": "x"},            # twice in the text
        {"old": "not there", "new": "x"},
        {"old": "$3 [E002]", "new": "$4 [E002]"},                # sees the result of the first edit
        {"old": "", "new": "x"},
    ])
    assert text.startswith("Revenue was $4 [E002].")
    assert [s["applied"] for s in statuses] == [True, False, False, True, False]
    assert "occurs 2 times" in statuses[1]["reason"] and "not in the report" in statuses[2]["reason"]


def test_compact_record_drops_the_excerpts_of_a_search():
    from app.deep.review import compact_record

    record = {"id": "E005", "tool": "search_filings", "agent": "filing_reader", "args": {"query": "capital expenditures"},
              "result": {"filters": {"company": "MSFT"}, "error": None,
                         "hits": [{"pages": "42-43", "section": "7", "text": "x" * 5000}]}}
    view = compact_record(record)
    assert view["hits"] == ["p. 42-43 (Item 7)"] and "xxxx" not in str(view) and view["query"] == "capital expenditures"
