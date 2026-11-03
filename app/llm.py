"""Thin wrapper around the Fireworks OpenAI-compatible API."""
from __future__ import annotations

from typing import Any

from openai import OpenAI

from app.config import FIREWORKS_BASE_URL, Settings


class LLM:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(api_key=settings.fireworks_api_key, base_url=FIREWORKS_BASE_URL)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ):
        """One chat completion. Returns the raw response so callers can read
        tool_calls, content and usage."""
        kwargs: dict[str, Any] = {
            "model": model or self.settings.chat_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        return self.client.chat.completions.create(**kwargs)

    def embed(self, texts: list[str], model: str | None = None) -> list[list[float]]:
        response = self.client.embeddings.create(
            model=model or self.settings.embedding_model, input=texts
        )
        return [item.embedding for item in response.data]
