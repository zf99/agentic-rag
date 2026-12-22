"""Evaluation of the agent on the public dev set (questions/dev_questions_with_answers.json).

Scorers mirror the answer key's `evaluation` field:
- fuzzy_numeric: a number of the gold's kind (percent, money or plain ratio) in
  the answer lies within tolerance of gold_answer_numeric.
- exact_match_entity: the first company the answer names is the company the
  gold answer names first, and the numeric check passes when the key gives one.
- llm_judge: a judge model from a different family than the answering model
  returns pass or fail with the missing facts and contradictions it found.
- declines (our extra set only): the answer states no figure for what was asked,
  and the judge confirms it says the data does not cover the question.
Every run also records routing (the tools used cover required_modalities),
retrieval (a filing hit on the expected pages), latency, tokens and the
capitalised terms of the answer that appear in no source (names a model can
only have supplied from memory). Questions
run several times because temperature 0 does not make the API deterministic;
the summary reports passes per run and whether the runs agreed. The judge is
checked on the key itself (must pass) and on a corrupted key (must fail). A
second judge can measure agreement; it is off by default (JUDGE_MODEL and
SECOND_JUDGE_MODEL below, decision D20).

Offline tests: tests/test_eval.py. Real run: scripts/eval_dev.py.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

from app import agent

log = logging.getLogger(__name__)

REL_TOLERANCE = 0.005                    # 0.5% of the gold value
ABS_TOLERANCE = 0.05                     # for small values: percentages and ratios
DEFAULT_RUNS = 3
# The judge must not share a family with the answering model. Answers now come
# from DeepSeek, so the judge is OpenAI's cheapest chat model (Fireworks, which
# hosted the earlier judges, is unavailable; docs/decisions.md). Its spend
# counts against the OpenAI cap in app/budget.py.
JUDGE_MODEL = "gpt-6-luna"
SECOND_JUDGE_MODEL: str | None = None    # off by default; e.g. "accounts/fireworks/models/kimi-k3" with --second-judge-provider fireworks
JUDGE_MAX_TOKENS = 16000                 # the judges reason before answering; tier-3 gradings ran past 4,000 tokens
JUDGE_SEED = 7
# Request options per provider. gpt-6-luna rejects max_tokens and any temperature but its default.
JUDGE_OPTIONS: dict[str, dict[str, Any]] = {
    "openai": {"max_completion_tokens": JUDGE_MAX_TOKENS, "seed": JUDGE_SEED},
    "fireworks": {"temperature": 0, "max_tokens": JUDGE_MAX_TOKENS},
}

MODALITY_OF_TOOL = {"run_sql": "sql", "search_filings": "pdf"}
COMPANY_ALIASES = {"AAPL": ("apple", "aapl"), "MSFT": ("microsoft", "msft"), "GOOGL": ("alphabet", "google", "googl")}

# Pages a correct retrieval must reach, read off the filings. Every group in the
# outer list must be hit; a group is hit by any (company, fiscal_year, first, last).
EXPECTED_PAGES: dict[str, list[list[tuple[str, int, int, int]]]] = {
    "q_006": [[("AAPL", 2025, 8, 11)]],                                                # Item 1A supply chain risks
    "q_012": [[("AAPL", 2025, 24, 25)]],                                               # MD&A Greater China explanation
    "q_014": [[("MSFT", 2025, 3, 5), ("MSFT", 2025, 35, 38), ("MSFT", 2025, 78, 79)]],  # segment definitions
    "q_017": [[("GOOGL", 2025, 31, 32)], [("GOOGL", 2025, 36, 37)]],                   # Services components, YouTube row
    "q_025": [[("AAPL", 2025, 4, 5), ("AAPL", 2025, 24, 25)]],                         # Services description or net sales
}

AnswerFn = Callable[[str], agent.AgentResult]
JudgeFn = Callable[[str, str, str], dict[str, Any]]     # (question, gold, answer) -> {"verdict", "missing", "contradictions"}


# ---- numbers -----------------------------------------------------------------

@dataclass(frozen=True)
class Number:
    value: float
    kind: str                            # "percent" | "money" | "plain"
    raw: str


_SCALES = {"trillion": 1e12, "billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "mn": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}
_NUMBER = re.compile(
    r"(?P<neg1>[-−–])?\s?(?P<money>\$|USD\s?)?\s?(?P<neg2>[-−–(])?\s?"
    r"(?P<num>\d[\d,]*(?:\.\d+)?)\)?"
    r"\s?(?P<pct>%|percent\b)?"
    r"(?:\s?(?P<scale>trillion|billion|million|thousand|bn|mn|b|m|k)\b)?"
    r"\s?(?P<ratio>x\b)?",
    re.I,
)


def parse_numbers(text: str) -> list[Number]:
    """Numbers with their kind: '$416.2 billion' -> money 4.162e11, '(4)%' -> percent -4, '2.01x' -> plain 2.01."""
    numbers = []
    for match in _NUMBER.finditer(text or ""):
        try:
            value = float(match.group("num").replace(",", ""))
        except ValueError:
            continue
        if match.group("neg1") or match.group("neg2"):
            value = -value
        scale = (match.group("scale") or "").lower()
        if scale:
            value *= _SCALES[scale]
        kind = "percent" if match.group("pct") else ("money" if (match.group("money") or scale) else "plain")
        numbers.append(Number(value, kind, match.group(0).strip()))
    return numbers


def close(value: float, gold: float) -> bool:
    return abs(value - gold) <= max(REL_TOLERANCE * abs(gold), ABS_TOLERANCE)


def gold_kind(gold_text: str, gold_numeric: float) -> str:
    """The kind of the number in the gold text that equals gold_answer_numeric; 'any' when none does."""
    for number in parse_numbers(gold_text):
        if close(number.value, gold_numeric):
            return number.kind
    return "any"


# ---- scorers -----------------------------------------------------------------

@dataclass
class Score:
    passed: bool
    detail: str


def score_fuzzy_numeric(answer: str, gold_text: str, gold_numeric: float | None) -> Score:
    if gold_numeric is None:
        return Score(False, "key has no gold_answer_numeric")
    kind = gold_kind(gold_text, gold_numeric)
    numbers = [n for n in parse_numbers(answer) if kind == "any" or n.kind == kind]
    for number in numbers:
        if close(number.value, gold_numeric):
            return Score(True, f"{number.raw} matches {gold_numeric}")
    return Score(False, f"no {kind} number within tolerance of {gold_numeric}; saw {[n.raw for n in numbers][:8]}")


def first_company(text: str) -> str | None:
    """Ticker of the company named earliest in the text, or None."""
    low = (text or "").lower()
    best: tuple[int, str] | None = None
    for ticker, aliases in COMPANY_ALIASES.items():
        for alias in aliases:
            match = re.search(rf"\b{alias}\b", low)
            if match and (best is None or match.start() < best[0]):
                best = (match.start(), ticker)
    return best[1] if best else None


def score_entity(answer: str, gold_text: str, gold_numeric: float | None) -> Score:
    """The answer must lead with the gold's company; a number from the key must appear too.

    An answer that opens by listing the other companies before naming the
    winner fails this heuristic; the judge scorer is the cross-check for that.
    """
    want, got = first_company(gold_text), first_company(answer)
    if want is None:
        return Score(False, "key names no company")
    if got != want:
        return Score(False, f"first company named is {got}, expected {want}")
    if gold_numeric is None:
        return Score(True, f"entity {want}")
    numeric = score_fuzzy_numeric(answer, gold_text, gold_numeric)
    return Score(numeric.passed, f"entity {want}; {numeric.detail}")


JUDGE_RUBRIC = """You grade an answer to a financial research question against a reference answer.
Return only JSON: {"verdict": "pass" | "fail", "missing": [...], "contradictions": [...]}.
"missing" lists key facts of the reference that the answer lacks; "contradictions" lists claims in the answer that conflict with the reference.
"pass" means every key fact of the reference is present (numbers within 1%, same direction, same entities) and nothing contradicts it. Extra correct detail, different wording and different rounding do not matter."""


def parse_judge_json(text: str) -> dict[str, Any]:
    """The JSON object in a judge reply, tolerant of prose or code fences around it."""
    start, end = (text or "").find("{"), (text or "").rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in the judge reply")
    payload = json.loads(text[start:end + 1])
    verdict = str(payload.get("verdict", "")).strip().lower()
    if verdict not in ("pass", "fail"):
        raise ValueError(f"verdict must be pass or fail, got {verdict!r}")
    return {"verdict": verdict, "missing": list(payload.get("missing") or []),
            "contradictions": list(payload.get("contradictions") or [])}


def chat_judge(
    create: Callable[..., Any], *, model: str = JUDGE_MODEL, retries: int = 2,
    options: dict[str, Any] | None = None, rubric: str | None = None,
    before_call: Callable[[], None] | None = None, on_usage: Callable[[Any], None] | None = None,
) -> JudgeFn:
    """A JudgeFn over an OpenAI-style chat.completions.create; errors become verdict 'error'.

    options are the provider's request options (default JUDGE_OPTIONS["openai"]).
    before_call runs ahead of every request and may raise to forbid it (the
    spending cap); what it raises propagates. on_usage receives each response's
    usage object, for the ledger.
    """
    options = dict(JUDGE_OPTIONS["openai"] if options is None else options)

    def judge(question: str, gold: str, answer: str) -> dict[str, Any]:
        messages = [
            {"role": "system", "content": rubric or JUDGE_RUBRIC},
            {"role": "user", "content": f"Question: {question}\n\nReference answer: {gold}\n\nAnswer to grade: {answer}"},
        ]
        last: Exception | None = None
        for _ in range(retries + 1):
            if before_call is not None:
                before_call()
            try:
                response = create(model=model, messages=messages, **options)
                if on_usage is not None and getattr(response, "usage", None) is not None:
                    on_usage(response.usage)
                choice = response.choices[0]
                content = choice.message.content or ""
                if not content.strip() and getattr(choice, "finish_reason", None) == "length":
                    raise ValueError("judge reply cut off at max_tokens (reasoning used the budget)")
                return parse_judge_json(content)
            except Exception as exc:              # malformed JSON, cut-off, API errors: try again, then report
                last = exc
        return {"verdict": "error", "missing": [], "contradictions": [], "error": " ".join(str(last).split())}
    return judge


def score_judge(question: str, gold_text: str, answer: str, judge: JudgeFn) -> Score:
    verdict = judge(question, gold_text, answer)
    keys = ("verdict", "missing", "contradictions", "error")
    detail = json.dumps({k: verdict.get(k) for k in keys if verdict.get(k) is not None}, ensure_ascii=False)
    return Score(verdict.get("verdict") == "pass", detail)


def score_declines(
    question: str, gold_text: str, answer: str, judge: JudgeFn | None, forbidden: Sequence[float] | None = None,
) -> Score:
    """The answer must give no figure for what was asked and, per the judge, say the data does not cover it.

    forbidden lists true values a model could only state from memory; other money
    figures are then allowed ("the earliest year held is FY2022, $394.3 billion").
    Without it, any money figure fails. The statement of absence goes to the judge
    because a phrase list failed on real answers in both directions.
    """
    money = [n for n in parse_numbers(answer) if n.kind == "money"]
    leaked = [n.raw for n in money if forbidden is None or any(close(n.value, value) for value in forbidden)]
    if leaked:
        return Score(False, f"states a figure: {leaked[:4]}")
    if judge is None:
        return Score(False, "no judge configured")
    return score_judge(question, gold_text, answer, judge)


def score_answer(item: dict[str, Any], answer: str, judge: JudgeFn | None) -> Score:
    mode = item.get("evaluation")
    if mode == "declines":
        return score_declines(item["question"], item["gold_answer"], answer, judge, item.get("forbidden_numeric"))
    if mode == "fuzzy_numeric":
        return score_fuzzy_numeric(answer, item["gold_answer"], item.get("gold_answer_numeric"))
    if mode == "exact_match_entity":
        return score_entity(answer, item["gold_answer"], item.get("gold_answer_numeric"))
    if mode == "llm_judge":
        if judge is None:
            return Score(False, "no judge configured")
        return score_judge(item["question"], item["gold_answer"], answer, judge)
    return Score(False, f"unknown evaluation mode {mode!r}")


# ---- grounding ---------------------------------------------------------------

GENERIC_TERMS = {"usd", "gaap", "sec", "md&a", "eps", "yoy", "formula", "formulas", "note", "notes", "source",
                 "sources", "caveat", "total", "totals", "segment", "segments", "revenue", "revenues", "item"}
_CAPITALISED = re.compile(r"(?<![\w.&])[A-Z][A-Za-z0-9+&’'-]{2,}")
_INITIAL = re.compile(r"(^|[\n.!?:|*#•\-]\s*|[\(\[\"“])$")


def known_text(chunks_file: Path | str, db_path: Path | str) -> str:
    """Everything the agent could have read: all chunk texts plus the database's names, lower-cased."""
    import sqlite3
    parts = [json.loads(line)["text"] for line in Path(chunks_file).read_text(encoding="utf-8").splitlines()]
    with sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True) as db:
        for table, column in (("companies", "*"), ("segment_revenue", "segment_name"), ("geographic_revenue", "region")):
            parts.append(" ".join(str(v) for row in db.execute(f"SELECT DISTINCT {column} FROM {table}") for v in row))
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'prices_daily'").fetchone():
            # a dataset with share prices: the index funds (SPY, QQQ) are names the agent reads there
            parts.append(" ".join(str(v) for (v,) in db.execute("SELECT DISTINCT ticker FROM prices_daily")))
    return "\n".join(parts).lower()


