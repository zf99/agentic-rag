"""Tools and middleware that work on the run's own draft. They produce no evidence.

- check_report(): the deterministic checks of app/deep/checks.py on the
  current draft, as a short list of problems. The agents get the same checks
  the evaluation uses, while they can still fix what the checks find.
- get_evidence(ids): what an evidence id holds, in compact form. The evidence
  log itself is not readable by the agents: one search record is about 7,000
  tokens, and in the first trial run the fact checker spent two million
  tokens paging through the file.
- revise_report(edits): several corrections to /report.md in one call, with
  the check result of the revised draft in the reply. deepagents refuses
  parallel edit_file calls on one file ("parallel file mutations to the same
  path are not allowed"), so eight corrections took the lead eight model
  calls, each of which sent its whole context again.
- DraftCheckMiddleware: appends the check result to the reply of a successful
  write of /report.md, so the checks run after every change of the draft
  without the model having to ask.

Every check is recorded in the run state (who asked, how many problems), which
gives the run's history of drafts: 5 problems, then clean, and so on.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Callable

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, StructuredTool

from app.config import Settings
from app.deep import evidence as evidence_log
from app.deep.limits import RunState, identity
from app.deep.quotes import QuoteIndex

REPORT_FILE = "report.md"
REPORT_VIRTUAL_PATH = "/report.md"
CHECK_DESCRIPTION = (
    "Run the deterministic checks on the draft at /report.md and get the list of problems. No arguments. "
    "It checks, without a model: (1) every figure against the evidence id it cites: the cited SQL result must "
    "contain the value as displayed, or two values of one row or one column of it must give it by a "
    "difference, sum, ratio, share or growth rate; an amount may also stand in a cited verified quotation; "
    "(2) every quotation of five or more words: verbatim on the cited page of the cited filing, followed by "
    "the id of a verify_quote call that returned verified; (3) every cited SQL statement, run again; (4) the "
    "required headings and the tables of the fixed layout (that each table, row and column is there, not what "
    "it contains); (5) wording that reads like a rating, a price target or a forecast. Everything it "
    "does not list has passed. For a figure its cited id does not support, `also_in` names SQL results that "
    "contain the same value: usually the figure is right and the id after it is wrong, but the same number "
    "can belong to another metric, so cite the id whose query computes this metric. The checks cannot tell "
    "whether a sentence means what its evidence means; that is the fact checker's work."
)
EVIDENCE_DESCRIPTION = (
    "Show what evidence ids hold, in compact form: for run_sql the query, the columns and the rows; for "
    "verify_quote the filing, page, quotation and verdict; for search_filings the query and the pages of the "
    "hits (not the excerpts). Give up to 12 ids per call, for example [\"E012\", \"E031\"]. Use it to see "
    "which company, fiscal year and metric a cited figure really is."
)
REVISE_DESCRIPTION = (
    "Correct the draft at /report.md: apply several replacements in one call, then get the check_report "
    "result for the revised draft. Each edit replaces `old`, an exact passage that occurs exactly once in the "
    "report (include enough neighbouring words to make it unique), with `new`. Edits are applied in order. An "
    "edit whose `old` is not found exactly once is skipped and reported, and the others are still applied. "
    "Put every correction you have into one call."
)
MAX_EVIDENCE_IDS = 12
MAX_EVIDENCE_ROWS = 40
MAX_SQL_CHARS = 1_800
MAX_EDITS = 60


def compact_record(record: dict[str, Any]) -> dict[str, Any]:
    """An evidence record without its bulk (search excerpts, long results)."""
    args, result = record.get("args") or {}, record.get("result") or {}
    view: dict[str, Any] = {"id": record["id"], "tool": record["tool"], "by": record.get("agent")}
    if record["tool"] == "run_sql":
        rows = result.get("rows") or []
        view.update(sql=str(args.get("sql", ""))[:MAX_SQL_CHARS], columns=result.get("columns"),
                    rows=rows[:MAX_EVIDENCE_ROWS], error=result.get("error"))
        if len(rows) > MAX_EVIDENCE_ROWS:
            view["rows_not_shown"] = len(rows) - MAX_EVIDENCE_ROWS
    elif record["tool"] == "verify_quote":
        view.update(company=args.get("company"), fiscal_year=args.get("fiscal_year"), page=args.get("page"),
                    quote=args.get("quote"), verified=result.get("verified"), message=result.get("message"))
    else:
        view.update(query=args.get("query"), filters=result.get("filters"), error=result.get("error"),
                    hits=[f"p. {hit.get('pages')} (Item {hit.get('section')})" for hit in result.get("hits") or []])
    return view


def apply_edits(text: str, edits: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """`text` after the edits that could be applied, and one status per edit."""
    statuses = []
    for number, edit in enumerate(edits, 1):
        old, new = str((edit or {}).get("old") or ""), str((edit or {}).get("new") or "")
        found = text.count(old) if old else 0
        if found == 1 and old != new:
            text = text.replace(old, new)
            statuses.append({"edit": number, "applied": True})
        else:
            reason = ("`old` is empty" if not old else "`old` and `new` are the same" if old == new and found == 1
                      else "`old` is not in the report; copy the passage exactly as it stands now" if found == 0
                      else f"`old` occurs {found} times; add neighbouring words until it is unique")
            statuses.append({"edit": number, "applied": False, "reason": reason, "old": old[:80]})
    return text, statuses


class DraftChecker:
    """Runs the lint on the run's draft and records every result in the run state."""

    def __init__(self, settings: Settings, scope: Any, run_dir: Path, quote_index: QuoteIndex, run: RunState | None):
        self.settings, self.scope, self.run_dir = settings, scope, Path(run_dir)
        self.quote_index, self.run = quote_index, run
        self.write_lock = threading.Lock()

    @property
    def report(self) -> Path:
        return self.run_dir / REPORT_FILE

    def lint(self, trigger: str) -> dict[str, Any]:
        from app.deep import checks                      # checks imports the prompts; import late

        if not self.report.exists():
            return {"error": "there is no /report.md yet; write the draft first"}
        result = checks.lint(self.report.read_text(encoding="utf-8"),
                             evidence_log.load(self.run_dir / evidence_log.EVIDENCE_FILE),
                             self.quote_index, self.settings.db_path, self.scope)
        if self.run is not None:
            agent, task = identity()
            with self.run.lock:
                self.run.lint_history.append({
                    "agent": agent, "task": task, "trigger": trigger, "result": result["result"],
                    "problems": len(result["problems"]) + result["problems_not_shown"],
                    "checked": result["checked"], "at_seconds": round(self.run.elapsed(), 1)})
        return result


