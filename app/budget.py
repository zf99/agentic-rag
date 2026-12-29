"""Money guards: DeepSeek balance and prices, the OpenAI spending cap, the run log.

Three things live here, none of which calls a model:
- the DeepSeek balance endpoint, the source of truth for what is left to spend
  (the key and its balance are shared with other projects, so a reading can
  drop by more than this project used);
- prices, so every run can record what it cost, split by cache hit, cache miss
  and output tokens, at peak or off-peak rates;
- two files under usage/: openai_ledger.json, the cumulative OpenAI spend that
  enforces the hard cap, and deepseek_runs.jsonl, one line per run.

Spec: tests/test_budget.py.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from app.config import DEEPSEEK_BASE_URL, DEFAULT_USAGE_DIR

log = logging.getLogger(__name__)

BALANCE_TIMEOUT_SECONDS = 30.0

# ---- prices -----------------------------------------------------------------
# DeepSeek, CNY per 1M tokens outside peak hours (pricing page read on 2026-12-21).
# Peak hours cost PEAK_MULTIPLIER times as much: Monday to Friday, 09:00-12:00
# and 14:00-18:00 Beijing time.
DEEPSEEK_PRICES_CNY: dict[str, dict[str, float]] = {
    "deepseek-flash": {"cache_hit": 0.02, "cache_miss": 1.0, "output": 4.0},
    "deepseek-v4-pro": {"cache_hit": 0.15, "cache_miss": 4.5, "output": 13.5},
}
PEAK_MULTIPLIER = 2.0
PEAK_WINDOWS_BEIJING = ((9, 12), (14, 18))
BEIJING = timezone(timedelta(hours=8))

# OpenAI, USD per 1M tokens (pricing page read on 2026-12-21). A model without
# a price here cannot be called: the cap could not be enforced for it.
OPENAI_PRICES_USD: dict[str, dict[str, float]] = {
    "text-embedding-3-small": {"input": 0.02, "cached_input": 0.02, "output": 0.0},
    "gpt-6-luna": {"input": 0.10, "cached_input": 0.01, "output": 0.50},
}
OPENAI_CAP_USD = 3.0

OPENAI_LEDGER_FILE = "openai_ledger.json"
DEEPSEEK_RUNS_FILE = "deepseek_runs.jsonl"

_LOCK = threading.Lock()


class InsufficientBalance(RuntimeError):
    """DeepSeek reports the account cannot pay for more calls; stop all LLM work."""


class OpenAIBudgetExceeded(RuntimeError):
    """The cumulative OpenAI spend reached the cap; no further OpenAI call is made."""


class BalanceRequestError(RuntimeError):
    """The balance endpoint answered with an HTTP error. Carries the status only."""

    def __init__(self, status_code: int):
        super().__init__(f"balance request failed with HTTP {status_code}")
        self.status_code = status_code


# ---- DeepSeek balance -------------------------------------------------------

@dataclass(frozen=True)
class Balance:
    is_available: bool
    currency: str            # "CNY" or "USD": the wallet that holds the most
    total: float
    granted: float
    topped_up: float
    raw: dict[str, Any]      # the full response, for the progress log

    def line(self) -> str:
        return (f"{self.currency} {self.total:.2f} (granted {self.granted:.2f}, "
                f"topped up {self.topped_up:.2f}), is_available={self.is_available}")


def parse_balance(payload: dict[str, Any]) -> Balance:
    """Turn the /user/balance response into a Balance. Amounts arrive as strings.

    The response lists one entry per currency and their order changes between
    calls (seen on 2026-12-22: USD 0.00 first, then CNY first), so the entry
    with the largest total is taken, CNY on a tie.
    """
    infos = payload.get("balance_infos") or []
    first = max(infos, key=lambda info: (float(info.get("total_balance", 0) or 0), info.get("currency") == "CNY"),
                default={})
    return Balance(
        is_available=bool(payload.get("is_available")),
        currency=str(first.get("currency", "")),
        total=float(first.get("total_balance", 0) or 0),
        granted=float(first.get("granted_balance", 0) or 0),
        topped_up=float(first.get("topped_up_balance", 0) or 0),
        raw=payload,
    )


def _http_get_json(url: str, headers: dict[str, str], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https only)
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Drop the original exception: its headers and body are not for logs.
        raise BalanceRequestError(exc.code) from None


def deepseek_balance(
    api_key: str,
    base_url: str = DEEPSEEK_BASE_URL,
    http_get_json: Callable[[str, dict[str, str], float], dict[str, Any]] = _http_get_json,
) -> Balance:
    """GET /user/balance. Raises BalanceRequestError on a non-2xx reply."""
    payload = http_get_json(
        f"{base_url.rstrip('/')}/user/balance",
        {"Accept": "application/json", "Authorization": f"Bearer {api_key}"},
        BALANCE_TIMEOUT_SECONDS,
    )
    return parse_balance(payload)


def require_balance(
    api_key: str,
    base_url: str = DEEPSEEK_BASE_URL,
    http_get_json: Callable[[str, dict[str, str], float], dict[str, Any]] = _http_get_json,
) -> Balance:
    """The balance, or InsufficientBalance when DeepSeek says the account cannot pay.

    Called before every phase and before every report run. HTTP 402 from the
    endpoint counts as insufficient too.
    """
    try:
        balance = deepseek_balance(api_key, base_url, http_get_json)
    except BalanceRequestError as exc:
        if exc.status_code == 402:
            raise InsufficientBalance("DeepSeek balance is insufficient (HTTP 402)") from None
        raise
    if not balance.is_available:
        raise InsufficientBalance(f"DeepSeek balance is insufficient: {balance.line()}")
    return balance


# ---- DeepSeek cost ----------------------------------------------------------

def is_peak(when: datetime | None = None) -> bool:
    """True inside DeepSeek's peak-price windows. A naive datetime is taken as local time."""
    moment = (when or datetime.now(timezone.utc)).astimezone(BEIJING)
    return moment.weekday() < 5 and any(start <= moment.hour < end for start, end in PEAK_WINDOWS_BEIJING)