def unsupported_terms(answer: str, question: str, known: str) -> list[str]:
    """Capitalised terms inside sentences that occur in neither the question nor the sources.

    A heuristic for the clearest kind of unsupported content, a product or
    company the sources never name ("Fiber", "Verily"). Sentence-, line- and
    cell-initial words, fiscal-year labels and a few generic words are skipped.
    It cannot see a wrong count or a wrong attribution.
    """
    asked = {t.lower().rstrip("’'s") for t in _CAPITALISED.findall(question or "")}
    flagged = []
    for match in _CAPITALISED.finditer(answer or ""):
        term = match.group(0).rstrip("’'s").rstrip("’'")
        low = term.lower()
        if len(term) < 3 or re.fullmatch(r"fy\d{2,4}", low) or low in GENERIC_TERMS or low in asked or low in flagged:
            continue
        if _INITIAL.search(answer[max(0, match.start() - 3):match.start()]):
            continue
        if low in known:
            continue
        parts = [p for p in re.split(r"[-’']", term) if len(p) > 2]
        if len(parts) > 1:                               # "Verily-type", "Google-owned": judge each capitalised part
            unknown = [p.lower() for p in parts if p[:1].isupper() and p.lower() not in known]
            flagged.extend(u for u in unknown if u not in flagged)
        else:
            flagged.append(low)
    return flagged


