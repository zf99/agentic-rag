"""The tool-calling loop: one chat model, two tools, grounded answers with evidence.

app/server.py calls answer_question(); tests drive run_agent() with a scripted
chat function and fake executors, so the loop is unit-testable without the
network. The only model this module talks to is the chat model, through a
ChatFn adapter (fireworks_chat_fn) that hides the OpenAI client and retries.

Spec: tests/test_agent.py. Manual check, once implemented:
    python -m app.agent "What was Apple's total net revenue in fiscal year 2025?"

Design, measured on qwen3p8-max via Fireworks (numbers in the report):
- A single loop with tool_choice "auto" and MAX_STEPS model calls. The model
  emits several tool calls per message when it wants them; each is executed
  in order and answered by its own tool message. Text that accompanies tool
  calls ("Let me check the filing") is a progress note, never the answer.
- A reply with no tool calls is the answer, except that a run which has not
  executed any tool yet is asked once more with tool_choice "required": the
  model must not answer a question about this data from memory.
- When the step or time budget runs out, one last call with tool_choice "none"
  and FORCED_ANSWER_NOTE produces an answer from the evidence so far.
- An identical call (same tool, same parsed arguments) is not executed twice;
  the model gets DUPLICATE_NOTE instead. Bad JSON arguments and unknown tool
  names go back to the model as errors; tools themselves never raise.
- reasoning_content is read for the log but not passed back (the model accepts
  history without it); REASONING_EFFORT "none" switches thinking off.
- The loop never raises: every failure ends in an AgentResult with stop_reason
  "error" and a one-line answer saying so.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from app.config import DEFAULT_DB_PATH, DEFAULT_INDEX_DIR, DEFAULT_PDF_DIR, Settings, load_settings
from app.llm import LLM
from app.tools import pdf_tool, sql_tool

log = logging.getLogger(__name__)

# ---- budgets ----------------------------------------------------------------
MAX_STEPS = 8                            # model calls that may request tools; q_022 needed 4
TIME_BUDGET_SECONDS = 120.0              # after this, the next model call is the forced answer
MAX_TOKENS = 2048                        # q_022's answer used 639 completion tokens
TEMPERATURE = 0.0
RETRIES = 2                              # extra attempts on 429, 5xx, connection and timeout errors
RETRY_BACKOFF_SECONDS = 2.0              # doubled after each failed attempt
PASS_REASONING_BACK = False              # qwen3p8-max accepts tool history without reasoning_content
REASONING_EFFORT: str | None = None      # None keeps the model default; "none" switches thinking off

TOOL_NAMES = ("run_sql", "search_filings")

FORCED_ANSWER_NOTE = (
    "Stop using tools. Answer now from the evidence gathered so far, and state "
    "clearly what could not be determined."
)
DUPLICATE_NOTE = "duplicate call: identical arguments already ran at step {step}; reuse that result"
FAILURE_ANSWER = "The assistant could not complete this question: {error}"

SYSTEM_PROMPT = """You are a financial research assistant for equity analysts. You answer only from two tools:
- run_sql: a read-only SQLite database of annual financial statements for AAPL, MSFT and GOOGL, fiscal years 2023-2025, amounts in raw USD.
- search_filings: the six 10-K filings (AAPL, MSFT, GOOGL; fiscal years 2024 and 2025), returned as verbatim excerpts with page numbers.
Fiscal years end in September (AAPL), June (MSFT) and December (GOOGL). Compare companies by fiscal_year, never by calendar date; "most recent fiscal year" means each company's latest fiscal_year in the data.

Rules
1. Never state a figure from memory. Every number in your answer must come from a tool result in this conversation.
2. Use run_sql for amounts, ratios, growth rates, rankings and segment or geographic breakdowns, and do the arithmetic in SQL. Use search_filings for explanations, risks, strategy and definitions, and for figures the database does not hold. Use both when a question asks for a number and the reason behind it.
3. Stop as soon as the evidence answers the question. Do not verify a database figure against the filing, and do not add context, trends or commentary the question did not ask for.
4. If the data cannot answer part of a question (for example FY2023 narrative, or a company outside the three), say so plainly instead of guessing.
5. Each call does one thing; never repeat a call whose result you already have.

