"""Check that the DeepSeek chat models follow tool-calling requests, including
a multi-step tool loop in thinking mode, and that OpenAI embeddings work.

Usage, from the project root:
    python scripts/smoke_test_models.py [model_id ...]      # default: deepseek-flash deepseek-v4-pro

Per model:
1. one tool call with thinking off;
2. a two-step tool loop with thinking on, through the project's own adapter
   and loop (app.agent), against the real database: the second query depends
   on the first result, and every assistant tool-call message must go back
   with its reasoning_content;
3. the provider rule behind that: a tool-call turn produced with thinking off,
   replayed without reasoning_content in a thinking-mode request, is expected
   to be rejected with HTTP 400, and accepted once the adapter adds the field;
4. a forced tool choice, which the adapter sends with thinking off.
Then one embedding through app.llm.Embedder (cached, charged to the ledger).
Costs a fraction of a cent. Exit code 0 when every check passed.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openai  # noqa: E402

from app import agent, budget  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.llm import ChatLLM, Embedder  # noqa: E402

CANDIDATES = ["deepseek-flash", "deepseek-v4-pro"]
# The second query needs a number only the first one can supply, so the model
# cannot issue both in one turn: two consecutive tool steps, then the answer.
STEP_ONE = ("SELECT revenue % 9973 AS k FROM income_statements "
            "WHERE company_ticker='MSFT' AND fiscal_year=2025 AND period_type='FY'")
QUESTION = (f"This is a connectivity check with two dependent steps. Step 1: run exactly this query: {STEP_ONE} "
            "Step 2: after you have seen k, run exactly SELECT <k> * 3 AS answer, with the number in place of <k>. "
            "Then report the value of answer.")
EXPECTED = str((281724000000 % 9973) * 3)


def one_tool_call(create, model: str, tools) -> tuple[bool, str]:
    chat = agent.openai_compat_chat_fn(create, model=model, reasoning_effort="none")
    started = time.perf_counter()
    turn = chat([{"role": "system", "content": agent.SYSTEM_PROMPT},
                 {"role": "user", "content": "What was Apple's revenue in fiscal year 2025?"}], tools, "auto")
    ok = bool(turn.tool_calls) and turn.tool_calls[0].name == "run_sql" and turn.reasoning is None
    return ok, (f"{time.perf_counter() - started:.1f}s tool={turn.tool_calls[0].name if turn.tool_calls else None} "
                f"usage={turn.usage}")


def two_step_loop(create, model: str, settings, tools) -> tuple[bool, str]:
    requests: list[list[dict]] = []

    def recording(**kwargs):
        requests.append(kwargs["messages"])
        return create(**kwargs)

    chat = agent.openai_compat_chat_fn(recording, model=model, reasoning_effort="high",
                                       cost_fn=budget.deepseek_cost_fn(model))
    result = agent.run_agent(QUESTION, chat_fn=chat, executors=agent.default_executors(settings), tools=tools)
    tool_steps = [s for s in result.steps if s["type"] == "model" and s["tool_calls"]]
    assistant = [m for m in requests[-1] if m.get("role") == "assistant" and m.get("tool_calls")]
    passed_back = sum("reasoning_content" in m for m in assistant)
    ok = (result.ok and len(tool_steps) >= 2 and EXPECTED in result.answer.replace(",", "")
          and passed_back == len(assistant) >= 2)
    usage = result.usage
    return ok, (f"{result.elapsed:.1f}s model_calls={usage.calls} tool_steps={len(tool_steps)} "
                f"sql_calls={len(result.evidence['sql'])} reasoning_passed_back={passed_back}/{len(assistant)} "
                f"reasoning_tokens={usage.reasoning_tokens} prompt={usage.prompt_tokens} "
                f"(cache hit {usage.cached_tokens}, miss {usage.cache_miss_tokens}) completion={usage.completion_tokens} "
                f"cost=CNY {usage.cost_cny:.5f} stop={result.stop_reason} error={result.error}")


def reasoning_rule(create, model: str, tools) -> tuple[bool, str]:
    question = [{"role": "system", "content": agent.SYSTEM_PROMPT},
                {"role": "user", "content": "What was Apple's revenue in fiscal year 2025?"}]
    first = agent.openai_compat_chat_fn(create, model=model, reasoning_effort="none")(question, tools, "auto")
    if not first.tool_calls:
        return False, "the thinking-off call produced no tool call to replay"
    history = question + [
        {"role": "assistant", "content": first.content,
         "tool_calls": [{"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                        for c in first.tool_calls]},
        *[{"role": "tool", "tool_call_id": c.id,
           "content": json.dumps({"columns": ["revenue"], "rows": [[416161000000]], "error": None})}
          for c in first.tool_calls],
    ]
    try:                                              # raw request: no reasoning_content, thinking on
        create(model=model, messages=history, tools=tools, max_tokens=512,
               extra_body=agent.thinking_fields("high"))
        raw = "accepted"
    except openai.BadRequestError as exc:
        raw = f"HTTP {exc.status_code}"
    turn = agent.openai_compat_chat_fn(create, model=model, reasoning_effort="high")(history, tools, "auto")
    ok = raw == "HTTP 400" and (bool(turn.content) or bool(turn.tool_calls))
    return ok, f"without reasoning_content: {raw}; through the adapter: ok, finish={turn.finish_reason}"


def forced_tool_choice(create, model: str, tools) -> tuple[bool, str]:
    seen = {}

    def recording(**kwargs):
        seen.update(kwargs)
        return create(**kwargs)

    chat = agent.openai_compat_chat_fn(recording, model=model, reasoning_effort="high")
    turn = chat([{"role": "system", "content": agent.SYSTEM_PROMPT},
                 {"role": "user", "content": "What was Apple's revenue in fiscal year 2025?"}], tools, "required")
    ok = bool(turn.tool_calls) and seen["extra_body"] == {"thinking": {"type": "disabled"}}
    return ok, f"tool={turn.tool_calls[0].name if turn.tool_calls else None} sent thinking={seen['extra_body']['thinking']['type']}"


def main(models: list[str]) -> int:
    settings = load_settings("v1")
    client = ChatLLM(settings).client.with_options(max_retries=0, timeout=120)
    create = client.chat.completions.create
    tools = agent.build_tools(settings.db_path)
    failures = 0
    print(f"DeepSeek balance: {budget.require_balance(settings.deepseek_api_key, settings.deepseek_base_url).line()}; "
          f"peak hours now: {budget.is_peak()}")
    for model in models:
        for name, check in (("one tool call, thinking off", lambda: one_tool_call(create, model, tools)),
                            ("two-step tool loop, thinking on", lambda: two_step_loop(create, model, settings, tools)),
                            ("reasoning_content rule", lambda: reasoning_rule(create, model, tools)),
                            ("forced tool choice", lambda: forced_tool_choice(create, model, tools))):
            try:
                ok, detail = check()
            except Exception as exc:                  # report and keep going
                ok, detail = False, f"{type(exc).__name__}: {' '.join(str(exc).split())[:200]}"
            failures += not ok
            print(f"{'OK  ' if ok else 'FAIL'} {model:16} {name:32} {detail}")

    started = time.perf_counter()
    try:
        embedder = Embedder(settings)
        vectors = embedder.embed_queries(["supply chain risk", "single-source suppliers"])
        print(f"OK   {settings.embedding_model} embeddings: dim={len(vectors[0])} {time.perf_counter() - started:.1f}s; "
              f"OpenAI spend so far ${embedder.ledger.spent_usd():.6f} of ${embedder.ledger.cap_usd:.2f}")
    except Exception as exc:
        failures += 1
        print(f"FAIL {settings.embedding_model} embeddings: {type(exc).__name__}: {' '.join(str(exc).split())[:200]}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or CANDIDATES))
