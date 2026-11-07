"""Spec for app/server.py. Run: pytest tests/test_server.py

No network and no model: agent.answer_question is replaced by a fake that
replays three steps through on_step and returns a fixed AgentResult.
"""
from __future__ import annotations

import json
import time

import pytest
from fastapi.testclient import TestClient

from app import agent, server
from app.config import Settings
from app.tools import pdf_tool

ANSWER = "Apple's total net revenue was $416.2 billion in FY2025 (income_statements)."
STEPS = [
    {"step": 1, "type": "model", "content": "", "tool_calls": ["run_sql"], "tool_choice": "auto",
     "finish_reason": "tool_calls", "reasoning": None, "usage": {"prompt_tokens": 2000, "completion_tokens": 100,
     "reasoning_tokens": 20, "cached_tokens": 0}, "seconds": 1.2},
    {"step": 1, "type": "tool", "name": "run_sql", "purpose": "Apple FY2025 revenue",
     "arguments": {"sql": "SELECT revenue FROM income_statements"}, "ok": True, "duplicate": False, "seconds": 0.01},
    {"step": 2, "type": "model", "content": ANSWER, "tool_calls": [], "tool_choice": "auto", "finish_reason": "stop",
     "reasoning": None, "usage": {"prompt_tokens": 2200, "completion_tokens": 80, "reasoning_tokens": 10,
     "cached_tokens": 2000}, "seconds": 0.9},
]


def fake_answer(question, *, on_step=None, settings=None, max_steps=agent.MAX_STEPS):
    result = agent.AgentResult(question=question, answer=ANSWER, elapsed=2.2)
    for step in STEPS:
        result.steps.append(step)
        if step["type"] == "model":
            result.usage.add(step["usage"])
        if on_step:
            on_step(step)
    result.evidence["sql"].append({"purpose": "Apple FY2025 revenue", "sql": "SELECT revenue FROM income_statements",
                                   "columns": ["revenue"], "rows": [[416161000000]], "truncated": False, "error": None})
    return result


def failing_answer(question, *, on_step=None, settings=None, max_steps=agent.MAX_STEPS):
    return agent.AgentResult(question=question, answer=agent.FAILURE_ANSWER.format(error="boom"),
                             stop_reason="error", error="boom")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(agent, "answer_question", fake_answer)
    return TestClient(server.app)


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for frame in text.split("\n\n"):
        name, data = None, []
        for line in frame.splitlines():
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].strip())
        if name and data:
            events.append((name, json.loads("\n".join(data))))
    return events


# ---- JSON ----------------------------------------------------------------------

def test_chat_returns_json_with_a_top_level_answer_and_evidence(client):
    response = client.post("/api/chat", json={"question": "What was Apple's revenue in FY2025?"})
    assert response.status_code == 200 and response.headers["content-type"].startswith("application/json")
    payload = response.json()
    assert payload["answer"] == ANSWER and payload["stop_reason"] == "answer" and payload["error"] is None
    assert payload["evidence"]["sql"][0]["rows"] == [[416161000000]] and payload["evidence"]["filings"] == []
    assert payload["usage"]["calls"] == 2 and [s["type"] for s in payload["steps"]] == ["model", "tool", "model"]
    assert payload["truncated"] is False and payload["question"] == "What was Apple's revenue in FY2025?"


def test_question_is_stripped_before_the_agent_sees_it(client, monkeypatch):
    seen = {}

    def spy(question, **kw):
        seen["question"] = question
        return fake_answer(question, **kw)

    monkeypatch.setattr(agent, "answer_question", spy)
    client.post("/api/chat", json={"question": "  padded?  "})
    assert seen["question"] == "padded?"


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "   "}, {"question": "x" * (server.MAX_QUESTION_CHARS + 1)},
                                  {"question": 42}])
def test_bad_questions_are_422(client, body):
    assert client.post("/api/chat", json=body).status_code == 422


def test_agent_failure_still_answers_with_an_error_field(client, monkeypatch):
    monkeypatch.setattr(agent, "answer_question", failing_answer)
    payload = client.post("/api/chat", json={"question": "anything"}).json()
    assert payload["answer"] == agent.FAILURE_ANSWER.format(error="boom")
    assert payload["stop_reason"] == "error" and payload["error"] == "boom"


# ---- SSE -----------------------------------------------------------------------

def test_accept_header_switches_to_server_sent_events(client):
    response = client.post("/api/chat", json={"question": "q"}, headers={"Accept": "text/event-stream"})
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert [name for name, _ in events] == ["status", "status", "status", "answer", "result", "done"]
    assert [data["type"] for name, data in events if name == "status"] == ["model", "tool", "model"]
    answer = dict(events)["answer"]
    assert answer == {"content": ANSWER}                       # the README's SSE contract
    result = dict(events)["result"]
    assert result["evidence"]["sql"][0]["purpose"] == "Apple FY2025 revenue" and result["usage"]["calls"] == 2


def test_stream_flag_in_the_body_also_streams(client):
    response = client.post("/api/chat", json={"question": "q", "stream": True})
    assert response.headers["content-type"].startswith("text/event-stream")
    assert ("answer", {"content": ANSWER}) in parse_sse(response.text)


def test_stream_carries_agent_failures_as_an_answer_too(client, monkeypatch):
    monkeypatch.setattr(agent, "answer_question", failing_answer)
    events = dict(parse_sse(client.post("/api/chat", json={"question": "q", "stream": True}).text))
    assert events["answer"]["content"].startswith("The assistant could not complete")
    assert events["result"]["error"] == "boom"


def test_keep_alive_comments_while_the_model_is_slow(client, monkeypatch):
    monkeypatch.setattr(server, "KEEPALIVE_SECONDS", 0.05)

    def slow(question, **kw):
        time.sleep(0.2)
        return fake_answer(question, **kw)

    monkeypatch.setattr(agent, "answer_question", slow)
    text = client.post("/api/chat", json={"question": "q", "stream": True}).text
    assert ": keep-alive" in text and ("answer", {"content": ANSWER}) in parse_sse(text)


def test_streaming_validation_errors_are_plain_422(client):
    assert client.post("/api/chat", json={"question": " "}, headers={"Accept": "text/event-stream"}).status_code == 422


# ---- health and UI -------------------------------------------------------------

def test_health_reports_models_and_index_size(client, monkeypatch):
    monkeypatch.setattr(server, "load_settings", lambda: Settings(fireworks_api_key="x"))
    monkeypatch.setattr(pdf_tool, "load_index", lambda *a, **k: pdf_tool.FilingsIndex([object()] * 3, None, None, {}))
    payload = client.get("/api/health").json()
    assert payload["status"] == "ok" and payload["index_chunks"] == 3
    assert payload["chat_model"] and payload["embedding_model"]


def test_health_without_an_api_key_is_503(client, monkeypatch):
    def no_key():
        raise RuntimeError("FIREWORKS_API_KEY is not set")

    monkeypatch.setattr(server, "load_settings", no_key)
    response = client.get("/api/health")
    assert response.status_code == 503 and "FIREWORKS_API_KEY" in response.json()["error"]


def test_health_reports_a_missing_index(client, monkeypatch):
    monkeypatch.setattr(server, "load_settings", lambda: Settings(fireworks_api_key="x"))
    monkeypatch.setattr(pdf_tool, "load_index", lambda *a, **k: None)
    assert client.get("/api/health").json()["index_chunks"] is None


def test_ui_is_served_at_the_root(client):
    response = client.get("/")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    assert "/api/chat" in response.text and "text/event-stream" in response.text
