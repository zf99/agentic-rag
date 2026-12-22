"""Money guards: the DeepSeek account balance.

The balance endpoint is the source of truth for what is left to spend; the
key and its balance are shared with other projects, so a reading can drop by
more than this project used.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
BALANCE_TIMEOUT_SECONDS = 30.0


class InsufficientBalance(RuntimeError):
    """DeepSeek reports the account cannot pay for more calls; stop all LLM work."""


class BalanceRequestError(RuntimeError):
    """The balance endpoint answered with an HTTP error. Carries the status only."""

    def __init__(self, status_code: int):
        super().__init__(f"balance request failed with HTTP {status_code}")
        self.status_code = status_code


@dataclass(frozen=True)
class Balance:
    is_available: bool
    currency: str            # "CNY" or "USD"; the first entry the API returns
    total: float
    granted: float
    topped_up: float
    raw: dict[str, Any]      # the full response, for the progress log

    def line(self) -> str:
        return (f"{self.currency} {self.total:.2f} (granted {self.granted:.2f}, "
                f"topped up {self.topped_up:.2f}), is_available={self.is_available}")


def parse_balance(payload: dict[str, Any]) -> Balance:
    """Turn the /user/balance response into a Balance. Amounts arrive as strings."""
    infos = payload.get("balance_infos") or []
    first = infos[0] if infos else {}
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
