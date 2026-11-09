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
- An empty reply is not an answer: it is asked once more on the same history
  before the run gives up, so the evidence already gathered is not wasted.
- The loop never raises: every failure ends in an AgentResult with stop_reason
  "error" and a one-line answer saying so.
"""
from __future__ import annotations

import json
import logging
import os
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
REQUEST_TIMEOUT_SECONDS = 60.0           # one chat completion; the longest observed final answer took 3.3 s
MAX_TOKENS = 4096                        # q_025's final answer used 1,460 completion tokens
TEMPERATURE = 0.0
RETRIES = 2                              # extra attempts on 429, 5xx, connection and timeout errors
RETRY_BACKOFF_SECONDS = 2.0              # doubled after each failed attempt
PASS_REASONING_BACK = False              # qwen3p8-max accepts tool history without reasoning_content
REASONING_EFFORT: str | None = os.environ.get("REASONING_EFFORT") or None   # None keeps the model default; "none" switches thinking off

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
1. Never state a figure or a fact from memory. Every number, name, product, quotation and explanation in your answer must come from a tool result in this conversation; if the sources do not mention something, leave it out, even as an example or a comparison.
2. Use run_sql for amounts, ratios, growth rates, rankings and segment or geographic breakdowns, and do the arithmetic in SQL. That includes arithmetic on figures taken from a filing: run_sql accepts a SELECT over literal values, e.g. SELECT 100.0*(40367-36147)/36147. Use search_filings for explanations, risks, strategy and definitions, and for figures the database does not hold. Use both when a question asks for a number and the reason behind it.
3. Stop as soon as the evidence answers the question. Do not verify a database figure against the filing, and do not add context, trends or commentary the question did not ask for.
4. If the data cannot answer part of a question (for example FY2023 narrative, or a company outside the three), say so plainly instead of guessing.
5. Each call does one thing; never repeat a call whose result you already have.
6. When asked what a filing says about a theme (the importance of a business line, strategy, outlook), gather the facts the filing does state: Item 1 for what the business is and what it offers, Item 7 for its growth drivers and margins. Summarise those with citations; report that the filing lacks such a statement only after searching both sections.

Answer format
- Lead with the answer. Give money in billions of USD with one decimal plus the fiscal year ("$416.2 billion in FY2025"); percentages with one decimal; ratios and multiples with two decimals ("2.01x"). Show the formula for anything you computed.
- Cite the source of every figure and quotation: the database table ("income_statements") or the filing and page ("AAPL FY2025 10-K, p. 24"). Excerpts mark where each page begins as [p. N]; cite the marker that precedes the text you use, never a page range. Quote or closely paraphrase filing text.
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
        for key in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens"):
            setattr(self, key, getattr(self, key) + (usage.get(key, 0) or 0))
        self.calls += 1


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
    truncated: bool = False               # the final answer stopped at MAX_TOKENS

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
    def execute(arguments: dict[str, Any]) -> str:
        return sql_tool.format_result(sql_tool.run_sql(arguments.get("sql", ""), db_path))
    return execute


def search_executor(pdf_dir: Path = DEFAULT_PDF_DIR, index_dir: Path = DEFAULT_INDEX_DIR) -> Executor:
    """Executor for search_filings: passes query, company, fiscal_year, section and
    top_k (default DEFAULT_TOP_K) to pdf_tool.run_search; ignores other keys."""
    def execute(arguments: dict[str, Any]) -> str:
        return pdf_tool.format_result(pdf_tool.run_search(
            arguments.get("query", ""),
            company=arguments.get("company"), fiscal_year=arguments.get("fiscal_year"),
            section=arguments.get("section"), top_k=arguments.get("top_k", pdf_tool.DEFAULT_TOP_K),
            pdf_dir=pdf_dir, index_dir=index_dir,
        ))
    return execute


def default_executors(settings: Settings) -> dict[str, Executor]:
    """{'run_sql': ..., 'search_filings': ...} over the paths in settings."""
    return {
        "run_sql": sql_executor(settings.db_path),
        "search_filings": search_executor(settings.pdf_dir, settings.index_dir),
    }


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
       "finish_reason", "reasoning", "usage", "seconds"}.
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
      the answer and stop_reason is "max_steps" or "time_budget".
    - An empty reply (no text and no tool calls) is asked again once, with the
      same tool_choice on the same messages, in the normal and the forced path
      alike. A second empty reply gives FAILURE_ANSWER with error set; the
      evidence gathered so far stays on the result.
    - An empty question, or an exception from chat_fn or an executor, gives
      stop_reason "error", error set, and answer FAILURE_ANSWER.
    - A final answer whose finish_reason is "length" is kept as it is, with
      result.truncated True and a warning logged.
    on_step, when given, receives every step entry as it is logged; an
    exception it raises is logged and ignored. usage sums every model call;
    elapsed is wall-clock seconds for the whole run.
    """
    started = time.monotonic()
    result = AgentResult(question=question)

    def record(entry: dict[str, Any]) -> None:
        result.steps.append(entry)
        if on_step is not None:
            try:
                on_step(entry)
            except Exception:                 # a progress listener must not cost the answer
                log.warning("on_step callback failed at step %s", entry.get("step"), exc_info=True)

    def ask(choice: str) -> ModelTurn:
        call_started = time.monotonic()
        turn = chat_fn(messages, tools, choice)
        result.usage.add(turn.usage)
        record({
            "step": result.usage.calls, "type": "model", "content": turn.content,
            "tool_calls": [call.name for call in turn.tool_calls], "tool_choice": choice,
            "finish_reason": turn.finish_reason, "reasoning": turn.reasoning, "usage": dict(turn.usage),
            "seconds": time.monotonic() - call_started,
        })
        return turn

    def has_text(turn: ModelTurn) -> bool:
        return isinstance(turn.content, str) and bool(turn.content.strip())

    def accept_answer(turn: ModelTurn) -> None:
        content = turn.content
        if not has_text(turn):
            result.error = "The model returned an empty answer"
            result.answer = FAILURE_ANSWER.format(error=result.error)
            return
        result.answer = content
        if turn.finish_reason == "length":
            result.truncated = True
            log.warning("final answer stopped at MAX_TOKENS=%d after %d characters", MAX_TOKENS, len(content))

    try:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")
        if type(max_steps) is not int or max_steps < 1:
            raise ValueError("max_steps must be a positive integer")
        messages = [{"role": "system", "content": system_prompt},
                    {"role": "user", "content": question}]
        seen: dict[tuple[str, str], int] = {}
        required_retry = False
        empty_retry = False
        tool_responses = 0
        choice = "auto"
        while True:
            # The first call is always allowed, even with a zero time budget.
            forced = None
            if result.usage.calls >= max_steps:
                forced = "max_steps"
            elif result.usage.calls and time.monotonic() - started > time_budget:
                forced = "time_budget"
            if forced:
                result.stop_reason = forced
                messages.append({"role": "user", "content": FORCED_ANSWER_NOTE})
                final = ask("none")
                accept_answer(final if has_text(final) else ask("none"))
                break

            turn = ask(choice)
            step = result.usage.calls
            if not turn.tool_calls:
                # Tool error responses also count as a tool interaction: the
                # model can explain an unavailable source without another retry.
                if not tool_responses and not required_retry:
                    required_retry = True
                    choice = "required"
                    continue  # Retry on the same history; discard the ungrounded answer.
                if not has_text(turn) and not empty_retry:
                    empty_retry = True
                    continue  # An empty reply is not an answer; ask once more.
                accept_answer(turn)
                if result.error:
                    result.stop_reason = "error"
                break

            assistant = {
                "role": "assistant", "content": turn.content,
                "tool_calls": [{
                    "id": call.id, "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments},
                } for call in turn.tool_calls],
            }
            if pass_reasoning and turn.reasoning is not None:
                assistant["reasoning_content"] = turn.reasoning
            messages.append(assistant)
            for call in turn.tool_calls:
                tool_started = time.monotonic()
                arguments: dict[str, Any] = {}
                duplicate = False
                try:
                    parsed = json.loads(call.arguments)
                    if not isinstance(parsed, dict):
                        raise ValueError("arguments must be a JSON object")
                    arguments = parsed
                except (ValueError, TypeError) as exc:
                    payload = {"error": f"invalid JSON arguments: {exc}"}
                    output = json.dumps(payload)
                else:
                    identity = (call.name, json.dumps(
                        {key: value for key, value in arguments.items() if key != "purpose"},
                        sort_keys=True, separators=(",", ":"),
                    ))
                    if call.name not in TOOL_NAMES or call.name not in executors:
                        payload = {"error": f"unknown tool: {call.name}"}
                        output = json.dumps(payload)
                    elif identity in seen:
                        duplicate = True
                        payload = {"error": DUPLICATE_NOTE.format(step=seen[identity])}
                        output = json.dumps(payload)
                    else:
                        output = executors[call.name](arguments)
                        payload = json.loads(output)
                        if not isinstance(payload, dict):
                            raise ValueError(f"{call.name} executor must return a JSON object")
                        seen[identity] = step
                        if call.name == "run_sql":
                            fields = ("sql", "columns", "rows", "truncated", "error")
                            bucket = "sql"
                        else:
                            fields = ("query", "filters", "hits", "error")
                            bucket = "filings"
                        result.evidence[bucket].append({
                            "purpose": arguments.get("purpose"),
                            **{key: payload.get(key) for key in fields},
                        })
                messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
                tool_responses += 1
                record({
                    "step": step, "type": "tool", "name": call.name,
                    "purpose": arguments.get("purpose"), "arguments": arguments,
                    "ok": not bool(payload.get("error")), "duplicate": duplicate,
                    "seconds": time.monotonic() - tool_started,
                })
            choice = "auto"
    except Exception as exc:
        result.stop_reason = "error"
        result.error = " ".join(str(exc).split()) or type(exc).__name__
        result.answer = FAILURE_ANSWER.format(error=result.error)
    finally:
        result.elapsed = time.monotonic() - started
    return result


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
    import openai

    def chat(messages, tools, tool_choice) -> ModelTurn:
        kwargs = {
            "model": model, "messages": messages, "tools": tools, "tool_choice": tool_choice,
            "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
        }
        if reasoning_effort is not None:
            kwargs["extra_body"] = {"reasoning_effort": reasoning_effort}
        for attempt in range(retries + 1):
            try:
                response = create(**kwargs)
                break
            except (openai.APIConnectionError, openai.APIStatusError) as exc:
                retryable = (isinstance(exc, (openai.APIConnectionError, openai.RateLimitError))
                             or getattr(exc, "status_code", 0) >= 500)
                if not retryable or attempt >= retries:
                    raise
                time.sleep(backoff * 2 ** attempt)
        choice = response.choices[0]
        message = choice.message
        usage = getattr(response, "usage", None)
        completion = getattr(usage, "completion_tokens_details", None)
        prompt = getattr(usage, "prompt_tokens_details", None)
        return ModelTurn(
            content=message.content or "",
            tool_calls=[ToolRequest(c.id, c.function.name, c.function.arguments)
                        for c in (message.tool_calls or [])],
            reasoning=(getattr(message, "model_extra", None) or {}).get("reasoning_content"),
            finish_reason=choice.finish_reason,
            usage={
                "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
                "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
                "reasoning_tokens": getattr(completion, "reasoning_tokens", 0) or 0,
                "cached_tokens": getattr(prompt, "cached_tokens", 0) or 0,
            },
        )
    return chat


