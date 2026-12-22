"""Evidence log, quotation check and the Deep Agent's tool wrappers (offline, real v1 data)."""
import json
import threading

import pytest

from app.agent import coverage_of
from app.config import load_settings
from app.deep import evidence as ev
from app.deep.quotes import QuoteIndex, load_filings, locate, split_quote
from app.deep.tools import build_tools
from app.tools import pdf_tool, sql_tool

GITHUB = "Azure and other cloud services, comprising cloud and AI consumption-based services, GitHub cloud services"


@pytest.fixture(scope="module")
def settings():
    return load_settings("v1")


@pytest.fixture(scope="module")
def quote_index(settings):
    return QuoteIndex(settings.index_dir / pdf_tool.CHUNKS_FILE)


@pytest.fixture()
def tools(settings, quote_index, tmp_path):
    log = ev.EvidenceLog(tmp_path / "evidence.jsonl")
    return build_tools(settings, coverage_of(settings), log, quote_index), log


# ---- evidence log ----------------------------------------------------------------

def test_evidence_ids_are_sequential_and_survive_a_reopen(tmp_path):
    log = ev.EvidenceLog(tmp_path / "evidence.jsonl")
    assert log.record("run_sql", {"sql": "SELECT 1"}, {"rows": [[1]]}, ok=True) == "E001"
    assert log.record("verify_quote", {}, {"verified": False}, ok=False, agent="filing_reader", task="call_9") == "E002"
    records = ev.load(tmp_path / "evidence.jsonl")
    assert [r["id"] for r in records] == ["E001", "E002"]
    assert records[1]["agent"] == "filing_reader" and records[1]["task"] == "call_9" and records[1]["ok"] is False
    assert ev.EvidenceLog(tmp_path / "evidence.jsonl").record("run_sql", {}, {}, ok=True) == "E003"