def build_review_tools(settings: Settings, scope: Any, run_dir: Path, quote_index: QuoteIndex,
                       run: RunState | None = None, checker: DraftChecker | None = None) -> dict[str, BaseTool]:
    """{'check_report', 'get_evidence', 'revise_report'} bound to one run directory."""
    checker = checker or DraftChecker(settings, scope, run_dir, quote_index, run)
    run_dir = Path(run_dir)

    def check_report(**_: Any) -> str:
        return json.dumps(checker.lint("check_report"), ensure_ascii=False)

    def get_evidence(ids: list[str] | None = None, **_: Any) -> str:
        wanted = [str(i).strip().strip("[]").upper() for i in (ids or [])][:MAX_EVIDENCE_IDS]
        if not wanted:
            return json.dumps({"error": "give a list of evidence ids, for example [\"E012\", \"E031\"]"})
        records = evidence_log.by_id(evidence_log.load(run_dir / evidence_log.EVIDENCE_FILE))
        return json.dumps([compact_record(records[i]) if i in records else {"id": i, "error": "no such evidence id"}
                           for i in wanted], ensure_ascii=False)

    def revise_report(edits: list[dict[str, Any]] | None = None, **_: Any) -> str:
        if not checker.report.exists():
            return json.dumps({"error": "there is no /report.md yet; write the draft with write_file first"})
        if not isinstance(edits, list) or not edits:
            return json.dumps({"error": "give a list of edits, each {\"old\": \"...\", \"new\": \"...\"}"})
        with checker.write_lock:
            text, statuses = apply_edits(checker.report.read_text(encoding="utf-8"), edits[:MAX_EDITS])
            if any(status["applied"] for status in statuses):
                checker.report.write_text(text, encoding="utf-8")
        skipped = [status for status in statuses if not status["applied"]]
        return json.dumps({"applied": len(statuses) - len(skipped), "skipped": skipped,
                           "edits_not_read": max(0, len(edits) - MAX_EDITS),
                           "check_report": checker.lint("revise_report")}, ensure_ascii=False)

    edit_schema = {"type": "object", "properties": {
        "old": {"type": "string", "description": "Exact passage as it stands in the report now; must occur exactly once."},
        "new": {"type": "string", "description": "The text that replaces it."}},
        "required": ["old", "new"], "additionalProperties": False}
    return {
        "check_report": StructuredTool.from_function(
            func=check_report, name="check_report", description=CHECK_DESCRIPTION,
            args_schema={"type": "object", "properties": {}, "additionalProperties": False}),
        "get_evidence": StructuredTool.from_function(
            func=get_evidence, name="get_evidence", description=EVIDENCE_DESCRIPTION,
            args_schema={"type": "object", "properties": {"ids": {
                "type": "array", "items": {"type": "string"}, "description": "Evidence ids, for example [\"E012\"]."}},
                "required": ["ids"], "additionalProperties": False}),
        "revise_report": StructuredTool.from_function(
            func=revise_report, name="revise_report", description=REVISE_DESCRIPTION,
            args_schema={"type": "object", "properties": {"edits": {
                "type": "array", "items": edit_schema, "minItems": 1, "description": "The corrections, in order."}},
                "required": ["edits"], "additionalProperties": False}),
    }


class DraftCheckMiddleware(AgentMiddleware):
    """Appends the check result to the reply of a successful write of /report.md."""

    def __init__(self, lint: Callable[[str], dict[str, Any]], tools: tuple[str, ...] = ("write_file", "edit_file")):
        super().__init__()
        self.lint, self.watched = lint, tools

    def wrap_tool_call(self, request, handler):
        result = handler(request)
        call = request.tool_call
        path = str((call.get("args") or {}).get("file_path") or "")
        if (call.get("name") in self.watched and path == REPORT_VIRTUAL_PATH and isinstance(result, ToolMessage)
                and not str(result.content).startswith("Error") and "permission denied" not in str(result.content)):
            checked = json.dumps(self.lint(call["name"]), ensure_ascii=False)
            return result.model_copy(update={"content": f"{result.content}\n\ncheck_report: {checked}"})
        return result