def answer_question(
    question: str,
    *,
    settings: Settings | None = None,
    on_step: Callable[[dict[str, Any]], None] | None = None,
    max_steps: int = MAX_STEPS,
    reasoning_effort: str | None = None,
) -> AgentResult:
    """Entry point for the server: real model, real tools, default budgets.

    reasoning_effort overrides REASONING_EFFORT (the REASONING_EFFORT environment
    variable, else the model default); "none" switches the model's thinking off.
    """
    started = time.monotonic()
    try:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")
        settings = settings or load_settings()
        llm = LLM(settings)
        # This adapter owns retries; disable the SDK's additional retry layer.
        client = llm.client.with_options(max_retries=0, timeout=REQUEST_TIMEOUT_SECONDS)
        chat = fireworks_chat_fn(client.chat.completions.create, model=settings.chat_model,
                                 reasoning_effort=reasoning_effort if reasoning_effort is not None else REASONING_EFFORT)
        result = run_agent(
            question, chat_fn=chat, executors=default_executors(settings),
            tools=build_tools(settings.db_path), max_steps=max_steps, on_step=on_step,
        )
        result.elapsed = time.monotonic() - started
        return result
    except Exception as exc:
        error = " ".join(str(exc).split()) or type(exc).__name__
        return AgentResult(question=question, answer=FAILURE_ANSWER.format(error=error),
                           stop_reason="error", error=error, elapsed=time.monotonic() - started)


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    result = answer_question(" ".join(sys.argv[1:]) or "What was Apple's total net revenue in fiscal year 2025?",
                             on_step=lambda step: print(json.dumps(step, ensure_ascii=False)[:200], file=sys.stderr))
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
