"""Spec for app/budget.py. Run: pytest tests/test_budget.py

No network: the balance endpoint is a fake callable, and the ledger and run
log are written under tmp_path.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone

import pytest

from app import budget

BALANCE = {"is_available": True, "balance_infos": [
    {"currency": "CNY", "total_balance": "40.05", "granted_balance": "0.00", "topped_up_balance": "40.05"}]}


# ---- balance -----------------------------------------------------------------

def test_balance_is_parsed_from_strings_and_requested_with_the_key():
    seen = {}

    def fake_get(url, headers, timeout):
        seen.update(url=url, headers=headers)
        return BALANCE

    balance = budget.deepseek_balance("k", http_get_json=fake_get)
    assert balance.total == 40.05 and balance.currency == "CNY" and balance.is_available
    assert seen["url"] == "https://api.deepseek.com/user/balance" and seen["headers"]["Authorization"] == "Bearer k"
    assert "40.05" in balance.line() and "k" not in balance.line().replace("topped", "")


def test_balance_takes_the_funded_wallet_whatever_the_order_of_the_entries():
    usd = {"currency": "USD", "total_balance": "0.00", "granted_balance": "0.00", "topped_up_balance": "0.00"}
    cny = BALANCE["balance_infos"][0]
    for infos in ([usd, cny], [cny, usd]):
        balance = budget.parse_balance({"is_available": True, "balance_infos": infos})
        assert (balance.currency, balance.total) == ("CNY", 40.05)
    empty = dict(cny, total_balance="0.00")
    assert budget.parse_balance({"is_available": False, "balance_infos": [usd, empty]}).currency == "CNY"
    assert budget.parse_balance({"is_available": False}).total == 0.0


def test_require_balance_stops_on_an_unavailable_account_and_on_402():
    assert budget.require_balance("k", http_get_json=lambda *a: BALANCE).total == 40.05
    with pytest.raises(budget.InsufficientBalance):
        budget.require_balance("k", http_get_json=lambda *a: {**BALANCE, "is_available": False})

    def payment_required(*a):
        raise budget.BalanceRequestError(402)

    with pytest.raises(budget.InsufficientBalance):
        budget.require_balance("k", http_get_json=payment_required)

    def server_error(*a):
        raise budget.BalanceRequestError(500)

    with pytest.raises(budget.BalanceRequestError):
        budget.require_balance("k", http_get_json=server_error)


# ---- DeepSeek prices ---------------------------------------------------------

@pytest.mark.parametrize("utc,peak", [
    ("2026-12-22T01:30:00", True),     # Tuesday 09:30 Beijing
    ("2026-12-22T04:30:00", False),    # 12:30 Beijing: the lunch gap
    ("2026-12-22T06:00:00", True),     # 14:00 Beijing
    ("2026-12-22T09:59:00", True),     # 17:59 Beijing
    ("2026-12-22T10:00:00", False),    # 18:00 Beijing
    ("2026-12-22T17:00:00", False),    # 01:00 Beijing on Wednesday
    ("2026-12-26T02:00:00", False),    # Saturday 10:00 Beijing
])
def test_peak_hours_are_weekday_working_hours_in_beijing(utc, peak):
    assert budget.is_peak(datetime.fromisoformat(utc).replace(tzinfo=timezone.utc)) is peak


def test_deepseek_cost_splits_cache_hits_misses_and_output_and_doubles_at_peak():
    off = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
    peak = datetime(2026, 12, 22, 2, 0, tzinfo=timezone.utc)
    kwargs = dict(cache_hit_tokens=1_000_000, cache_miss_tokens=1_000_000, output_tokens=1_000_000)
    assert budget.deepseek_cost_cny("deepseek-flash", when=off, **kwargs) == pytest.approx(0.02 + 1.0 + 4.0)
    assert budget.deepseek_cost_cny("deepseek-flash", when=peak, **kwargs) == pytest.approx(2 * 5.02)
    assert budget.deepseek_cost_cny("deepseek-v4-pro", when=off, **kwargs) == pytest.approx(0.15 + 4.5 + 13.5)
    with pytest.raises(ValueError):
        budget.deepseek_cost_cny("some-other-model", when=off, **kwargs)
    assert budget.deepseek_cost_fn("some-other-model") is None


def test_cost_fn_falls_back_to_prompt_minus_hits_when_misses_are_absent(monkeypatch):
    monkeypatch.setattr(budget, "is_peak", lambda when=None: False)
    cost = budget.deepseek_cost_fn("deepseek-flash")
    assert cost({"prompt_tokens": 1000, "cached_tokens": 600, "completion_tokens": 100}) == pytest.approx(
        (600 * 0.02 + 400 * 1.0 + 100 * 4.0) / 1e6)
    assert cost({"prompt_tokens": 1000, "cached_tokens": 600, "cache_miss_tokens": 400, "completion_tokens": 0}) == pytest.approx(
        (600 * 0.02 + 400 * 1.0) / 1e6)


# ---- the OpenAI ledger -------------------------------------------------------

def test_ledger_accumulates_by_model_and_purpose_and_persists(tmp_path):
    path = tmp_path / "usage" / "openai_ledger.json"
    ledger = budget.OpenAILedger(path)
    assert ledger.spent_usd() == 0.0
    assert ledger.charge("text-embedding-3-small", "index build", input_tokens=800_000) == pytest.approx(0.016)
    ledger.charge("text-embedding-3-small", "query", input_tokens=10)
    ledger.charge("gpt-6-luna", "judge", input_tokens=200, cached_input_tokens=100, output_tokens=50)
    state = json.loads(path.read_text())
    assert state["by_purpose"]["text-embedding-3-small | index build"] == {
        "calls": 1, "input_tokens": 800_000, "cached_input_tokens": 0, "output_tokens": 0, "usd": 0.016}
    judge_usd = (200 * 0.10 + 100 * 0.01 + 50 * 0.50) / 1e6
    assert state["spent_usd"] == pytest.approx(0.016 + 10 * 0.02 / 1e6 + judge_usd)
    assert budget.OpenAILedger(path).spent_usd() == pytest.approx(state["spent_usd"])     # a new process reads the same file


def test_ledger_refuses_calls_at_the_cap_and_calls_that_would_pass_it(tmp_path):
    ledger = budget.OpenAILedger(tmp_path / "ledger.json", cap_usd=0.02)
    ledger.check(0.019)
    with pytest.raises(budget.OpenAIBudgetExceeded):
        ledger.check(0.021)                                    # the estimate alone passes the cap
    ledger.charge("text-embedding-3-small", "index build", input_tokens=1_000_000)       # $0.02: the cap
    with pytest.raises(budget.OpenAIBudgetExceeded, match="disabled"):
        ledger.check()
    assert budget.OPENAI_CAP_USD == 3.0


def test_ledger_refuses_a_model_without_a_price(tmp_path):
    ledger = budget.OpenAILedger(tmp_path / "ledger.json")
    with pytest.raises(ValueError, match="no OpenAI price"):
        ledger.charge("gpt-unknown", "judge", input_tokens=1)
    assert ledger.spent_usd() == 0.0


def test_ledger_survives_concurrent_charges(tmp_path):
    ledger = budget.OpenAILedger(tmp_path / "ledger.json")
    threads = [threading.Thread(target=lambda: [ledger.charge("text-embedding-3-small", "query", input_tokens=1000)
                                                for _ in range(20)]) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    state = json.loads(ledger.path.read_text())
    assert state["by_purpose"]["text-embedding-3-small | query"]["calls"] == 160
    assert state["spent_usd"] == pytest.approx(160 * 1000 * 0.02 / 1e6)


def test_ledger_and_run_log_default_to_the_usage_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("USAGE_DIR", str(tmp_path / "elsewhere"))
    assert budget.OpenAILedger().path == tmp_path / "elsewhere" / budget.OPENAI_LEDGER_FILE
    record = budget.log_deepseek_run("qa_eval", "dev", model="deepseek-flash", usage={
        "calls": 3, "prompt_tokens": 1000, "cached_tokens": 600, "cache_miss_tokens": 400,
        "completion_tokens": 100, "reasoning_tokens": 10, "cost_cny": 0.0012345678}, extra={"runs": 1})
    lines = (tmp_path / "elsewhere" / budget.DEEPSEEK_RUNS_FILE).read_text().splitlines()
    assert json.loads(lines[0]) == record and len(lines) == 1
    assert record["cache_hit_tokens"] == 600 and record["cache_miss_tokens"] == 400 and record["runs"] == 1
    assert record["cost_cny"] == 0.001235 and record["kind"] == "qa_eval" and "at" in record