def test_evidence_ids_are_unique_under_parallel_writers(tmp_path):
    log = ev.EvidenceLog(tmp_path / "evidence.jsonl")
    threads = [threading.Thread(target=lambda: [log.record("run_sql", {}, {}, ok=True) for _ in range(25)]) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    ids = [r["id"] for r in ev.load(tmp_path / "evidence.jsonl")]
    assert len(ids) == len(set(ids)) == 200 and ids[-1] == "E200"


def test_cited_ids_keeps_order_and_drops_repeats():
    assert ev.cited_ids("a [E012] b [E003, E012] c [E1234]") == ["E012", "E003", "E1234"]


# ---- quotation check -------------------------------------------------------------

def test_quote_verified_on_its_page(quote_index):
    check = quote_index.verify("MSFT", 2025, 7, GITHUB)
    assert check.verified and check.status == "verified" and 7 in check.pages_found


def test_quote_on_another_page_names_the_right_page(quote_index):
    check = quote_index.verify("MSFT", 2025, 9, GITHUB)
    assert not check.verified and check.status == "other_page" and 7 in check.pages_found and "page(s)" in check.message


def test_reworded_quote_is_rejected_with_the_closest_run(quote_index):
    check = quote_index.verify("MSFT", 2025, 7, GITHUB.replace("consumption-based", "usage-based"))
    assert not check.verified and check.status == "not_verbatim"
    # in the filing's own letters: the reader quotes this run next, and the check ignores case (DL-34)
    assert check.closest and check.closest.startswith("Azure and other cloud services")
    assert quote_index.verify("MSFT", 2025, 7, check.closest).verified


def test_quote_normalises_whitespace_quotes_and_case(quote_index):
    assert quote_index.verify("MSFT", 2025, 7, "  azure and other   cloud services, comprising\ncloud and AI consumption-based services ").verified


def test_ellipsis_joins_two_passages_of_one_page(quote_index):
    joined = "Azure and other cloud services, comprising cloud and AI consumption-based services ... SQL Server, Windows Server, Visual Studio, System Center"
    assert quote_index.verify("MSFT", 2025, 7, joined).verified


# A compound word broken at a line end, as the extracted text of Alphabet's FY2025 10-K has it on page 5 (DL-34).
BROKEN = ("Today, all 15 of our half-billion-\nuser products — including seven with two billion users — use our "
          "Gemini models. For our Google Cloud customers, our offerings are full-\nstack and enterprise-ready.")
GEMINI = "Today, all 15 of our half-billion-user products — including seven with two billion users — use our Gemini models."


def chunks_file(tmp_path, text, page_marks):
    chunk = {"company": "GOOGL", "fiscal_year": 2025, "text": text, "page_start": page_marks[0][1], "page_marks": page_marks}
    path = tmp_path / "chunks.jsonl"
    path.write_text(json.dumps(chunk) + "\n", encoding="utf-8")
    return path


def test_a_compound_word_broken_at_a_line_end_is_read_as_the_filing_prints_it(tmp_path):
    index = QuoteIndex(chunks_file(tmp_path, BROKEN, [[0, 5]]))
    assert index.verify("GOOGL", 2025, 5, GEMINI).verified
    assert index.verify("GOOGL", 2025, 5, "our offerings are full-stack and enterprise-ready").verified
    # copied from the excerpt with its line break, it counts as before
    assert index.verify("GOOGL", 2025, 5, "all 15 of our half-billion-\nuser products").verified
    # and nothing else is joined: the two parts without their hyphen are not the filing's word
    assert index.verify("GOOGL", 2025, 5, "all 15 of our half-billionuser products").status == "not_verbatim"


def test_the_joined_word_is_on_the_page_where_it_starts(tmp_path):
    index = QuoteIndex(chunks_file(tmp_path, BROKEN, [[0, 5], [BROKEN.index("user products"), 6]]))
    assert index.verify("GOOGL", 2025, 5, "Today, all 15 of our half-billion-user").verified            # ends in the joined word
    assert index.verify("GOOGL", 2025, 6, "including seven with two billion users").verified
    crossing = index.verify("GOOGL", 2025, 6, GEMINI)                                                    # starts on 5, ends on 6
    assert crossing.verified and crossing.pages_found == [5, 6]


def test_a_dash_at_a_line_end_joins_nothing(tmp_path):
    text = "Revenue grew in every segment -\nwhich the company expects to continue - and margins held."
    index = QuoteIndex(chunks_file(tmp_path, text, [[0, 9]]))
    assert index.verify("GOOGL", 2025, 9, "grew in every segment - which the company expects").verified
    assert index.verify("GOOGL", 2025, 9, "grew in every segment -which the company expects").status == "not_verbatim"


def test_the_question_answering_check_keeps_the_reading_of_the_take_home(tmp_path):
    # scripts/check_quotes.py reads load_filings and locate; its published counts must stay reproducible
    filings = load_filings(chunks_file(tmp_path, BROKEN, [[0, 5]]))
    assert locate(filings, ("GOOGL", 2025), GEMINI) == set()
    assert locate(filings, ("GOOGL", 2025), "including seven with two billion users") == {5}


def test_the_sentence_that_was_rejected_in_two_runs_is_verbatim_on_its_page():
    v2 = load_settings("v2")
    index = QuoteIndex(v2.index_dir / pdf_tool.CHUNKS_FILE)
    check = index.verify("GOOGL", 2025, 5, GEMINI)
    assert check.verified and check.pages_found == [5]


def test_short_or_unknown_filing_is_not_verified(quote_index):
    assert quote_index.verify("MSFT", 2025, 7, "Azure and other").status == "too_short"
    assert quote_index.verify("MSFT", 2019, 7, GITHUB).status == "no_filing"
    assert split_quote("too short ... also short") == []


# ---- tool wrappers ---------------------------------------------------------------

def test_wrappers_keep_the_question_answering_tool_descriptions_and_schemas(tools, settings):
    built, _ = tools
    coverage = coverage_of(settings)
    sql_spec = sql_tool.sql_tool_spec(sql_tool.build_schema_doc(settings.db_path, coverage))["function"]
    search_spec = pdf_tool.search_tool_spec(coverage)["function"]
    assert built["run_sql"].description.startswith(sql_spec["description"])
    assert built["search_filings"].description.startswith(search_spec["description"])
    assert built["run_sql"].args_schema == sql_spec["parameters"]
    assert built["search_filings"].args_schema == search_spec["parameters"]
    assert set(built) == {"run_sql", "search_filings", "verify_quote"}


def test_run_sql_reply_starts_with_the_evidence_id_and_logs_the_rows(tools):
    built, log = tools
    reply = built["run_sql"].invoke({"sql": "SELECT ROUND(revenue / 1e9, 1) AS bn FROM income_statements "
                                            "WHERE company_ticker = 'AAPL' AND fiscal_year = 2025"})
    assert reply.startswith("[E001] {")
    assert json.loads(reply[7:])["rows"] == [[416.2]]
    record = ev.load(log.path)[0]
    assert record["tool"] == "run_sql" and record["ok"] and record["result"]["rows"] == [[416.2]] and record["agent"] == "lead"


def test_run_sql_keeps_the_read_only_policy_and_logs_the_refusal(tools):
    built, log = tools
    reply = built["run_sql"].invoke({"sql": "DELETE FROM income_statements"})
    assert json.loads(reply[7:])["error"]
    assert ev.load(log.path)[0]["ok"] is False


def test_search_filings_validation_is_unchanged_and_logged_without_a_network_call(tools):
    built, log = tools
    reply = built["search_filings"].invoke({"query": "risk factors", "company": "MSFT", "fiscal_year": 2019})
    assert "rejected" in json.loads(reply[7:])["error"]
    assert ev.load(log.path)[0]["args"]["top_k"] == pdf_tool.DEFAULT_TOP_K


def test_verify_quote_tool_logs_the_verdict(tools):
    built, log = tools
    good = built["verify_quote"].invoke({"company": "msft", "fiscal_year": 2025, "page": 7, "quote": GITHUB})
    bad = built["verify_quote"].invoke({"company": "MSFT", "fiscal_year": "x", "page": 7, "quote": GITHUB})
    assert good.startswith("[E001]") and json.loads(good[7:])["verified"] is True
    assert bad.startswith("[E002]") and json.loads(bad[7:])["verified"] is False
    assert [r["ok"] for r in ev.load(log.path)] == [True, False]
