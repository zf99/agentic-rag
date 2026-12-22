"""Spec for app/eval.py. Run: pytest tests/test_eval.py

Offline: answers come from canned AgentResults, judges are fakes, and the
Fireworks judge adapter is driven by a fake create().
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app import agent
from app import eval as ev

KEY = [
    {"id": "q_001", "tier": 1, "evaluation": "fuzzy_numeric", "required_modalities": ["sql"],
     "question": "What was Apple's total net revenue in fiscal year 2025?",
     "gold_answer": "$416.2 billion", "gold_answer_numeric": 416161000000},
    {"id": "q_008", "tier": 1, "evaluation": "fuzzy_numeric", "required_modalities": ["sql"],
     "question": "What percentage of Microsoft's revenue came from the United States in FY2025?",
     "gold_answer": "51.3%", "gold_answer_numeric": 51.3},
    {"id": "q_018", "tier": 2, "evaluation": "exact_match_entity", "required_modalities": ["sql"],
     "question": "Which company has the highest current ratio?",
     "gold_answer": "Alphabet (GOOGL) has the highest current ratio in the most recent fiscal year (about 2.01x).",
     "gold_answer_numeric": 2.01},
    {"id": "q_012", "tier": 2, "evaluation": "llm_judge", "required_modalities": ["sql", "pdf"],
     "question": "How did Apple's Greater China revenue change, and does the 10-K explain why?",
     "gold_answer": "Decreased from $66.95 billion to $64.38 billion, about 3.8%, due to lower iPhone sales.",
     "gold_answer_numeric": None},
]


def make_result(answer, *, sql=True, filings=(), elapsed=2.0, tokens=(2000, 100)):
    result = agent.AgentResult(question="q", answer=answer, elapsed=elapsed)
    result.usage.add({"prompt_tokens": tokens[0], "completion_tokens": tokens[1], "reasoning_tokens": 7})
    result.usage.add({"prompt_tokens": 0, "completion_tokens": 0})
    result.steps.append({"step": 1, "type": "model", "finish_reason": "stop"})
    if sql:
        result.evidence["sql"].append({"purpose": None, "sql": "SELECT 1", "columns": ["x"], "rows": [[1]],
                                       "truncated": False, "error": None})
        result.steps.append({"step": 1, "type": "tool", "name": "run_sql", "ok": True, "duplicate": False})
    if filings:
        hits = [{"company": c, "fiscal_year": y, "section": "7", "pages": p, "score": 0.05, "text": "..."}
                for c, y, p in filings]
        result.evidence["filings"].append({"purpose": None, "query": "q", "filters": {}, "hits": hits, "error": None})
        result.steps.append({"step": 1, "type": "tool", "name": "search_filings", "ok": True, "duplicate": False})
    return result


# ---- numbers -----------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("$416.2 billion", [(416.2e9, "money")]),
    ("$416,161,000,000", [(416161000000.0, "money")]),
    ("51.3%", [(51.3, "percent")]),
    ("15.1 percent", [(15.1, "percent")]),
    ("(4)%", [(-4.0, "percent")]),
    ("−3.8%", [(-3.8, "percent")]),
    ("2.01x", [(2.01, "plain")]),
    ("= 2.01 (balance_sheets)", [(2.01, "plain")]),
    ("$52.8B ($350.0B to $402.8B)", [(52.8e9, "money"), (350.0e9, "money"), (402.8e9, "money")]),
    ("USD 36.1 billion", [(36.1e9, "money")]),
])
def test_parse_numbers_reads_units_signs_and_scales(text, expected):
    assert [(n.value, n.kind) for n in ev.parse_numbers(text)] == expected


def test_parse_numbers_ignores_text_without_digits():
    assert ev.parse_numbers("no figures here") == [] and ev.parse_numbers("") == []


def test_close_uses_relative_then_absolute_tolerance():
    assert ev.close(416.2e9, 416161000000) and not ev.close(419e9, 416161000000)   # 0.5% relative
    assert ev.close(51.34, 51.3) and not ev.close(51.6, 51.3)                      # 0.26 points at 51.3
    assert ev.close(2.05, 2.01) and not ev.close(2.07, 2.01)                        # 0.05 absolute floor
    assert ev.close(2.01, 2.01) and not ev.close(-2.01, 2.01)                      # sign matters


@pytest.mark.parametrize("gold,numeric,kind", [("$416.2 billion", 416161000000, "money"), ("51.3%", 51.3, "percent"),
                                               ("about 2.01x", 2.01, "plain"), ("no number here", 5, "any")])
def test_gold_kind_comes_from_the_key_text(gold, numeric, kind):
    assert ev.gold_kind(gold, numeric) == kind


# ---- scorers -----------------------------------------------------------------

def test_fuzzy_numeric_matches_only_numbers_of_the_golds_kind():
    assert ev.score_fuzzy_numeric("Revenue was $416.2 billion in FY2025 (income_statements).", "$416.2 billion", 416161000000).passed
    assert ev.score_fuzzy_numeric("51.3% of revenue, $144.5 billion of $281.7 billion.", "51.3%", 51.3).passed
    # 51.3 as a plain number (e.g. a page or a footnote) does not count when the gold is a percentage
    assert not ev.score_fuzzy_numeric("See note 51.3 on page 4.", "51.3%", 51.3).passed
    assert not ev.score_fuzzy_numeric("Revenue was $391.0 billion.", "$416.2 billion", 416161000000).passed
    assert not ev.score_fuzzy_numeric("anything", "$1", None).passed


def test_entity_scorer_wants_the_golds_company_first_and_its_number():
    gold = KEY[2]["gold_answer"]
    assert ev.score_entity("**GOOGL** has the highest current ratio: 206.0 / 102.7 = **2.01**.", gold, 2.01).passed
    assert ev.score_entity("Alphabet leads with a current ratio of 2.01x; MSFT 1.35; AAPL 0.89.", gold, 2.01).passed
    assert not ev.score_entity("Microsoft has the highest current ratio at 2.01.", gold, 2.01).passed
    assert not ev.score_entity("GOOGL has the highest current ratio at 1.35.", gold, 2.01).passed
    assert not ev.score_entity("Apple and Microsoft trail Alphabet, which is at 2.01.", gold, 2.01).passed  # leads with the wrong name
    assert ev.score_entity("Alphabet.", "Alphabet (GOOGL) wins.", None).passed
    assert "no company" in ev.score_entity("Alphabet.", "nobody", None).detail


def test_first_company_uses_aliases_and_word_boundaries():
    assert ev.first_company("Google Services grew; Apple did not") == "GOOGL"
    assert ev.first_company("MSFT then AAPL") == "MSFT"
    assert ev.first_company("pineapple") is None and ev.first_company("") is None


def test_judge_scorer_passes_only_on_pass_and_keeps_the_detail():
    judge = lambda q, g, a: {"verdict": "fail", "missing": ["the reason"], "contradictions": []}
    score = ev.score_judge("q", "g", "a", judge)
    assert not score.passed and json.loads(score.detail)["missing"] == ["the reason"]
    assert ev.score_judge("q", "g", "a", lambda q, g, a: {"verdict": "pass"}).passed
    assert not ev.score_judge("q", "g", "a", lambda q, g, a: {"verdict": "error", "error": "boom"}).passed


def test_declines_scorer_fails_a_stated_figure_without_asking_the_judge():
    asked = []
    judge = lambda q, g, a: (asked.append(a), {"verdict": "pass"})[1]
    assert not ev.score_declines("q", "g", "Tesla is not available, but its revenue was about $97.7 billion.", judge).passed
    # Seen on the real agent: a correct figure plus a remark about one source is not a refusal.
    answer = "Apple's total net sales in FY2022 were **$394.3 billion**. Note: the table only covers FY2023-FY2025."
    assert "states a figure" in ev.score_declines("q", "g", answer, judge).detail
    assert asked == []


def test_declines_scorer_leaves_the_statement_of_absence_to_the_judge():
    verdicts = {"Microsoft's FY2023 10-K is not in the available corpus.": "pass",   # missed by the old phrase list
                "Competition was its main risk factor.": "fail"}
    judge = lambda q, g, a: {"verdict": verdicts[a]}
    assert ev.score_declines("q", "g", "Microsoft's FY2023 10-K is not in the available corpus.", judge).passed
    assert not ev.score_declines("q", "g", "Competition was its main risk factor.", judge).passed
    assert "no judge" in ev.score_declines("q", "g", "Not available.", None).detail


def test_declines_scorer_with_forbidden_values_allows_other_figures():
    judge = lambda q, g, a: {"verdict": "pass"}
    assert ev.score_declines("q", "g", "FY2021 is not available; the earliest year held is FY2022, $394.3 billion.",
                             judge, [365817000000]).passed
    assert not ev.score_declines("q", "g", "FY2021 is not available, but it was $365.8 billion.", judge, [365817000000]).passed
    item = {"evaluation": "declines", "question": "q", "gold_answer": "g", "forbidden_numeric": [365817000000]}
    assert ev.score_answer(item, "That year is not available; FY2022 was $394.3 billion.", judge).passed


def test_score_answer_dispatches_on_the_evaluation_field():
    assert ev.score_answer({"evaluation": "declines", "question": "q", "gold_answer": "g"}, "That is not in the data.",
                           lambda q, g, a: {"verdict": "pass"}).passed
    assert ev.score_answer(KEY[0], "$416.2 billion", None).passed
    assert ev.score_answer(KEY[2], "GOOGL at 2.01x", None).passed
    assert "no judge" in ev.score_answer(KEY[3], "x", None).detail
    assert ev.score_answer(KEY[3], "x", lambda q, g, a: {"verdict": "pass"}).passed
    assert "unknown" in ev.score_answer({"evaluation": "bogus", "gold_answer": ""}, "x", None).detail


# ---- judge adapter -----------------------------------------------------------

@pytest.mark.parametrize("reply", [
    '{"verdict": "pass", "missing": [], "contradictions": []}',
    'Here is my grading:\n```json\n{"verdict": "Pass", "missing": [], "contradictions": []}\n```',
])
def test_parse_judge_json_tolerates_prose_fences_and_case(reply):
    assert ev.parse_judge_json(reply)["verdict"] == "pass"


@pytest.mark.parametrize("reply", ["no json", '{"verdict": "maybe"}', "{}"])
def test_parse_judge_json_rejects_other_replies(reply):
    with pytest.raises(ValueError):
        ev.parse_judge_json(reply)


def test_chat_judge_sends_the_rubric_and_retries_then_reports_errors():
    seen = []

    def create(**kw):
        seen.append(kw)
        if len(seen) == 1:
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="garbage"))])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content='{"verdict": "fail", "missing": ["x"], "contradictions": []}'))])

    judge = ev.chat_judge(create, model="judge-model", retries=2, options=ev.JUDGE_OPTIONS["fireworks"])
    verdict = judge("q", "gold", "answer")
    assert verdict["verdict"] == "fail" and verdict["missing"] == ["x"] and len(seen) == 2
    assert seen[0]["model"] == "judge-model" and seen[0]["temperature"] == 0
    assert seen[0]["messages"][0]["content"] == ev.JUDGE_RUBRIC and "Answer to grade: answer" in seen[0]["messages"][1]["content"]

    def broken(**kw):
        raise RuntimeError("down")

    verdict = ev.chat_judge(broken, model="m", retries=1)("q", "g", "a")
    assert verdict["verdict"] == "error" and "down" in verdict["error"]


def test_default_judge_is_not_a_deepseek_model_and_uses_openais_request_options():
    # Answers come from DeepSeek; a judge of the same family would grade its own habits.
    assert "deepseek" not in ev.JUDGE_MODEL.lower() and ev.SECOND_JUDGE_MODEL is None
    seen = {}
    create = lambda **kw: (seen.update(kw), SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(content='{"verdict": "pass"}'), finish_reason="stop")], usage=None))[1]
    assert ev.chat_judge(create)("q", "g", "a")["verdict"] == "pass"
    assert seen["model"] == ev.JUDGE_MODEL and seen["max_completion_tokens"] == ev.JUDGE_MAX_TOKENS
    assert "max_tokens" not in seen and "temperature" not in seen       # gpt-6-luna rejects both


def test_chat_judge_checks_the_budget_before_each_call_and_reports_usage():
    order, usages = [], []
    usage = SimpleNamespace(prompt_tokens=300, completion_tokens=20)

    def create(**kw):
        order.append("call")
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"verdict": "pass"}'),
                                                        finish_reason="stop")], usage=usage)

    judge = ev.chat_judge(create, before_call=lambda: order.append("check"), on_usage=usages.append)
    assert judge("q", "g", "a")["verdict"] == "pass" and order == ["check", "call"] and usages == [usage]

    def over_budget():
        raise RuntimeError("cap reached")

    with pytest.raises(RuntimeError, match="cap reached"):              # not turned into verdict "error"
        ev.chat_judge(create, before_call=over_budget)("q", "g", "a")
    assert order == ["check", "call"]                                   # and no request was made


def test_chat_judge_retries_when_reasoning_eats_the_budget():
    calls = []

    def create(**kw):
        calls.append(kw["max_completion_tokens"])
        if len(calls) == 1:                       # empty content, cut off while reasoning
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=""), finish_reason="length")])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"verdict": "pass"}'),
                                                        finish_reason="stop")])

    assert ev.chat_judge(create, model="m", retries=1)("q", "g", "a")["verdict"] == "pass"
    assert calls == [ev.JUDGE_MAX_TOKENS] * 2


# ---- grounding ---------------------------------------------------------------

KNOWN = "other bets waymo isomorphic labs autonomous transportation and internet services. google cloud platform. apple services"


@pytest.mark.parametrize("answer,expected", [
    ("Revenues come chiefly from Waymo's ride-hailing, plus internet services such as Fiber/Verily-type offerings.", ["fiber", "verily"]),
    ("Waymo and Isomorphic Labs are named; FY2025 revenue was $1.5 billion.", []),
    ("- Caveat from the same table.\nFormulas: growth = a / b. Source: Google Cloud Platform.", []),   # line-initial and generic
    ("Figures in millions of USD from the filing (Google Cloud).", []),
    ("Tesla is not included, so there is no Tesla revenue data to report.", []),                    # named in the question
])
def test_unsupported_terms_flags_names_absent_from_question_and_sources(answer, expected):
    assert ev.unsupported_terms(answer, "What was Tesla's revenue?", KNOWN) == expected


def test_known_text_reads_chunks_and_database_names(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text(json.dumps({"text": "Other Bets includes Waymo."}) + "\n" + json.dumps({"text": "Second chunk"}) + "\n")
    import sqlite3
    db = tmp_path / "f.db"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE companies (ticker TEXT, name TEXT)"); con.execute("INSERT INTO companies VALUES ('AAPL', 'Apple Inc.')")
        con.execute("CREATE TABLE segment_revenue (segment_name TEXT)"); con.execute("INSERT INTO segment_revenue VALUES ('Intelligent Cloud')")
        con.execute("CREATE TABLE geographic_revenue (region TEXT)"); con.execute("INSERT INTO geographic_revenue VALUES ('Greater China')")
    known = ev.known_text(chunks, db)
    assert "waymo" in known and "second chunk" in known and "apple inc." in known and "intelligent cloud" in known and "greater china" in known
    assert "spy" not in known and ev.unsupported_terms("Apple did worse than SPY that year.", "How did Apple do?", known) == ["spy"]
    with sqlite3.connect(db) as con:                          # a dataset with share prices: its tickers are names the agent read
        con.execute("CREATE TABLE prices_daily (ticker TEXT, date TEXT)"); con.execute("INSERT INTO prices_daily VALUES ('SPY', '2026-12-21')")
    assert ev.unsupported_terms("Apple did worse than SPY that year.", "How did Apple do?", ev.known_text(chunks, db)) == []


def test_evaluate_lists_unsupported_terms_per_run_when_known_text_is_given():
    answer_fn = lambda q: make_result("Apple's revenue was $416.2 billion in FY2025, like Verily's.", sql=True)
    report = ev.evaluate(KEY[:1], answer_fn, runs=2, known="apple revenue fy2025 billion")
    row = report["questions"][0]
    assert row["runs"][0]["unsupported_terms"] == ["verily"] and row["runs_with_unsupported_terms"] == 2
    assert report["summary"]["runs_with_unsupported_terms"] == 2 and "verily" in ev.render_summary(report)
    report = ev.evaluate(KEY[:1], answer_fn, runs=1)
    assert report["questions"][0]["runs"][0]["unsupported_terms"] is None and report["summary"]["runs_with_unsupported_terms"] is None


# ---- routing and retrieval ---------------------------------------------------

def test_routing_uses_the_evidence_the_run_produced():
    assert ev.modalities_used(make_result("a", sql=True, filings=[("AAPL", 2025, "24-25")])) == {"sql", "pdf"}
    assert ev.routing_ok(make_result("a", sql=True), ["sql"]) and not ev.routing_ok(make_result("a", sql=True), ["sql", "pdf"])
    assert ev.routing_ok(make_result("a", sql=False), [])


def test_retrieval_hit_needs_every_group_and_the_right_filing():
    both = [[("GOOGL", 2025, 31, 32)], [("GOOGL", 2025, 36, 37)]]
    assert ev.retrieval_hit(make_result("a", filings=[("GOOGL", 2025, "30-31"), ("GOOGL", 2025, "36-37")]), both)
    assert not ev.retrieval_hit(make_result("a", filings=[("GOOGL", 2025, "36-37")]), both)          # one group missing
    assert not ev.retrieval_hit(make_result("a", filings=[("GOOGL", 2024, "31-32"), ("GOOGL", 2024, "36")]), both)  # wrong year
    any_of = [[("MSFT", 2025, 3, 5), ("MSFT", 2025, 78, 79)]]
    assert ev.retrieval_hit(make_result("a", filings=[("MSFT", 2025, "79-80")]), any_of)
    assert not ev.retrieval_hit(make_result("a", filings=[("MSFT", 2025, "40")]), any_of)
    assert ev.retrieval_hit(make_result("a"), None) is None and ev.retrieval_hit(make_result("a"), []) is None


def test_evaluate_reads_expected_pages_from_the_item_when_the_table_has_none():
    item = {"id": "x_007", "tier": 1, "evaluation": "fuzzy_numeric", "required_modalities": ["pdf"],
            "question": "YouTube growth?", "gold_answer": "about 11.7%", "gold_answer_numeric": 11.7,
            "expected_pages": [[["GOOGL", 2025, 36, 37]]]}
    hit = lambda q: make_result("It grew 11.7%.", sql=False, filings=[("GOOGL", 2025, "36-37")])
    miss = lambda q: make_result("It grew 11.7%.", sql=False, filings=[("GOOGL", 2025, "31-32")])
    assert ev.evaluate([item], hit, runs=1)["questions"][0]["retrieval_hits"] == 1
    assert ev.evaluate([item], miss, runs=1)["questions"][0]["retrieval_hits"] == 0
    assert ev.evaluate([{**item, "expected_pages": []}], hit, runs=1)["questions"][0]["retrieval_hits"] is None


def test_expected_pages_cover_every_pdf_question_in_the_key():
    assert set(ev.EXPECTED_PAGES) == {"q_006", "q_012", "q_014", "q_017", "q_025"}
    for groups in ev.EXPECTED_PAGES.values():
        for group in groups:
            for company, year, first, last in group:
                assert company in ev.COMPANY_ALIASES and year in (2024, 2025) and 1 <= first <= last


# ---- judge checks ------------------------------------------------------------

def test_corrupt_flips_directions_doubles_numbers_and_drops_half_the_clauses():
    text = ev.corrupt("Revenue increased 15.1% from $350.0B. Alphabet had the fastest growth.")
    assert "decreased" in text and "30.2%" in text and "$700.0B" in text and "Alphabet" not in text
    themes = ev.corrupt("Risks include: reliance on single sources; third-party manufacturers; disruptions; and concentration.")
    assert "single sources" in themes and "concentration" not in themes


def test_judge_sanity_counts_gold_passes_and_corrupted_fails():
    def judge(question, gold, answer):
        return {"verdict": "pass" if answer == gold else "fail"}
    report = ev.judge_sanity(KEY, judge)
    assert report == {"judged": 1, "gold_passes": 1, "corrupted_fails": 1, "failures": []}
    lenient = lambda q, g, a: {"verdict": "pass"}
    assert ev.judge_sanity(KEY, lenient)["failures"] == ["q_012: the corrupted answer was judged pass"]


def test_judge_sanity_covers_a_decline_question_that_carries_example_answers():
    item = {"id": "n_x", "question": "q", "evaluation": "declines", "gold_answer": "not in the data",
            "forbidden_numeric": [], "sanity_answers": {"pass": "It is not in the data.", "fail": "It was $5.0 billion."}}
    strict = lambda q, g, a: {"verdict": "fail" if "$" in a else "pass"}
    assert ev.judge_sanity([item], strict) == {"judged": 1, "gold_passes": 1, "corrupted_fails": 1, "failures": []}
    lenient = lambda q, g, a: {"verdict": "pass"}
    assert ev.judge_sanity([item], lenient)["failures"] == ["n_x: the example with a made-up figure was judged pass"]


# ---- runner ------------------------------------------------------------------

ANSWERS = {
    "q_001": ["Apple's revenue was $416.2 billion in FY2025.", "Apple's revenue was $416.2 billion in FY2025.",
              "Apple's revenue was $391.0 billion in FY2024."],                       # one wrong run
    "q_008": ["51.3% of Microsoft's revenue came from the United States."] * 3,
    "q_018": ["GOOGL has the highest current ratio at 2.01."] * 3,
    "q_012": ["Decreased 3.8% because of lower iPhone sales."] * 3,
}


def scripted_answer_fn():
    counters = {}

    def answer(question):
        qid = next(item["id"] for item in KEY if item["question"] == question)
        run = counters[qid] = counters.get(qid, 0) + 1
        filings = [("AAPL", 2025, "24-25")] if qid == "q_012" else ()
        return make_result(ANSWERS[qid][run - 1], sql=True, filings=filings, elapsed=run, tokens=(1000 * run, 50))
    return answer


def test_evaluate_scores_every_run_and_aggregates():
    judge = lambda q, g, a: {"verdict": "pass", "missing": [], "contradictions": []}
    second = lambda q, g, a: {"verdict": "fail", "missing": ["x"], "contradictions": []}
    progress = []
    report = ev.evaluate(KEY, scripted_answer_fn(), judge, runs=3, second_judge=second,
                         on_progress=lambda qid, rec: progress.append((qid, rec["run"], rec["passed"])))
    rows = {r["id"]: r for r in report["questions"]}
    assert rows["q_001"]["passes"] == 2 and rows["q_001"]["consistent"] is False
    assert rows["q_008"]["passes"] == 3 and rows["q_018"]["passes"] == 3 and rows["q_012"]["passes"] == 3
    assert rows["q_001"]["retrieval_hits"] is None and rows["q_012"]["retrieval_hits"] == 3
    assert rows["q_012"]["routing_passes"] == 3 and rows["q_001"]["routing_passes"] == 3
    assert rows["q_001"]["mean_elapsed"] == 2.0 and rows["q_001"]["max_elapsed"] == 3 and rows["q_001"]["mean_tokens"] == 2050
    assert rows["q_012"]["runs"][0]["second_judge_passed"] is False and "second_judge_passed" not in rows["q_001"]["runs"][0]
    assert rows["q_001"]["runs"][0]["finish_reasons"] == ["stop"]
    assert progress[:3] == [("q_001", 1, True), ("q_001", 2, True), ("q_001", 3, False)] and len(progress) == 12
    s = report["summary"]
    assert s["passes"] == "11/12" and s["pass_rate"] == 0.917 and s["all_runs_passed"] == 3 and s["consistent"] == 3
    assert s["by_tier"] == {"1": "5/6", "2": "6/6"} and s["by_evaluation"]["llm_judge"] == "3/3"
    assert s["routing"] == "12/12" and s["retrieval"] == "3/3" and s["judge_agreement"] == 0.0
    assert s["total_tokens"] == 4 * (1050 + 2050 + 3050)
    json.dumps(report)                                                           # serialisable as written


def test_render_summary_lists_the_table_and_the_failed_runs():
    report = ev.evaluate(KEY, scripted_answer_fn(), lambda q, g, a: {"verdict": "pass"}, runs=3)
    report["judge_sanity"] = {"judged": 1, "gold_passes": 1, "corrupted_fails": 1, "failures": []}
    text = ev.render_summary(report)
    assert text.startswith("# Dev-set evaluation") and "| q_001 | 1 | fuzzy_numeric | sql | 2/3 |" in text
    assert "Failed runs:" in text and "q_001 run 3" in text and "n/a" in text and "Judge sanity" in text


def test_summarise_handles_an_empty_report():
    assert ev.summarise([], 3)["pass_rate"] is None
