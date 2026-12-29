"""Tokens, time and cost of a report run, per agent and per subagent call.

Fed by RunMiddleware (app/deep/limits.py) after every model call and around
every `task` call. Written to runs/<run_id>/usage.json. Costs use DeepSeek's
list price at the time of each call (app/budget.py), cache hits and misses
apart.
"""
from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from app import budget


@dataclass
class Counter:
    model_calls: int = 0
    prompt_tokens: int = 0
    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0            # part of completion_tokens
    cost_cny: float = 0.0
    model_seconds: float = 0.0           # time spent waiting for the model
    tool_calls: dict[str, int] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add_call(self, prompt: int, hit: int, completion: int, reasoning: int, cost: float, seconds: float) -> None:
        self.model_calls += 1
        self.prompt_tokens += prompt
        self.cache_hit_tokens += hit
        self.cache_miss_tokens += prompt - hit
        self.completion_tokens += completion
        self.reasoning_tokens += reasoning
        self.cost_cny += cost
        self.model_seconds += seconds

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["total_tokens"] = self.total_tokens
        data["cost_cny"] = round(self.cost_cny, 6)
        data["model_seconds"] = round(self.model_seconds, 2)
        return data


def read_usage(metadata: dict[str, Any] | None) -> tuple[int, int, int, int]:
    """(prompt, cache hit, completion, reasoning) tokens from a LangChain usage_metadata dict."""
    metadata = metadata or {}
    prompt = int(metadata.get("input_tokens") or 0)
    completion = int(metadata.get("output_tokens") or 0)
    hit = int((metadata.get("input_token_details") or {}).get("cache_read") or 0)
    reasoning = int((metadata.get("output_token_details") or {}).get("reasoning") or 0)
    return prompt, min(hit, prompt), completion, reasoning


class RunUsage:
    def __init__(self, model: str):
        self.model = model
        self.total = Counter()
        self.agents: dict[str, Counter] = {}
        self.tasks: dict[str, dict[str, Any]] = {}     # task tool call id -> record, in start order
        self.peak_calls = 0
        self._lock = threading.Lock()

    def _cost(self, hit: int, miss: int, completion: int) -> float:
        try:
            return budget.deepseek_cost_cny(self.model, cache_hit_tokens=hit, cache_miss_tokens=miss,
                                            output_tokens=completion)
        except ValueError:
            return 0.0                                   # an unpriced model: tokens are still counted

    def add_model_call(self, agent: str, task: str | None, metadata: dict[str, Any] | None, seconds: float) -> None:
        prompt, hit, completion, reasoning = read_usage(metadata)
        cost = self._cost(hit, prompt - hit, completion)
        with self._lock:
            self.peak_calls += budget.is_peak()
            for counter in self._counters(agent, task):
                counter.add_call(prompt, hit, completion, reasoning, cost, seconds)

    def count_tool(self, agent: str, task: str | None, tool: str) -> None:
        with self._lock:
            for counter in self._counters(agent, task):
                counter.tool_calls[tool] = counter.tool_calls.get(tool, 0) + 1

    def _counters(self, agent: str, task: str | None) -> list[Counter]:
        counters = [self.total, self.agents.setdefault(agent, Counter())]
        if task is not None and task in self.tasks:
            counters.append(self.tasks[task]["usage"])
        return counters

    def start_task(self, task: str, agent: str, description: str) -> None:
        with self._lock:
            self.tasks[task] = {"task": task, "agent": agent, "description": description,
                                "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "seconds": None, "status": "running", "returned_chars": None, "usage": Counter()}

    def end_task(self, task: str, seconds: float, status: str, returned_chars: int | None = None) -> None:
        with self._lock:
            record = self.tasks.get(task)
            if record is not None:
                record.update(seconds=round(seconds, 2), status=status, returned_chars=returned_chars)

    def total_tokens(self) -> int:
        with self._lock:
            return self.total.total_tokens

    def to_dict(self) -> dict[str, Any]:
        with self._lock:
            return {
                "model": self.model,
                "total": self.total.to_dict(),
                "by_agent": {name: counter.to_dict() for name, counter in sorted(self.agents.items())},
                "tasks": [{**{k: v for k, v in record.items() if k != "usage"}, **record["usage"].to_dict()}
                          for record in self.tasks.values()],
                "model_calls_in_peak_hours": self.peak_calls,
            }