def deepseek_cost_cny(
    model: str, *, cache_hit_tokens: int, cache_miss_tokens: int, output_tokens: int,
    when: datetime | None = None,
) -> float:
    """CNY for one call. Output tokens include reasoning tokens, as DeepSeek bills them."""
    if model not in DEEPSEEK_PRICES_CNY:
        raise ValueError(f"no DeepSeek price for model {model!r}")
    price = DEEPSEEK_PRICES_CNY[model]
    cost = (cache_hit_tokens * price["cache_hit"] + cache_miss_tokens * price["cache_miss"]
            + output_tokens * price["output"]) / 1_000_000
    return cost * (PEAK_MULTIPLIER if is_peak(when) else 1.0)


def deepseek_cost_fn(model: str) -> Callable[[dict[str, int]], float] | None:
    """A function from one call's usage dict to its CNY cost at the time of the call.

    The usage keys are those of app.agent.ModelTurn.usage. None for a model
    without a listed price: its runs are logged with tokens and no cost.
    """
    if model not in DEEPSEEK_PRICES_CNY:
        log.warning("no DeepSeek price for %s; costs will not be recorded", model)
        return None

    def cost(usage: dict[str, int]) -> float:
        hit = usage.get("cached_tokens", 0) or 0
        miss = usage.get("cache_miss_tokens")
        if miss is None:
            miss = max((usage.get("prompt_tokens", 0) or 0) - hit, 0)
        return deepseek_cost_cny(model, cache_hit_tokens=hit, cache_miss_tokens=miss,
                                 output_tokens=usage.get("completion_tokens", 0) or 0)
    return cost


# ---- files under usage/ -----------------------------------------------------

def usage_dir() -> Path:
    """Where the ledger and the run log live. USAGE_DIR is read at call time so tests can redirect it."""
    return Path(os.environ.get("USAGE_DIR") or DEFAULT_USAGE_DIR)