Answer format
- Lead with the answer. Give money in billions of USD with one decimal plus the fiscal year ("$416.2 billion in FY2025"); percentages with one decimal. Show the formula for anything you computed.
- Cite the source of every figure: the database table ("income_statements") or the filing and page ("AAPL FY2025 10-K, p. 24"). Quote or closely paraphrase filing text.
- Direct questions: one to three sentences. Multi-part or comparison questions: a short list or table, no headings and no closing summary."""


# ---- types ------------------------------------------------------------------

@dataclass
class ToolRequest:
    """One function call requested by the model, arguments still a JSON string."""

    id: str
    name: str
    arguments: str


@dataclass
class ModelTurn:
    """What one chat completion gave back, independent of the client library."""

    content: str = ""
    tool_calls: list[ToolRequest] = field(default_factory=list)
    reasoning: str | None = None
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)   # prompt_tokens, completion_tokens, reasoning_tokens, cached_tokens


ChatFn = Callable[[list[dict[str, Any]], list[dict[str, Any]], str], ModelTurn]   # (messages, tools, tool_choice)
Executor = Callable[[dict[str, Any]], str]                                         # parsed arguments -> tool message JSON


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    cached_tokens: int = 0
    calls: int = 0                        # model calls

    def add(self, usage: dict[str, int]) -> None:
        """Accumulate one ModelTurn.usage; missing keys count as zero."""
        raise NotImplementedError


@dataclass
class AgentResult:
    """What the API returns: the answer plus everything needed to inspect it."""

    question: str
    answer: str = ""
    evidence: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: {"sql": [], "filings": []})
    steps: list[dict[str, Any]] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    elapsed: float = 0.0
    stop_reason: str = "answer"           # answer | max_steps | time_budget | error
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---- tools ------------------------------------------------------------------

def build_tools(db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """The two function definitions, run_sql carrying the live schema document."""
    return [sql_tool.sql_tool_spec(sql_tool.build_schema_doc(db_path)), pdf_tool.search_tool_spec()]


def sql_executor(db_path: Path = DEFAULT_DB_PATH) -> Executor:
    """Executor for run_sql: arguments {'sql', 'purpose'?} -> sql_tool.format_result JSON."""
    raise NotImplementedError


def search_executor(pdf_dir: Path = DEFAULT_PDF_DIR, index_dir: Path = DEFAULT_INDEX_DIR) -> Executor:
    """Executor for search_filings: passes query, company, fiscal_year, section and
    top_k (default DEFAULT_TOP_K) to pdf_tool.run_search; ignores other keys."""
    raise NotImplementedError


def default_executors(settings: Settings) -> dict[str, Executor]:
    """{'run_sql': ..., 'search_filings': ...} over the paths in settings."""
    raise NotImplementedError


# ---- the loop ---------------------------------------------------------------

def run_agent(
    question: str,
    *,
    chat_fn: ChatFn,
    executors: dict[str, Executor],
    tools: list[dict[str, Any]],
    max_steps: int = MAX_STEPS,
    time_budget: float = TIME_BUDGET_SECONDS,
    system_prompt: str = SYSTEM_PROMPT,
    pass_reasoning: bool = PASS_REASONING_BACK,
    on_step: Callable[[dict[str, Any]], None] | None = None,
) -> AgentResult:
    """Drive the model until it answers, within the budgets. Never raises.

    messages = [system, user]. Each iteration (a "step") calls chat_fn with
    tool_choice "auto" and logs a step entry
      {"step", "type": "model", "content", "tool_calls": [names], "tool_choice",
       "usage", "seconds"}.
    - No tool calls: that content is the answer (stop_reason "answer"), unless
      no tool has been executed in this run and no "required" retry happened
      yet: then chat_fn is called once more with tool_choice "required" on the
      same messages, and the loop continues with what it returns.
    - Tool calls: append the assistant message (content + tool_calls, plus
      reasoning_content when pass_reasoning), then for each call in order
      append one tool message {"role": "tool", "tool_call_id", "content"} and
      log {"step", "type": "tool", "name", "purpose", "arguments", "ok",
      "duplicate", "seconds"}. Arguments that are not a JSON object, an unknown
      tool name, or a duplicate of an earlier executed call (same name, same
      parsed arguments) yield a JSON {"error": ...} tool message instead of
      executing; duplicates are logged with "duplicate": True and add no
      evidence. Executed calls add an evidence record parsed from the tool JSON:
      run_sql -> {"purpose", "sql", "columns", "rows", "truncated", "error"},
      search_filings -> {"purpose", "query", "filters", "hits", "error"}.
    - When max_steps model calls have requested tools, or elapsed > time_budget
      before any call after the first, append FORCED_ANSWER_NOTE as a user
      message and call chat_fn once with tool_choice "none"; its content is
      the answer and stop_reason is "max_steps" or "time_budget". An empty
      content falls back to FAILURE_ANSWER with error set.
    - An empty question, or an exception from chat_fn or an executor, gives
      stop_reason "error", error set, and answer FAILURE_ANSWER.
    on_step, when given, receives every step entry as it is logged. usage sums
    every model call; elapsed is wall-clock seconds for the whole run.
    """
    raise NotImplementedError


def fireworks_chat_fn(
    create: Callable[..., Any],
    *,
    model: str,
    reasoning_effort: str | None = REASONING_EFFORT,
    retries: int = RETRIES,
    backoff: float = RETRY_BACKOFF_SECONDS,
) -> ChatFn:
    """Adapt an OpenAI-style chat.completions.create to ChatFn.

    Calls create(model=, messages=, tools=, tool_choice=, temperature=TEMPERATURE,
    max_tokens=MAX_TOKENS) plus extra_body={"reasoning_effort": ...} only when
    reasoning_effort is set. Retries up to `retries` times, sleeping backoff,
    2*backoff, ... on openai.RateLimitError, openai.APIStatusError with status
    >= 500, openai.APIConnectionError and openai.APITimeoutError; other errors
    propagate at once. Converts the response: content ("" when None),
    tool_calls (id, function.name, function.arguments), reasoning from
    message.model_extra["reasoning_content"], finish_reason, and usage with
    reasoning_tokens from completion_tokens_details and cached_tokens from
    prompt_tokens_details (0 when absent).
    """
    raise NotImplementedError


def answer_question(
    question: str,
    *,
    settings: Settings | None = None,
    on_step: Callable[[dict[str, Any]], None] | None = None,
    max_steps: int = MAX_STEPS,
) -> AgentResult:
    """Entry point for the server: real model, real tools, default budgets."""
    raise NotImplementedError


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    result = answer_question(" ".join(sys.argv[1:]) or "What was Apple's total net revenue in fiscal year 2025?",
                             on_step=lambda step: print(json.dumps(step, ensure_ascii=False)[:200], file=sys.stderr))
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
