"""Check which Fireworks chat models follow a tool-calling request, and that
embeddings work.

Usage, from the project root:
    python scripts/smoke_test_models.py [model_id ...]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_settings  # noqa: E402
from app.llm import LLM  # noqa: E402

CANDIDATES = [
    "accounts/fireworks/models/kimi-k3",
    "accounts/fireworks/models/glm-5p3-flash",
    "accounts/fireworks/models/deepseek-v4p1-flash",
    "accounts/fireworks/models/qwen3p8-max",
    "accounts/fireworks/models/gpt-oss-120b",
]

TOOL = {
    "type": "function",
    "function": {
        "name": "run_sql",
        "description": "Run one read-only SQLite SELECT statement against the financials database and return the rows.",
        "parameters": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "A single SELECT statement."}},
            "required": ["sql"],
        },
    },
}

MESSAGES = [
    {
        "role": "system",
        "content": (
            "You answer questions about company financials. You have a read-only SQLite table "
            "income_statements(company_ticker, fiscal_year, period_type, revenue). "
            "Always use the run_sql tool to get numbers; never guess."
        ),
    },
    {"role": "user", "content": "What was Apple's (ticker AAPL) revenue in fiscal year 2025?"},
]


def main(models: list[str]) -> None:
    llm = LLM(load_settings())
    for model in models:
        started = time.perf_counter()
        try:
            response = llm.chat(MESSAGES, tools=[TOOL], model=model)
        except Exception as exc:  # report and keep going
            print(f"ERR          {model}  {type(exc).__name__}: {str(exc)[:160]}")
            continue
        elapsed = time.perf_counter() - started
        message = response.choices[0].message
        usage = response.usage
        tokens = f"in/out={usage.prompt_tokens}/{usage.completion_tokens}" if usage else ""
        if message.tool_calls:
            args = json.loads(message.tool_calls[0].function.arguments or "{}")
            print(f"OK           {model}  {elapsed:.1f}s  {tokens}  sql={args.get('sql', '')[:100]!r}")
        else:
            print(f"NO-TOOL-CALL {model}  {elapsed:.1f}s  {tokens}  content={(message.content or '')[:120]!r}")

    started = time.perf_counter()
    vectors = llm.embed(["supply chain risk", "single-source suppliers"])
    print(f"embeddings ok: dim={len(vectors[0])}  {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:] or CANDIDATES)
