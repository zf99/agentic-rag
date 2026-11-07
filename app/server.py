"""HTTP API and single-page UI for the 10-K research assistant.

Run from the project root:
    uvicorn app.server:app --host 127.0.0.1 --port 8000      (or: python -m app.server)
then open http://localhost:8000/ or POST to http://localhost:8000/api/chat.

POST /api/chat   body {"question": "...", "stream": false}
  -> 200 JSON, AgentResult.to_dict(): answer, evidence {sql, filings}, steps,
     usage, elapsed, stop_reason, error, truncated. "answer" is always present,
     also when the agent failed (then "error" says why).
  With "stream": true, or an Accept header containing text/event-stream, the
  response is a server-sent event stream instead:
     event: status   data: <step entry>            one per model call and tool call, as they happen
     event: answer   data: {"content": "..."}      the final answer (the README's contract)
     event: result   data: <AgentResult.to_dict()> everything the JSON response would hold
     event: done     data: {}
     ": keep-alive" comment lines while a model call is in flight.
  -> 422 when the question is missing, empty or longer than MAX_QUESTION_CHARS.
GET /api/health  -> {"status": "ok", "chat_model", "embedding_model", "index_chunks"}; 503 without an API key
GET /            -> the UI (app/static/index.html)
"""
from __future__ import annotations

import json
import logging
import queue
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Iterator

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from app import agent
from app.config import load_settings
from app.tools import pdf_tool

log = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_QUESTION_CHARS = 2000
KEEPALIVE_SECONDS = 10.0                 # comment line cadence while waiting on the model
HOST, PORT = "127.0.0.1", 8000

@asynccontextmanager
async def _lifespan(_: FastAPI):
    """Show the app's INFO lines (index reuse or rebuild) next to uvicorn's."""
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("app").setLevel(logging.INFO)
    yield


app = FastAPI(title="10-K research assistant", version="0.1.0", docs_url="/api/docs", redoc_url=None,
              lifespan=_lifespan)


class ChatRequest(BaseModel):
    question: str = Field(max_length=MAX_QUESTION_CHARS)
    stream: bool = False


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")


@app.get("/api/health")
def health() -> JSONResponse:
    try:
        settings = load_settings()
    except RuntimeError as exc:
        return JSONResponse({"status": "error", "error": str(exc)}, status_code=503)
    index = pdf_tool.load_index(settings.index_dir, settings.pdf_dir, model_name=settings.embedding_model)
    return JSONResponse({
        "status": "ok", "chat_model": settings.chat_model, "embedding_model": settings.embedding_model,
        "index_chunks": len(index.chunks) if index is not None else None,
    })


@app.post("/api/chat")
def chat(body: ChatRequest, request: Request):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="question must not be empty")
    if body.stream or "text/event-stream" in request.headers.get("accept", ""):
        return StreamingResponse(
            _event_stream(question), media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return JSONResponse(agent.answer_question(question).to_dict())


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _event_stream(question: str) -> Iterator[str]:
    """Run the agent on a worker thread and relay its steps as they happen."""
    events: queue.Queue[tuple[str, Any]] = queue.Queue()

    def work() -> None:
        try:
            result = agent.answer_question(question, on_step=lambda step: events.put(("status", step)))
        except Exception as exc:                    # answer_question never raises; belt and braces
            error = " ".join(str(exc).split()) or type(exc).__name__
            result = agent.AgentResult(question=question, answer=agent.FAILURE_ANSWER.format(error=error),
                                       stop_reason="error", error=error)
        events.put(("result", result))

    threading.Thread(target=work, name="agent", daemon=True).start()
    while True:
        try:
            kind, payload = events.get(timeout=KEEPALIVE_SECONDS)
        except queue.Empty:
            yield ": keep-alive\n\n"
            continue
        if kind == "status":
            yield _sse("status", payload)
            continue
        yield _sse("answer", {"content": payload.answer})
        yield _sse("result", payload.to_dict())
        yield _sse("done", {})
        return


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    uvicorn.run("app.server:app", host=HOST, port=PORT, log_level="info")
