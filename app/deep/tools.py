"""The Deep Agent's data tools: the two read-only tools of the question-answering
agent wrapped for LangChain, plus a deterministic quotation check.

run_sql and search_filings call the same functions with the same validation,
limits, descriptions and parameter schemas as `app/agent.py` (the SQL policy,
the row cap, the search filters and top_k bounds are untouched). The wrapper
adds one thing: every call is written to the run's evidence log, and the
reply starts with the evidence id, for example `[E012] {...}`.

verify_quote(company, fiscal_year, page, quote) checks, without a model, that
a passage is verbatim on a page of a filing (app/deep/quotes.py).

All three are read-only, and none reaches the network except search_filings'
query embedding, which is cached on disk and charged to the capped ledger.

The tools that work on the run's own draft (check_report, get_evidence,
revise_report) are in app/deep/review.py; they produce no evidence.
"""
from __future__ import annotations

import json
import time
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool

from app.agent import search_executor, sql_executor
from app.config import Settings
from app.coverage import Coverage
from app.deep.evidence import EvidenceLog
from app.deep.limits import identity
from app.deep.quotes import MIN_WORDS, QuoteIndex
from app.tools import pdf_tool, sql_tool

EVIDENCE_NOTE = ("\n\nEvery call is logged as evidence. The reply starts with its evidence id in square brackets, "
                 "for example [E012]; cite that id after every figure you take from the reply.")
SEARCH_EVIDENCE_NOTE = ("\n\nEvery call is logged as evidence and the reply starts with its evidence id, for example "
                        "[E013]. A passage you want to quote must then be confirmed with verify_quote.")
VERIFY_DESCRIPTION = (
    "Check that a quotation is verbatim in a 10-K filing on the page you cite. Deterministic: it compares "
    "your text with the extracted text of the filing (whitespace, quote marks and dashes normalised). "
    f"Give at least {MIN_WORDS} consecutive words copied exactly from a search_filings excerpt; an ellipsis "
    "(...) may join two passages of the same page. The page is the number of the last [p. N] marker before "
    "the passage in the excerpt. The reply starts with an evidence id; put that id after the quotation in "
    "your notes. If verified is false, read the message, fix the text or the page and call again; never "
    "use a quotation that was not verified."
)


def _reply(identifier: str, payload: str) -> str:
    return f"[{identifier}] {payload}"


def build_tools(settings: Settings, coverage: Coverage, evidence: EvidenceLog,
                quote_index: QuoteIndex) -> dict[str, BaseTool]:
    """{'run_sql', 'search_filings', 'verify_quote'} bound to one dataset and one evidence log."""
    sql_spec = sql_tool.sql_tool_spec(sql_tool.build_schema_doc(settings.db_path, coverage))["function"]
    search_spec = pdf_tool.search_tool_spec(coverage)["function"]
    execute_sql = sql_executor(settings.db_path)
    execute_search = search_executor(settings.pdf_dir, settings.index_dir)

    def log(tool: str, args: dict[str, Any], result: dict[str, Any], ok: bool, started: float) -> str:
        agent, task = identity()
        return evidence.record(tool, args, result, ok=ok, agent=agent, task=task, elapsed=time.monotonic() - started)

    def run_sql(sql: str = "", purpose: str = "", **_: Any) -> str:
        started = time.monotonic()
        text = execute_sql({"sql": sql})
        result = json.loads(text)
        identifier = log("run_sql", {"sql": sql, "purpose": purpose}, result, result.get("error") is None, started)
        return _reply(identifier, text)

    def search_filings(query: str = "", company: str | None = None, fiscal_year: int | None = None,
                       section: str | None = None, top_k: int | None = None, **_: Any) -> str:
        started = time.monotonic()
        args = {"query": query, "company": company, "fiscal_year": fiscal_year, "section": section,
                "top_k": pdf_tool.DEFAULT_TOP_K if top_k is None else top_k}
        text = execute_search(args)
        result = json.loads(text)
        identifier = log("search_filings", args, result, result.get("error") is None, started)
        return _reply(identifier, text)

    def verify_quote(company: str = "", fiscal_year: int | None = None, page: int | None = None,
                     quote: str = "", **_: Any) -> str:
        started = time.monotonic()
        args = {"company": company, "fiscal_year": fiscal_year, "page": page, "quote": quote}
        try:
            year, page_number = int(fiscal_year), int(page)          # type: ignore[arg-type]
        except (TypeError, ValueError):
            result = {"verified": False, "status": "rejected",
                      "message": "fiscal_year and page must be integers, for example fiscal_year=2025, page=24"}
        else:
            result = quote_index.verify(str(company).upper(), year, page_number, str(quote)).to_dict()
        identifier = log("verify_quote", args, result, bool(result.get("verified")), started)
        return _reply(identifier, json.dumps(result, ensure_ascii=False))

    verify_schema = {
        "type": "object",
        "properties": {
            "company": {"type": "string", "enum": list(coverage_companies(coverage)), "description": "Ticker of the filer."},
            "fiscal_year": {"type": "integer", "description": "Fiscal year of the 10-K, for example 2025."},
            "page": {"type": "integer", "description": "Page of the filing on which the passage stands."},
            "quote": {"type": "string", "description": "The passage, copied exactly from an excerpt."},
        },
        "required": ["company", "fiscal_year", "page", "quote"],
        "additionalProperties": False,
    }
    return {
        "run_sql": StructuredTool.from_function(
            func=run_sql, name="run_sql", description=sql_spec["description"] + EVIDENCE_NOTE,
            args_schema=sql_spec["parameters"]),
        "search_filings": StructuredTool.from_function(
            func=search_filings, name="search_filings", description=search_spec["description"] + SEARCH_EVIDENCE_NOTE,
            args_schema=search_spec["parameters"]),
        "verify_quote": StructuredTool.from_function(
            func=verify_quote, name="verify_quote", description=VERIFY_DESCRIPTION, args_schema=verify_schema),
    }


def coverage_companies(coverage: Coverage) -> tuple[str, ...]:
    return tuple(ticker for ticker, _ in coverage.filings)