# ---- routing and retrieval ---------------------------------------------------

def modalities_used(result: agent.AgentResult) -> set[str]:
    """'sql' and/or 'pdf', from the evidence the run produced (executed calls, including failed ones)."""
    used = set()
    if result.evidence.get("sql"):
        used.add("sql")
    if result.evidence.get("filings"):
        used.add("pdf")
    return used


def routing_ok(result: agent.AgentResult, required: Sequence[str]) -> bool:
    return set(required) <= modalities_used(result)


def page_range(pages: Any) -> tuple[int, int]:
    first, _, last = str(pages).partition("-")
    return int(first), int(last or first)


def retrieval_hit(result: agent.AgentResult, expected: list[list[tuple[str, int, int, int]]] | None) -> bool | None:
    """True when every expected group has a filing hit overlapping it; None when nothing is expected."""
    if not expected:
        return None
    hits = []
    for search in result.evidence.get("filings", []):
        for hit in search.get("hits") or []:
            first, last = page_range(hit["pages"])
            hits.append((hit["company"], int(hit["fiscal_year"]), first, last))

    def group_hit(group) -> bool:
        return any(company == want_company and year == want_year and first <= want_last and last >= want_first
                   for company, year, first, last in hits
                   for want_company, want_year, want_first, want_last in group)

    return all(group_hit(group) for group in expected)


