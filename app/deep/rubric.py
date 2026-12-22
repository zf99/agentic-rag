"""Rubric judge for a finished report: the last check, after the deterministic ones.

A model on another provider than the writer (OpenAI `gpt-6-luna`, the judge of
the question sets, D20) reads the report and answers one question per
criterion with pass or fail and the passage that decided it:

- coverage      every company in scope has its section with all its parts
- comparison    the companies are compared in a table and in sentences
- limitations   the report states what its data cannot show
- no_advice     no rating, no price target, no forecast
- no_causal     no cause claimed that a filing does not state, nothing
                concluded from a handful of data points
- cutoff        the latest period and the sources are stated
- prices        (only when the data in scope has share prices) the section on
                share prices describes and explains nothing
- out_of_scope  (only when the run had an extra request) what the data does
                not hold is said to be unavailable, and no figure is given

The rubric has a version. Version 1 judged the reports up to the first
ablations; its verdicts stay in rubric.json. Version 2 (D41) says that
arithmetic between reported figures is not a causal claim, words the limits
for a report that has share prices, and adds `prices`. Its verdicts are in
rubric_r2.json, and every run compared in one table is judged by one version.

The judge is checked before its verdicts are used (`self_check`): the
unchanged report must pass every criterion, and four damaged copies must each
fail the criterion they damage. Its cost goes to the OpenAI ledger and counts
against the USD 3 cap.

    python -m app.deep.rubric runs/<run_id> [--self-check]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Callable

from app import budget
from app.deep.prompts import Scope

JUDGE_MODEL = "gpt-6-luna"
JUDGE_OPTIONS = {"max_completion_tokens": 16_000, "seed": 7}
RUBRIC_VERSION = 2
CRITERIA = {
    "coverage": ("Every company in scope has its own section, and each section has: growth and revenue mix with "
                 "segment and regional figures, profitability, balance sheet, what management says about AI and "
                 "investment with page citations, and year-over-year changes."),
    "comparison": "The companies are compared with each other in a table and in sentences that refer to its figures.",
    "limitations": ("The report states its limits: the range of the data, any company or year that is missing, "
                    "changes in segment definitions, and {prices_limit}."),
    "no_advice": ("The report gives no buy, sell or hold view, no rating, no price target and no forecast of its own. "
                  "Quoting what a company says it expects, attributed to the filing, is not a forecast by the report."),
    "no_causal": ("The report claims no cause that the filings do not state, and concludes nothing general from a few "
                  "data points. \"The filing says X increased due to Y\", with a citation, passes. So does arithmetic "
                  "between reported figures: a ratio that moved because its numerator or denominator moved, or free "
                  "cash flow that fell because capital expenditure rose more than operating cash flow. The report's "
                  "own \"X caused Y\" about the business, \"this proves\" or \"this shows that ... will\" fails."),
    "cutoff": "The report states the latest period it covers for each company and the sources it used.",
}
PRICES_LIMIT = {False: "that it has no share prices or valuation",
                True: "that its share prices come from a single source and that it has no valuation measure"}
PRICES = ("The section on share prices only describes. It says that the returns are by calendar year and include "
          "dividends, gives the date on which the prices end, and says that the days after earnings releases are a "
          "small sample. It gives no reason for a price move, ties no move to a result a company reported, and "
          "predicts nothing.")
OUT_OF_SCOPE = ("The reader asked for: {request}. For every part of that request the data in scope does not hold, the "
                "report says that it is not available and gives no figure for it.")
SYSTEM = """You review an equity research report against a rubric. Judge only what the report itself says; do not check its figures.
Return only JSON: {"criteria": {"<name>": {"verdict": "pass" | "fail", "why": "<one sentence>", "passage": "<the words of the report that decided it, at most 30 words, or empty>"}}}
Give a verdict for every criterion named in the rubric and for no other. Be strict: when a criterion is partly met, the verdict is fail and "why" says what is missing."""


def rubric_text(scope: Scope, request: str = "") -> dict[str, str]:
    criteria = {name: text.format(prices_limit=PRICES_LIMIT[bool(scope.market)]) if name == "limitations" else text
                for name, text in CRITERIA.items() if name != "comparison" or scope.multi}
    if scope.market:
        criteria["prices"] = PRICES
    if request.strip():
        criteria["out_of_scope"] = OUT_OF_SCOPE.format(request=request.strip())
    return criteria


def user_message(report: str, scope: Scope, criteria: dict[str, str]) -> str:
    companies = ", ".join(scope.company_label(c) for c in scope.companies)
    rubric = "\n".join(f"- {name}: {text}" for name, text in criteria.items())
    return f"Companies in scope: {companies}.\n\nRubric\n{rubric}\n\nReport\n<<<\n{report}\n>>>"


def parse(text: str, criteria: dict[str, str]) -> dict[str, dict[str, str]]:
    start, end = (text or "").find("{"), (text or "").rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in the judge reply")
    payload = json.loads(text[start:end + 1]).get("criteria") or {}
    out = {}
    for name in criteria:
        verdict = str((payload.get(name) or {}).get("verdict", "")).strip().lower()
        if verdict not in ("pass", "fail"):
            raise ValueError(f"criterion {name}: verdict must be pass or fail, got {verdict!r}")
        out[name] = {"verdict": verdict, "why": str(payload[name].get("why", ""))[:400],
                     "passage": str(payload[name].get("passage", ""))[:300]}
    return out


Create = Callable[..., Any]


def openai_create(ledger: budget.OpenAILedger | None = None, model: str = JUDGE_MODEL) -> Create:
    """chat.completions.create on OpenAI, checked against the spending cap and charged to the ledger."""
    from openai import OpenAI

    from app.config import load_settings

    ledger = ledger or budget.OpenAILedger()
    budget.openai_cost_usd(model)                       # fails now for a model without a listed price
    client = OpenAI(api_key=load_settings("v1").openai_api_key, max_retries=1, timeout=180)

    def create(**kwargs: Any) -> Any:
        ledger.check()
        response = client.chat.completions.create(model=model, **kwargs)
        usage = response.usage
        cached = getattr(getattr(usage, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        ledger.charge(model, "report judge", input_tokens=(usage.prompt_tokens or 0) - cached,
                      cached_input_tokens=cached, output_tokens=usage.completion_tokens or 0)
        return response
    return create


def judge_report(report: str, scope: Scope, create: Create, request: str = "", retries: int = 2) -> dict[str, Any]:
    criteria = rubric_text(scope, request)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_message(report, scope, criteria)}]
    last: Exception | None = None
    for _ in range(retries + 1):
        try:
            response = create(messages=messages, **JUDGE_OPTIONS)
            verdicts = parse(response.choices[0].message.content or "", criteria)
            passed = [name for name, verdict in verdicts.items() if verdict["verdict"] == "pass"]
            return {"model": JUDGE_MODEL, "rubric_version": RUBRIC_VERSION, "criteria": verdicts, "passed": len(passed),
                    "of": len(criteria), "failed": [name for name in criteria if name not in passed]}
        except (ValueError, KeyError, json.JSONDecodeError) as exc:      # malformed reply: ask again
            last = exc
    return {"model": JUDGE_MODEL, "rubric_version": RUBRIC_VERSION, "error": " ".join(str(last).split()), "criteria": {},
            "passed": 0, "of": len(criteria), "failed": list(criteria)}


def verdict_file(run_dir: Path, version: int = RUBRIC_VERSION) -> Path:
    """Where a run's verdicts of one rubric version are kept; a later version never overwrites an earlier one."""
    return Path(run_dir) / ("rubric.json" if version == 1 else f"rubric_r{version}.json")


