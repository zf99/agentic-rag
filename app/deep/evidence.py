"""Numbered evidence log of a report run: one JSON line per data-tool call.

Every call of run_sql, search_filings and verify_quote made by any agent of a
run gets an id (E001, E002, ...) and a line in runs/<run_id>/evidence.jsonl
with the arguments, the full result, and which agent and which subagent call
made it. The tool's reply to the model starts with the id, and the report
cites it after every number and quotation, so a reader (or app/deep/checks.py)
can go from a sentence to the query or the excerpt behind it.

The file is written only by this module; the agents' file tools are denied
write access to it (app/deep/agent.py).
"""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EVIDENCE_FILE = "evidence.jsonl"
ID_PATTERN = re.compile(r"\bE(\d{3,})\b")


def evidence_id(number: int) -> str:
    return f"E{number:03d}"


class EvidenceLog:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._count = len(load(self.path)) if self.path.exists() else 0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    def __len__(self) -> int:
        return self._count

    def record(self, tool: str, args: dict[str, Any], result: dict[str, Any], *, ok: bool,
               agent: str = "main", task: str | None = None, elapsed: float = 0.0) -> str:
        """Append one call and return its id. Thread-safe: subagents run in parallel."""
        with self._lock:
            self._count += 1
            identifier = evidence_id(self._count)
            line = {"id": identifier, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "tool": tool, "agent": agent, "task": task, "ok": ok, "elapsed": round(elapsed, 3),
                    "args": args, "result": result}
            with open(self.path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
        return identifier


def load(path: Path) -> list[dict[str, Any]]:
    text = Path(path).read_text(encoding="utf-8") if Path(path).exists() else ""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def by_id(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {record["id"]: record for record in records}


def cited_ids(text: str) -> list[str]:
    """Evidence ids mentioned in a text, in order of first appearance."""
    seen: dict[str, None] = {}
    for match in ID_PATTERN.finditer(text):
        seen.setdefault(f"E{match.group(1)}")
    return list(seen)