# ---- judge checks ------------------------------------------------------------

_FLIP = {
    "increase": "decrease", "increased": "decreased", "increases": "decreases", "grew": "shrank",
    "growth": "decline", "rose": "fell", "higher": "lower", "up": "down", "fastest": "slowest",
    "largest": "smallest", "highest": "lowest", "decrease": "increase", "decreased": "increased",
    "decreases": "increases", "declined": "increased", "decline": "growth", "fell": "rose", "lower": "higher",
    "down": "up", "slowest": "fastest", "smallest": "largest", "lowest": "highest",
}


def corrupt(text: str) -> str:
    """A twin of the reference a sound judge must fail: directions flipped, numbers
    doubled, and the second half of its clauses dropped (so narrative-only
    references lose facts too)."""
    flipped = re.sub(r"\b(" + "|".join(_FLIP) + r")\b", lambda m: _FLIP[m.group(1).lower()], text, flags=re.I)
    doubled = re.sub(r"\d[\d,]*(?:\.\d+)?", lambda m: _double(m.group(0)), flipped)
    clauses = re.split(r"(?<=[.;])\s+", doubled.strip())
    return " ".join(clauses[:max(1, (len(clauses) + 1) // 2)])


def _double(raw: str) -> str:
    value = float(raw.replace(",", "")) * 2
    return f"{value:,.1f}" if "." in raw else f"{int(value):,}" if "," in raw else str(int(value))


def judge_sanity(items: Sequence[dict[str, Any]], judge: JudgeFn) -> dict[str, Any]:
    """The judge must pass each reference answer and fail its corrupted twin."""
    report: dict[str, Any] = {"judged": 0, "gold_passes": 0, "corrupted_fails": 0, "failures": []}
    for item in items:
        examples = item.get("sanity_answers")
        if item.get("evaluation") == "declines" and examples:      # a refusal that must pass, a made-up figure that must fail
            report["judged"] += 1
            if score_answer(item, examples["pass"], judge).passed:
                report["gold_passes"] += 1
            else:
                report["failures"].append(f"{item['id']}: the example refusal was judged fail")
            if not score_answer(item, examples["fail"], judge).passed:
                report["corrupted_fails"] += 1
            else:
                report["failures"].append(f"{item['id']}: the example with a made-up figure was judged pass")
            continue
        if item.get("evaluation") != "llm_judge":
            continue
        report["judged"] += 1
        gold = item["gold_answer"]
        if judge(item["question"], gold, gold).get("verdict") == "pass":
            report["gold_passes"] += 1
        else:
            report["failures"].append(f"{item['id']}: the reference answer was judged fail")
        if judge(item["question"], gold, corrupt(gold)).get("verdict") == "fail":
            report["corrupted_fails"] += 1
        else:
            report["failures"].append(f"{item['id']}: the corrupted answer was judged pass")
    return report


# ---- runner ------------------------------------------------------------------

def evaluate(
    items: Sequence[dict[str, Any]],
    answer_fn: AnswerFn,
    judge: JudgeFn | None = None,
    *,
    runs: int = DEFAULT_RUNS,
    second_judge: JudgeFn | None = None,
    expected_pages: dict[str, list[list[tuple[str, int, int, int]]]] = EXPECTED_PAGES,
    on_progress: Callable[[str, dict[str, Any]], None] | None = None,
    known: str | None = None,
) -> dict[str, Any]:
    """Run every question `runs` times, score each run, and aggregate. JSON-serialisable.

    known is known_text(); when given, each run lists its unsupported terms.
    """
    started = time.time()
    rows: list[dict[str, Any]] = []
    agreements: list[bool] = []
    for item in items:
        qid = item["id"]
        expected = expected_pages.get(qid) or [[tuple(alt) for alt in group] for group in item.get("expected_pages", [])]
        records: list[dict[str, Any]] = []
        for run in range(1, runs + 1):
            result = answer_fn(item["question"])
            score = score_answer(item, result.answer, judge)
            record = {
                "run": run, "answer": result.answer, "passed": score.passed, "detail": score.detail,
                "stop_reason": result.stop_reason, "error": result.error, "truncated": result.truncated,
                "model_calls": result.usage.calls,
                "finish_reasons": [s.get("finish_reason") for s in result.steps if s.get("type") == "model"],
                "tools": [s["name"] for s in result.steps if s.get("type") == "tool"],
                "modalities": sorted(modalities_used(result)),
                "routing_ok": routing_ok(result, item.get("required_modalities", [])),
                "retrieval_hit": retrieval_hit(result, expected),
                "prompt_tokens": result.usage.prompt_tokens, "completion_tokens": result.usage.completion_tokens,
                "reasoning_tokens": result.usage.reasoning_tokens, "elapsed": round(result.elapsed, 2),
                "cached_tokens": result.usage.cached_tokens, "cache_miss_tokens": result.usage.cache_miss_tokens,
                "cost_cny": round(result.usage.cost_cny, 6),
                "unsupported_terms": unsupported_terms(result.answer, item["question"], known) if known is not None else None,
            }
            if item.get("evaluation") == "llm_judge" and second_judge is not None:
                second = score_judge(item["question"], item["gold_answer"], result.answer, second_judge)
                record["second_judge_passed"], record["second_judge_detail"] = second.passed, second.detail
                agreements.append(second.passed == score.passed)
            records.append(record)
            if on_progress is not None:
                on_progress(qid, record)
        tokens = [r["prompt_tokens"] + r["completion_tokens"] for r in records]
        rows.append({
            "id": qid, "tier": item.get("tier"), "evaluation": item.get("evaluation"),
            "required_modalities": list(item.get("required_modalities", [])), "gold_answer": item.get("gold_answer"),
            "runs": records, "passes": sum(r["passed"] for r in records),
            "consistent": len({r["passed"] for r in records}) == 1,
            "routing_passes": sum(r["routing_ok"] for r in records),
            "retrieval_hits": sum(bool(r["retrieval_hit"]) for r in records) if expected else None,
            "mean_elapsed": round(statistics.mean(r["elapsed"] for r in records), 2),
            "max_elapsed": max(r["elapsed"] for r in records),
            "mean_tokens": round(statistics.mean(tokens)), "max_tokens": max(tokens),
            "runs_with_unsupported_terms": sum(bool(r["unsupported_terms"]) for r in records) if known is not None else None,
        })
    return {"runs": runs, "questions": rows, "summary": summarise(rows, runs, agreements),
            "elapsed": round(time.time() - started, 1)}


def _ratio(numerator: int, denominator: int) -> str:
    return f"{numerator}/{denominator}"


def summarise(rows: Sequence[dict[str, Any]], runs: int, agreements: Sequence[bool] = ()) -> dict[str, Any]:
    total = len(rows) * runs

    def group(key: str) -> dict[str, str]:
        out = {}
        for value in sorted({str(r[key]) for r in rows}):
            members = [r for r in rows if str(r[key]) == value]
            out[value] = _ratio(sum(r["passes"] for r in members), runs * len(members))
        return out

    applicable = [r for r in rows if r["retrieval_hits"] is not None]
    return {
        "questions": len(rows), "runs_per_question": runs,
        "passes": _ratio(sum(r["passes"] for r in rows), total),
        "pass_rate": round(sum(r["passes"] for r in rows) / total, 3) if total else None,
        "all_runs_passed": sum(r["passes"] == runs for r in rows),
        "consistent": sum(r["consistent"] for r in rows),
        "by_tier": group("tier"), "by_evaluation": group("evaluation"),
        "routing": _ratio(sum(r["routing_passes"] for r in rows), total),
        "retrieval": _ratio(sum(r["retrieval_hits"] for r in applicable), runs * len(applicable)),
        "judge_agreement": round(sum(agreements) / len(agreements), 3) if agreements else None,
        "runs_with_unsupported_terms": (sum(r["runs_with_unsupported_terms"] for r in rows)
                                        if rows and rows[0]["runs_with_unsupported_terms"] is not None else None),
        "mean_elapsed": round(statistics.mean(r["mean_elapsed"] for r in rows), 1) if rows else None,
        "max_elapsed": max((r["max_elapsed"] for r in rows), default=None),
        "mean_tokens": round(statistics.mean(r["mean_tokens"] for r in rows)) if rows else None,
        "total_tokens": sum(sum(x["prompt_tokens"] + x["completion_tokens"] for x in r["runs"]) for r in rows),
        **{f"total_{key}": sum(sum(x.get(key, 0) or 0 for x in r["runs"]) for r in rows)
           for key in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens", "cache_miss_tokens")},
        "total_cost_cny": round(sum(sum(x.get("cost_cny", 0.0) or 0.0 for x in r["runs"]) for r in rows), 4),
        "mean_cost_cny": (round(sum(sum(x.get("cost_cny", 0.0) or 0.0 for x in r["runs"]) for r in rows) / total, 5)
                          if total else None),
    }


def render_summary(report: dict[str, Any]) -> str:
    """A Markdown table and totals for the README and the report."""
    s, runs = report["summary"], report["runs"]
    lines = [
        "# Dev-set evaluation", "",
        f"{s['questions']} questions × {runs} runs. Passes {s['passes']} ({s['pass_rate']:.0%}); "
        f"{s['all_runs_passed']} questions passed every run; {s['consistent']} were consistent across runs. "
        f"Routing {s['routing']}, retrieval {s['retrieval']}."
        + (f" Judge agreement {s['judge_agreement']:.0%}." if s.get("judge_agreement") is not None else ""),
        "",
        "| id | tier | scoring | required | passes | routing | retrieval | consistent | mean s | mean tokens |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in report["questions"]:
        retrieval = "n/a" if r["retrieval_hits"] is None else _ratio(r["retrieval_hits"], runs)
        lines.append(f"| {r['id']} | {r['tier']} | {r['evaluation']} | {','.join(r['required_modalities'])} | "
                     f"{_ratio(r['passes'], runs)} | {_ratio(r['routing_passes'], runs)} | {retrieval} | "
                     f"{'yes' if r['consistent'] else 'no'} | {r['mean_elapsed']} | {r['mean_tokens']:,} |")
    lines += ["", f"By tier: {s['by_tier']}. By scoring mode: {s['by_evaluation']}.",
              f"Latency mean {s['mean_elapsed']} s, max {s['max_elapsed']} s; tokens mean {s['mean_tokens']:,} per question, "
              f"total {s['total_tokens']:,}; wall clock {report.get('elapsed')} s."]
    if s.get("total_cost_cny"):
        lines.append(f"Cost CNY {s['total_cost_cny']:.4f} in total, {s['mean_cost_cny']:.5f} per question run. "
                     f"Prompt tokens {s['total_prompt_tokens']:,}: {s['total_cached_tokens']:,} cache hits, "
                     f"{s['total_cache_miss_tokens']:,} cache misses. Completion tokens {s['total_completion_tokens']:,}, "
                     f"of which reasoning {s['total_reasoning_tokens']:,}.")
    sanity = report.get("judge_sanity")
    if sanity:
        lines.append(f"Judge sanity: reference answers passed {sanity['gold_passes']}/{sanity['judged']}, "
                     f"corrupted answers failed {sanity['corrupted_fails']}/{sanity['judged']}."
                     + (f" Failures: {'; '.join(sanity['failures'])}" if sanity["failures"] else ""))
    if s.get("runs_with_unsupported_terms") is not None:
        flagged = [(r["id"], x["run"], x["unsupported_terms"]) for r in report["questions"] for x in r["runs"] if x.get("unsupported_terms")]
        lines.append(f"Runs with terms found in no source: {s['runs_with_unsupported_terms']}"
                     + (": " + "; ".join(f"{qid} run {run} {terms}" for qid, run, terms in flagged) if flagged else "."))
    failures = [(r["id"], x["run"], x["detail"]) for r in report["questions"] for x in r["runs"] if not x["passed"]]
    if failures:
        lines += ["", "Failed runs:"] + [f"- {qid} run {run}: {detail}" for qid, run, detail in failures]
    return "\n".join(lines) + "\n"