@contextmanager
def _exclusive(path: Path) -> Iterator[None]:
    """Hold this process's lock and, where the platform has flock, a lock file next to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        handle = open(path.with_suffix(path.suffix + ".lock"), "w")   # noqa: SIM115 (closed in finally)
        try:
            try:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX)
            except (ImportError, OSError):                # no flock: the thread lock is all we have
                pass
            yield
        finally:
            handle.close()


class OpenAILedger:
    """Cumulative OpenAI spend in one JSON file, with a hard cap.

    check() runs before every OpenAI request and charge() after it, with the
    token counts the API reported. Once the recorded spend reaches the cap,
    check() raises OpenAIBudgetExceeded and the caller makes no request.
    """

    def __init__(self, path: Path | None = None, cap_usd: float = OPENAI_CAP_USD):
        self.path = Path(path) if path is not None else usage_dir() / OPENAI_LEDGER_FILE
        self.cap_usd = cap_usd

    def _read(self) -> dict[str, Any]:
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            state = {}
        state.setdefault("spent_usd", 0.0)
        state.setdefault("by_purpose", {})
        return state

    def spent_usd(self) -> float:
        with _exclusive(self.path):
            return float(self._read()["spent_usd"])

    def check(self, estimate_usd: float = 0.0) -> None:
        """Raise when the cap is reached, or when a call of estimate_usd would pass it."""
        spent = self.spent_usd()
        if spent >= self.cap_usd or spent + estimate_usd > self.cap_usd:
            raise OpenAIBudgetExceeded(
                f"OpenAI spend is ${spent:.4f} of the ${self.cap_usd:.2f} cap"
                + (f"; the next call is estimated at ${estimate_usd:.4f}" if estimate_usd else "")
                + ". OpenAI calls are disabled.")

    def charge(self, model: str, purpose: str, *, input_tokens: int = 0,
               cached_input_tokens: int = 0, output_tokens: int = 0) -> float:
        """Record one request and return its USD cost. input_tokens excludes cached_input_tokens."""
        usd = openai_cost_usd(model, input_tokens=input_tokens,
                              cached_input_tokens=cached_input_tokens, output_tokens=output_tokens)
        with _exclusive(self.path):
            state = self._read()
            entry = state["by_purpose"].setdefault(f"{model} | {purpose}", {
                "calls": 0, "input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "usd": 0.0})
            entry["calls"] += 1
            entry["input_tokens"] += input_tokens
            entry["cached_input_tokens"] += cached_input_tokens
            entry["output_tokens"] += output_tokens
            entry["usd"] = round(entry["usd"] + usd, 8)
            state["spent_usd"] = round(state["spent_usd"] + usd, 8)
            state["cap_usd"] = self.cap_usd
            state["updated_at"] = _now_text()
            staging = self.path.with_suffix(self.path.suffix + ".tmp")
            staging.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(staging, self.path)
        return usd


def openai_cost_usd(model: str, *, input_tokens: int = 0, cached_input_tokens: int = 0,
                    output_tokens: int = 0) -> float:
    if model not in OPENAI_PRICES_USD:
        raise ValueError(f"no OpenAI price for model {model!r}; add it to OPENAI_PRICES_USD before calling it")
    price = OPENAI_PRICES_USD[model]
    return (input_tokens * price["input"] + cached_input_tokens * price["cached_input"]
            + output_tokens * price["output"]) / 1_000_000


def _now_text() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log_deepseek_run(kind: str, label: str, *, model: str, usage: dict[str, Any],
                     extra: dict[str, Any] | None = None, path: Path | None = None) -> dict[str, Any]:
    """Append one line about a finished run to usage/deepseek_runs.jsonl and return it.

    usage carries calls, prompt_tokens, cached_tokens (cache hits), cache_miss_tokens,
    completion_tokens, reasoning_tokens and cost_cny, as app.agent.Usage does.
    """
    record = {
        "at": _now_text(), "kind": kind, "label": label, "model": model,
        "calls": usage.get("calls", 0),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "cache_hit_tokens": usage.get("cached_tokens", 0),
        "cache_miss_tokens": usage.get("cache_miss_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "reasoning_tokens": usage.get("reasoning_tokens", 0),
        "cost_cny": round(float(usage.get("cost_cny", 0.0) or 0.0), 6),
        "peak_hours_at_end": is_peak(),
        **(extra or {}),
    }
    target = Path(path) if path is not None else usage_dir() / DEEPSEEK_RUNS_FILE
    with _exclusive(target):
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
