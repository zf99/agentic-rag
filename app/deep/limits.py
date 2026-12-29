"""Budgets of a report run and the forced wrap-up when one is used up.

Four limits, all enforced here and not by the model's goodwill:
- tokens: prompt plus completion tokens of all agents of the run (default 6
  million; a guard against loops, not a target);
- time: wall-clock seconds since the run started;
- model calls per agent invocation (the lead, and each subagent call);
- `task` calls by the lead (subagent invocations).
LangGraph's recursion limit is set as well (RunLimits.recursion_limit).

When a limit is reached the agent concerned gets exactly one more model call
with tools switched off (`tool_choice="none"`) and an instruction to answer
from what it has. For a subagent that is its summary; for the lead it is the
report, which report.py marks INCOMPLETE. This mirrors decision D8 of the
question-answering agent (a forced final answer from the evidence gathered).

RunMiddleware also meters every model call and every `task` call for
usage.json, and records the todo list each time the lead rewrites it.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.config import get_config
from langgraph.types import Command

from app import budget
from app.deep.usage import RunUsage

LEAD = "lead"
SUBAGENT_WRAP_UP = (
    "STOP. The budget for this task is used up ({reason}). Do not call any tool. Reply now with your final "
    "answer in the required format, using only what you have already gathered, and name what is missing."
)
LEAD_WRAP_UP = (
    "STOP. The budget for this run is used up ({reason}). Do not call any tool. Reply now with the complete "
    "report in Markdown, built only from the evidence and summaries you already have. Keep every evidence id. "
    "State in the 'Risks and limitations' section which parts could not be completed."
)
CUT_OFF = (
    "Your last reply was cut off by the output limit before it was complete ({completion:,} output tokens, "
    "{reasoning:,} of them reasoning), so nothing of it was kept. Reply again. Reasoning counts against the output "
    "limit: do not draft the text in your reasoning. Decide in a few lines, then make the tool call or give the answer."
)
NO_REPORT = (
    "{path} has not been written, and a reply without a tool call ends the run. Call write_file now with the "
    "complete report. Do not rehearse it in your reasoning first."
)
MAX_SEND_BACKS = 2          # per model call: how often an unfinished reply is asked for again
TASK_REFUSED = "The task was not started: {reason}. Finish the report from the results you already have."
SUBAGENT_FAILED = "The subagent call failed ({error}). You may retry it once; otherwise continue without it and say so."


@dataclass(frozen=True)
class RunLimits:
    max_tokens: int = 6_000_000
    max_seconds: float = 45 * 60.0
    max_task_calls: int = 40
    model_calls: dict[str, int] = field(default_factory=lambda: {
        LEAD: 50, "filing_reader": 12, "financial_analyst": 18, "fact_checker": 22})
    default_model_calls: int = 20
    recursion_limit: int = 1000

    def model_call_cap(self, agent: str) -> int:
        return self.model_calls.get(agent, self.default_model_calls)

    def to_dict(self) -> dict[str, Any]:
        return {"max_tokens": self.max_tokens, "max_seconds": self.max_seconds,
                "max_task_calls": self.max_task_calls, "model_calls": dict(self.model_calls),
                "recursion_limit": self.recursion_limit}


class RunState:
    """What the agents of one run share: usage, limits, the clock, and what was cut short."""

    def __init__(self, usage: RunUsage, limits: RunLimits | None = None, clock=time.monotonic):
        self.usage = usage
        self.limits = limits or RunLimits()
        self.clock = clock
        self.started = clock()
        self.task_calls = 0
        self.forced: list[dict[str, Any]] = []          # every forced wrap-up: agent, task, reason
        self.sent_back: list[dict[str, Any]] = []       # every reply asked for again: cut off, or no report written
        self.report_file: Path | None = None            # set by build_agent: the lead may not stop before it exists
        self.refused_tasks: list[dict[str, Any]] = []
        self.failed_tasks: list[dict[str, Any]] = []
        self.todo_history: list[list[dict[str, Any]]] = []
        self.lint_history: list[dict[str, Any]] = []       # every check_report call: who, how many problems
        self.transcripts: dict[str, dict[str, Any]] = {}   # "lead" or task id -> latest conversation, compact
        self.lock = threading.Lock()

    def elapsed(self) -> float:
        return self.clock() - self.started

    def exhausted(self) -> str | None:
        """Why the whole run must wrap up now, or None."""
        tokens = self.usage.total_tokens()
        if tokens >= self.limits.max_tokens:
            return f"token limit: {tokens:,} of {self.limits.max_tokens:,} tokens used"
        if self.elapsed() >= self.limits.max_seconds:
            return f"time limit: {self.elapsed() / 60:.1f} of {self.limits.max_seconds / 60:.0f} minutes used"
        return None

    @property
    def incomplete(self) -> bool:
        """True when the lead was cut short or a subagent result is missing."""
        return bool(self.refused_tasks or self.failed_tasks or any(f["agent"] == LEAD for f in self.forced))

    def to_dict(self) -> dict[str, Any]:
        return {"elapsed_seconds": round(self.elapsed(), 1), "task_calls": self.task_calls,
                "forced_wrap_ups": self.forced, "refused_tasks": self.refused_tasks,
                "failed_tasks": self.failed_tasks, "incomplete": self.incomplete,
                "sent_back": self.sent_back, "check_report_calls": self.lint_history}


def identity() -> tuple[str, str | None]:
    """(agent name, id of the `task` call that started this subagent) of the code that is running.

    deepagents stamps both on the config of a subagent run; LangGraph makes
    the config of the running node available through a context variable, so
    middleware and tools can ask who is calling without being told.
    """
    try:
        metadata = get_config().get("metadata") or {}
    except RuntimeError:                                  # outside a graph run (unit tests of a tool)
        return LEAD, None
    return metadata.get("lc_agent_name") or LEAD, metadata.get("lc_subagent_tool_call_id")


class RunMiddleware(AgentMiddleware):
    """Metering and budget enforcement. One instance serves the lead and every subagent."""

    def __init__(self, run: RunState):
        super().__init__()
        self.run = run

    # ---- model calls --------------------------------------------------------

    def wrap_model_call(self, request, handler):
        agent, task = identity()
        run = self.run
        calls_before = sum(isinstance(message, AIMessage) for message in request.messages)
        cap = run.limits.model_call_cap(agent)
        reason = run.exhausted()
        if reason is None and calls_before + 1 >= cap:
            reason = f"model-call limit: this is call {calls_before + 1} of {cap} for one {agent} run"
        if reason is not None:
            template = LEAD_WRAP_UP if agent == LEAD else SUBAGENT_WRAP_UP
            request = request.override(messages=[*request.messages, HumanMessage(template.format(reason=reason))],
                                       tool_choice="none" if request.tools else request.tool_choice)
        response, message = self._metered(request, handler, agent, task)
        asked = request.messages
        for _ in range(MAX_SEND_BACKS if reason is None else 0):
            unfinished = self._unfinished(agent, message)
            if unfinished is None or run.exhausted():
                break
            why, text = unfinished
            with run.lock:
                run.sent_back.append({"agent": agent, "task": task, "why": why, "after_model_calls": calls_before,
                                      **_output_tokens(message)})
            request = request.override(messages=[*asked, HumanMessage(text)])     # the unfinished reply is not kept
            response, message = self._metered(request, handler, agent, task)
        with run.lock:
            run.transcripts[task or LEAD] = {
                "agent": agent, "task": task,
                "messages": [compact_message(m) for m in [*request.messages, *([message] if message else [])]]}
        if reason is not None:
            with run.lock:
                run.forced.append({"agent": agent, "task": task, "reason": reason, "after_model_calls": calls_before})
            if message is not None and message.tool_calls:    # tool_choice="none" was not honoured
                message.tool_calls = []
                message.additional_kwargs.pop("tool_calls", None)
                if not message.content:
                    message.content = "(stopped by the run budget before a final answer was written)"
        return response

    def _metered(self, request, handler, agent: str, task: str | None):
        started = time.monotonic()
        try:
            response = handler(request)
        except Exception as exc:
            if getattr(exc, "status_code", None) == 402:
                raise budget.InsufficientBalance("DeepSeek reports an insufficient balance (HTTP 402)") from exc
            raise
        message = _ai_message(response)
        self.run.usage.add_model_call(agent, task, getattr(message, "usage_metadata", None), time.monotonic() - started)
        return response, message

    def _unfinished(self, agent: str, message: AIMessage | None) -> tuple[str, str] | None:
        """(why, what to tell the agent) when a reply must not stand as the end of the agent's work.

        A reply without a tool call ends an agent. Two such replies are not an
        end: one the provider cut at the output limit (a tool call that was
        being written is lost with it), and a lead's reply while the report
        file does not exist.
        """
        if message is None or message.tool_calls:
            return None
        if (message.response_metadata or {}).get("finish_reason") == "length":
            return "cut off at the output limit", CUT_OFF.format(**_output_tokens(message))
        report = self.run.report_file
        if agent == LEAD and report is not None and not report.exists():
            return "no report written", NO_REPORT.format(path="/" + report.name)
        return None

    # ---- tool calls ---------------------------------------------------------

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        name, call_id = call["name"], call.get("id")
        agent, task = identity()
        run = self.run
        run.usage.count_tool(agent, task, name)
        if name == "write_todos":
            todos = (call.get("args") or {}).get("todos")
            if isinstance(todos, list):
                with run.lock:
                    run.todo_history.append(todos)
        if name != "task":
            return handler(request)

        args = call.get("args") or {}
        subagent, description = str(args.get("subagent_type", "")), str(args.get("description", ""))
        with run.lock:
            run.task_calls += 1
            number = run.task_calls
        refusal = run.exhausted()
        if refusal is None and number > run.limits.max_task_calls:
            refusal = f"task-call limit: {run.limits.max_task_calls} subagent calls already made"
        if refusal is not None:
            with run.lock:
                run.refused_tasks.append({"subagent": subagent, "description": description[:200], "reason": refusal})
            return ToolMessage(TASK_REFUSED.format(reason=refusal), tool_call_id=call_id, name="task")

        run.usage.start_task(call_id, subagent, description)
        started = time.monotonic()
        try:
            result = handler(request)
        except budget.InsufficientBalance:
            run.usage.end_task(call_id, time.monotonic() - started, "insufficient balance")
            raise
        except Exception as exc:                            # a subagent crash must not end the whole run
            error = f"{type(exc).__name__}: {str(exc)[:300]}"
            run.usage.end_task(call_id, time.monotonic() - started, "failed")
            with run.lock:
                run.failed_tasks.append({"subagent": subagent, "description": description[:200], "error": error})
            return ToolMessage(SUBAGENT_FAILED.format(error=error), tool_call_id=call_id, name="task")
        run.usage.end_task(call_id, time.monotonic() - started, "ok", _returned_chars(result))
        return result


TRANSCRIPT_TEXT_LIMIT = 4000


def compact_message(message) -> dict[str, Any]:
    """A message for the run's transcript files: role, text (cut), tool calls."""
    text = message.text if hasattr(message, "text") and isinstance(message.text, str) else str(message.content)
    entry: dict[str, Any] = {"role": message.type, "chars": len(text), "text": text[:TRANSCRIPT_TEXT_LIMIT]}
    if getattr(message, "tool_calls", None):
        entry["tool_calls"] = [{"name": call["name"], "args": call.get("args")} for call in message.tool_calls]
    if isinstance(message, ToolMessage):
        entry["tool"] = message.name
    finish = (getattr(message, "response_metadata", None) or {}).get("finish_reason")
    if finish == "length":                                    # the provider cut this reply at the output limit
        entry["finish_reason"] = finish
    reasoning = getattr(message, "additional_kwargs", {}).get("reasoning_content")
    if reasoning:
        entry["reasoning_chars"] = len(reasoning)
    return entry


def _output_tokens(message: AIMessage | None) -> dict[str, int]:
    usage = getattr(message, "usage_metadata", None) or {}
    return {"completion": int(usage.get("output_tokens") or 0),
            "reasoning": int((usage.get("output_token_details") or {}).get("reasoning") or 0)}


def _ai_message(response) -> AIMessage | None:
    if isinstance(response, AIMessage):
        return response
    for message in reversed(getattr(response, "result", None) or []):
        if isinstance(message, AIMessage):
            return message
    return None


def _returned_chars(result) -> int | None:
    if isinstance(result, ToolMessage):
        return len(str(result.content))
    if isinstance(result, Command):
        messages = (result.update or {}).get("messages") or []
        return sum(len(str(m.content)) for m in messages if isinstance(m, ToolMessage)) or None
    return None
