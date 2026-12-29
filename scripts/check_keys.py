"""Check that the API keys in .env work: one minimal call per provider.

Reports only pass or fail, the error class and status on a failure, and the
DeepSeek balance. It never prints a key, any part of one, or a provider's
error message (some of those echo a masked key).

Usage, from the project root:
    python scripts/check_keys.py

Exit status 0 when DeepSeek and OpenAI both work; Fireworks is optional (it
only serves the eval judge).
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.config  # noqa: E402,F401  (loads .env)
from app.budget import DEEPSEEK_BASE_URL, deepseek_balance  # noqa: E402

EXPECTED = ["DEEPSEEK_API_KEY", "OPENAI_API_KEY", "FIREWORKS_API_KEY", "SEC_USER_AGENT"]
FIREWORKS_BASE_URL = "https://api.fireworks.ai/inference/v1"
DEEPSEEK_MODEL = "deepseek-flash"
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
FIREWORKS_PROBE_MODEL = "accounts/fireworks/models/kimi-k3"
TIMEOUT_SECONDS = 60.0


def describe_error(exc: BaseException) -> str:
    """Class name plus HTTP status and API error code. Never the message text."""
    parts = [type(exc).__name__]
    status = getattr(exc, "status_code", None)
    if status is None:
        status = getattr(getattr(exc, "response", None), "status_code", None)
    if status is not None:
        parts.append(f"HTTP {status}")
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        parts.append(f"code={code}")
    return ", ".join(parts)


def attempt(label: str, call: Callable[[], str]) -> bool:
    started = time.perf_counter()
    try:
        detail = call()
    except Exception as exc:  # report the class of failure and keep going
        print(f"FAIL  {label}: {describe_error(exc)}")
        return False
    print(f"OK    {label}: {detail}  [{time.perf_counter() - started:.1f}s]")
    return True


def check_deepseek_chat(key: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=key, base_url=DEEPSEEK_BASE_URL, timeout=TIMEOUT_SECONDS, max_retries=0)
    response = client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": "Reply with the single word: pong"}],
        max_tokens=8,
        extra_body={"thinking": {"type": "disabled"}},
    )
    usage: Any = response.usage
    return f"served by {response.model}, tokens in/out {usage.prompt_tokens}/{usage.completion_tokens}"


def check_openai_embedding(key: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=0)
    response = client.embeddings.create(model=OPENAI_EMBEDDING_MODEL, input=["supply chain risk"])
    return f"dim {len(response.data[0].embedding)}, {response.usage.total_tokens} tokens"


def check_fireworks_chat(key: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=key, base_url=FIREWORKS_BASE_URL, timeout=TIMEOUT_SECONDS, max_retries=0)
    response = client.chat.completions.create(
        model=FIREWORKS_PROBE_MODEL,
        messages=[{"role": "user", "content": "Reply with the single word: pong"}],
        max_tokens=4,
    )
    return f"served by {response.model}"


def check_fireworks_models(key: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=key, base_url=FIREWORKS_BASE_URL, timeout=TIMEOUT_SECONDS, max_retries=0)
    return f"{len(list(client.models.list()))} models listed"


def main() -> int:
    print("Variables (names only):")
    for name in EXPECTED:
        print(f"  {name}: {'set' if os.environ.get(name) else 'MISSING'}")
    print()

    deepseek_key = os.environ.get("DEEPSEEK_API_KEY", "")
    openai_key = os.environ.get("OPENAI_API_KEY", "")
    fireworks_key = os.environ.get("FIREWORKS_API_KEY", "")

    deepseek_ok = bool(deepseek_key) and attempt(
        f"DeepSeek chat ({DEEPSEEK_MODEL})", lambda: check_deepseek_chat(deepseek_key))
    if deepseek_key:
        attempt("DeepSeek balance", lambda: deepseek_balance(deepseek_key).line())
    else:
        print("FAIL  DeepSeek: DEEPSEEK_API_KEY is not set")

    openai_ok = bool(openai_key) and attempt(
        f"OpenAI embedding ({OPENAI_EMBEDDING_MODEL})", lambda: check_openai_embedding(openai_key))
    if not openai_key:
        print("FAIL  OpenAI: OPENAI_API_KEY is not set")

    if fireworks_key:
        if not attempt(f"Fireworks chat ({FIREWORKS_PROBE_MODEL.rsplit('/', 1)[-1]})",
                       lambda: check_fireworks_chat(fireworks_key)):
            # Tell a dead key apart from a retired model.
            attempt("Fireworks key (list models)", lambda: check_fireworks_models(fireworks_key))
    else:
        print("SKIP  Fireworks: FIREWORKS_API_KEY is not set (optional, judge only)")

    print()
    print("DeepSeek and OpenAI both work." if deepseek_ok and openai_ok
          else "DeepSeek or OpenAI failed: fix the key before running anything else.")
    return 0 if deepseek_ok and openai_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
