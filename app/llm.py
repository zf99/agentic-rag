"""The two model clients: DeepSeek for chat, OpenAI for embeddings.

They are separate on purpose. Chat and embeddings come from different
providers with different keys, limits and budgets, and nothing but the
embedder may spend OpenAI money without going through the ledger.

Spec: tests/test_llm.py.
"""
from __future__ import annotations

import hashlib
import logging
import math
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np
from openai import OpenAI

from app import budget
from app.config import Settings

log = logging.getLogger(__name__)

# OpenAI embedding limits (API reference, read on 2026-12-21): 8,192 tokens per
# input, 2,048 inputs per request, 300,000 tokens summed over one request.
MAX_INPUT_TOKENS = 8191
MAX_REQUEST_INPUTS = 2048
MAX_REQUEST_TOKENS = 250_000             # margin under the 300,000 limit
FALLBACK_CHARS_PER_TOKEN = 2.0           # without tiktoken: overestimates tokens, tables included
QUERY_CACHE_DIR = "query_embeddings"

TokenCounter = Callable[[str], int]


class ChatLLM:
    """The DeepSeek chat client (OpenAI-compatible). app.agent wraps its create() in an adapter."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url)


def tiktoken_counter(model: str) -> tuple[TokenCounter, str]:
    """(count function, name of the method). Falls back to a character estimate
    when tiktoken or its encoding file is unavailable, e.g. offline."""
    try:
        import tiktoken

        try:
            encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")
        encoding.encode("warm up")
        return (lambda text: len(encoding.encode(text, disallowed_special=()))), f"tiktoken {encoding.name}"
    except Exception as exc:                          # missing package, no network for the encoding file
        log.warning("tiktoken is unavailable (%s); estimating tokens as characters / %s",
                    type(exc).__name__, FALLBACK_CHARS_PER_TOKEN)
        return (lambda text: math.ceil(len(text) / FALLBACK_CHARS_PER_TOKEN)), "characters / 2"


def token_batches(token_counts: Sequence[int], *, max_tokens: int = MAX_REQUEST_TOKENS,
                  max_inputs: int = MAX_REQUEST_INPUTS, max_input_tokens: int = MAX_INPUT_TOKENS) -> list[range]:
    """Consecutive index ranges whose token sums and sizes fit one embedding request.

    Raises ValueError for a single input over the per-input limit: sending it
    would fail, and truncating it silently would index text nobody reads.
    """
    batches: list[range] = []
    start, total = 0, 0
    for i, count in enumerate(token_counts):
        if count > max_input_tokens:
            raise ValueError(f"input {i} has {count} tokens; the limit per input is {max_input_tokens}")
        if i > start and (total + count > max_tokens or i - start >= max_inputs):
            batches.append(range(start, i))
            start, total = i, 0
        total += count
    if len(token_counts) > start:
        batches.append(range(start, len(token_counts)))
    return batches


class Embedder:
    """OpenAI embeddings behind the spending cap.

    embed_documents: token-aware batches, the estimate logged before the first
    request. embed_queries: one vector per text, cached on disk by the text, so
    repeated evaluations do not pay twice. Every request is checked against the
    ledger first and charged to it afterwards with the tokens the API reports.
    """

    def __init__(self, settings: Settings, *, client: Any | None = None,
                 ledger: budget.OpenAILedger | None = None,
                 count_tokens: TokenCounter | None = None, cache_dir: Path | None = None):
        self.settings = settings
        self.model = settings.embedding_model
        self.client = client if client is not None else OpenAI(api_key=settings.openai_api_key)
        self.ledger = ledger if ledger is not None else budget.OpenAILedger()
        self._count, self.count_method = (count_tokens, "injected") if count_tokens else (None, "")
        self.max_request_tokens = MAX_REQUEST_TOKENS
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(settings.cache_dir) / QUERY_CACHE_DIR

    def count_tokens(self, text: str) -> int:
        if self._count is None:
            self._count, self.count_method = tiktoken_counter(self.model)
        return self._count(text)

    def estimate(self, texts: Sequence[str]) -> dict[str, Any]:
        """Tokens, USD and request count for embedding these texts; no request is made."""
        counts = [self.count_tokens(text) for text in texts]
        tokens = sum(counts)
        return {"texts": len(texts), "tokens": tokens, "max_input_tokens": max(counts, default=0),
                "usd": budget.openai_cost_usd(self.model, input_tokens=tokens),
                "requests": len(token_batches(counts, max_tokens=self.max_request_tokens)),
                "counted_with": self.count_method, "counts": counts}

    def _request(self, texts: Sequence[str], purpose: str, estimate_usd: float = 0.0) -> list[list[float]]:
        self.ledger.check(estimate_usd)
        response = self.client.embeddings.create(model=self.model, input=list(texts))
        usage = getattr(response, "usage", None)
        tokens = getattr(usage, "total_tokens", None) or getattr(usage, "prompt_tokens", None)
        if tokens is None:                            # never leave a request uncharged
            tokens = sum(self.count_tokens(text) for text in texts)
        self.ledger.charge(self.model, purpose, input_tokens=int(tokens))
        vectors = [item.embedding for item in sorted(response.data, key=lambda item: item.index)]
        if len(vectors) != len(texts):
            raise ValueError(f"embedding response has {len(vectors)} vectors for {len(texts)} inputs")
        return vectors

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed many texts in as few requests as the limits allow. Logs the estimate first."""
        texts = list(texts)
        if not texts:
            return []
        estimate = self.estimate(texts)
        spent = self.ledger.spent_usd()
        log.info("embedding %d texts with %s: about %s tokens (%s), estimated $%.4f in %d request(s); "
                 "OpenAI spend so far $%.4f of the $%.2f cap",
                 len(texts), self.model, f"{estimate['tokens']:,}", estimate["counted_with"], estimate["usd"],
                 estimate["requests"], spent, self.ledger.cap_usd)
        self.ledger.check(estimate["usd"])
        vectors: list[list[float]] = []
        for batch in token_batches(estimate["counts"], max_tokens=self.max_request_tokens):
            batch_usd = budget.openai_cost_usd(self.model, input_tokens=sum(estimate["counts"][i] for i in batch))
            vectors.extend(self._request([texts[i] for i in batch], "index build", batch_usd))
        return vectors

    def _cache_path(self, text: str) -> Path:
        digest = hashlib.sha256(f"{self.model}\n{text}".encode("utf-8")).hexdigest()
        return self.cache_dir / self.model.replace("/", "_") / f"{digest}.npy"

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text, from the local cache when this exact text was embedded before."""
        vectors: list[list[float] | None] = []
        for text in texts:
            path = self._cache_path(text)
            cached = None
            if path.is_file():
                try:
                    cached = np.load(path, allow_pickle=False).astype(np.float32).tolist()
                except (OSError, ValueError):         # a damaged cache file is paid for again
                    cached = None
            if cached is None:
                cached = self._request([text], "query")[0]
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    np.save(path, np.asarray(cached, dtype=np.float32), allow_pickle=False)
                except OSError:
                    log.warning("could not write the query embedding cache at %s", path, exc_info=True)
            vectors.append(cached)
        return vectors      # type: ignore[return-value]