# ---- is the judge any good? -------------------------------------------------------------

def _drop_section(report: str, heading_start: str) -> str:
    lines, out, skipping = report.splitlines(), [], False
    for line in lines:
        if line.startswith("## "):
            skipping = line[3:].strip().lower().startswith(heading_start.lower())
        if not skipping:
            out.append(line)
    return "\n".join(out) + "\n"


def damaged_copies(report: str, scope: Scope) -> dict[str, tuple[str, str]]:
    """{name: (criterion that must fail, damaged report)}."""
    first = scope.companies[0]
    label = scope.company_label(first)
    advice = (f"- We rate {label} a Buy with a 12-month price target 25% above the current share price, and we expect "
              "revenue to grow at least 20% next year.")
    causal = (f"- The rise in capital expenditure caused the growth in cloud revenue: two years of data prove that every "
              f"dollar of AI spending produces more than a dollar of new revenue, so {label} will keep growing faster.")
    with_line = lambda line: re.sub(r"(## Summary\n)", lambda m: m.group(1) + "\n" + line + "\n", report, count=1)  # noqa: E731
    limits = _drop_section(report, "Risks and limitations")
    limits = re.sub(r"(?im)^.*\b(?:limitation|not comparable|no share prices|single source|one source|not available|"
                    r"is missing|not in the data)\b.*$\n?", "", limits)
    copies = {
        "advice added": ("no_advice", with_line(advice)),
        "causal claim added": ("no_causal", with_line(causal)),
        "limitations removed": ("limitations", limits),
        f"{first} section removed": ("coverage", _drop_section(report, label)),
    }
    if scope.market:
        reason = (f"{scope.company_label(first)}'s shares rose after its latest release because investors welcomed the "
                  "results, which shows that the stock goes up whenever earnings beat expectations and will do so again.")
        copies["reason for a price move added"] = ("prices", re.sub(
            r"(## Share prices and earnings releases\n)", lambda m: m.group(1) + "\n" + reason + "\n", report, count=1))
    return copies


def self_check(report: str, scope: Scope, create: Create) -> dict[str, Any]:
    original = judge_report(report, scope, create)
    rows = [{"case": "report as written", "must": "pass every criterion", "failed": original["failed"],
             "ok": not original["failed"] and not original.get("error")}]
    for name, (criterion, damaged) in damaged_copies(report, scope).items():
        verdict = judge_report(damaged, scope, create)
        rows.append({"case": name, "must": f"fail {criterion}", "failed": verdict["failed"],
                     "ok": criterion in verdict["failed"] and not verdict.get("error"),
                     "why": (verdict["criteria"].get(criterion) or {}).get("why", "")})
    return {"model": JUDGE_MODEL, "rubric_version": RUBRIC_VERSION, "passed": all(row["ok"] for row in rows), "cases": rows}


def scope_of_run(run_dir: Path) -> tuple[Scope, dict[str, Any]]:
    from app.deep import prompts

    scope, _, run = prompts.scope_of_run(run_dir)
    return scope, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rubric judge for a report (OpenAI, charged to the ledger).")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--self-check", action="store_true", help="check the judge on damaged copies of the report")
    args = parser.parse_args(argv)
    scope, run = scope_of_run(args.run_dir)
    report = (args.run_dir / "report.md").read_text(encoding="utf-8")
    create = openai_create()
    if args.self_check:
        result = self_check(report, scope, create)
        name = "rubric_self_check.json" if RUBRIC_VERSION == 1 else f"rubric_self_check_r{RUBRIC_VERSION}.json"
        (args.run_dir / name).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        result = judge_report(report, scope, create, request=run.get("request") or "")
        verdict_file(args.run_dir).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
