"""Spec for app/llm.py. Run: pytest tests/test_llm.py

No network: the OpenAI client is a fake that records each embeddings request,
and tokens are counted by a fake counter (one token per word).
"""
from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest

from app import budget, llm
from app.config import Settings


class FakeEmbeddings:
    def __init__(self):
        self.requests: list[list[str]] = []

    def create(self, *, model, input):
        self.requests.append(list(input))
        data = [SimpleNamespace(index=i, embedding=[float(len(text)), 1.0]) for i, text in enumerate(input)]
        data.reverse()                                # the API does not promise order; index does
        return SimpleNamespace(data=data, usage=SimpleNamespace(total_tokens=sum(len(t.split()) for t in input)))


def words(text: str) -> int:
    return len(text.split())


@pytest.fixture
def embedder(tmp_path):
    client = SimpleNamespace(embeddings=FakeEmbeddings())
    settings = Settings(deepseek_api_key="x", openai_api_key="x", cache_dir=tmp_path / "cache")
    ledger = budget.OpenAILedger(tmp_path / "ledger.json")
    return llm.Embedder(settings, client=client, ledger=ledger, count_tokens=words)


# ---- batching ----------------------------------------------------------------

def test_batches_respect_the_token_sum_and_the_input_count():
    assert llm.token_batches([4, 4, 4, 4, 4], max_tokens=10) == [range(0, 2), range(2, 4), range(4, 5)]
    assert llm.token_batches([1] * 5, max_inputs=2) == [range(0, 2), range(2, 4), range(4, 5)]
    assert llm.token_batches([]) == []
    assert llm.token_batches([10, 10], max_tokens=10) == [range(0, 1), range(1, 2)]


def test_an_input_over_the_per_input_limit_is_an_error_not_a_truncation():
    with pytest.raises(ValueError, match="input 1 has 9000 tokens"):
        llm.token_batches([10, 9000])


def test_limits_stay_under_openais_published_ones():
    assert llm.MAX_REQUEST_TOKENS < 300_000 and llm.MAX_REQUEST_INPUTS <= 2048 and llm.MAX_INPUT_TOKENS <= 8192


def test_documents_are_split_by_tokens_not_by_count(embedder):
    # The old fixed batch of 256 could exceed 300,000 tokens per request with 5,700-character chunks.
    embedder.max_request_tokens = 1000
    texts = [" ".join(["w"] * 300) for _ in range(10)]        # 300 "tokens" each
    assert embedder.estimate(texts)["requests"] == 4
    vectors = embedder.embed_documents(texts)
    assert [len(r) for r in embedder.client.embeddings.requests] == [3, 3, 3, 1]
    assert len(vectors) == 10 and all(v == [599.0, 1.0] for v in vectors)


# ---- documents ---------------------------------------------------------------

def test_documents_come_back_in_input_order_and_are_charged(embedder):
    vectors = embedder.embed_documents(["a", "bbb", "cc"])
    assert vectors == [[1.0, 1.0], [3.0, 1.0], [2.0, 1.0]]
    assert embedder.ledger.spent_usd() == pytest.approx(3 * 0.02 / 1e6)
    assert embedder.embed_documents([]) == []


def test_the_estimate_is_logged_before_the_first_request(embedder, caplog):
    seen_before_request = []
    real_create = embedder.client.embeddings.create
    embedder.client.embeddings.create = lambda **kw: (seen_before_request.append(len(caplog.records)), real_create(**kw))[1]
    with caplog.at_level(logging.INFO, logger="app.llm"):
        embedder.embed_documents(["one two three", "four five"])
    assert seen_before_request == [1]
    message = caplog.records[0].getMessage()
    assert "2 texts" in message and "5 tokens" in message and "estimated $" in message and "of the $3.00 cap" in message


def test_estimate_makes_no_request(embedder):
    estimate = embedder.estimate(["one two three", "four five"])
    assert estimate["tokens"] == 5 and estimate["requests"] == 1 and estimate["usd"] == pytest.approx(5 * 0.02 / 1e6)
    assert embedder.client.embeddings.requests == []


def test_no_request_is_made_once_the_cap_is_reached(tmp_path):
    client = SimpleNamespace(embeddings=FakeEmbeddings())
    ledger = budget.OpenAILedger(tmp_path / "ledger.json", cap_usd=1e-9)
    ledger.charge("text-embedding-3-small", "query", input_tokens=1)
    embedder = llm.Embedder(Settings(deepseek_api_key="x", cache_dir=tmp_path), client=client, ledger=ledger, count_tokens=words)
    with pytest.raises(budget.OpenAIBudgetExceeded):
        embedder.embed_documents(["a"])
    with pytest.raises(budget.OpenAIBudgetExceeded):
        embedder.embed_queries(["a"])
    assert client.embeddings.requests == []


# ---- queries -----------------------------------------------------------------

def test_query_vectors_are_cached_on_disk_by_text(embedder, tmp_path):
    first = embedder.embed_queries(["supply chain"])
    again = embedder.embed_queries(["supply chain"])
    assert first == again == [[12.0, 1.0]]
    assert embedder.client.embeddings.requests == [["supply chain"]]           # paid once
    spent = embedder.ledger.spent_usd()
    # A new Embedder (a new process, a second evaluation) reads the same cache.
    other = llm.Embedder(embedder.settings, client=SimpleNamespace(embeddings=FakeEmbeddings()),
                         ledger=embedder.ledger, count_tokens=words)
    assert other.embed_queries(["supply chain"]) == first and other.client.embeddings.requests == []
    assert embedder.ledger.spent_usd() == spent
    embedder.embed_queries(["supply chain "])                                  # a different text is a different key
    assert len(embedder.client.embeddings.requests) == 2


def test_query_cache_is_per_model(embedder):
    embedder.embed_queries(["x"])
    other = llm.Embedder(Settings(deepseek_api_key="x", cache_dir=embedder.settings.cache_dir,
                                  embedding_model="text-embedding-3-large"),
                         client=SimpleNamespace(embeddings=FakeEmbeddings()), ledger=embedder.ledger, count_tokens=words)
    assert other._cache_path("x") != embedder._cache_path("x")


def test_a_damaged_cache_file_is_fetched_again(embedder):
    embedder.embed_queries(["x"])
    embedder._cache_path("x").write_bytes(b"not an array")
    assert embedder.embed_queries(["x"]) == [[1.0, 1.0]] and len(embedder.client.embeddings.requests) == 2


def test_token_counter_falls_back_to_a_character_estimate(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def no_tiktoken(name, *args, **kwargs):
        if name == "tiktoken":
            raise ImportError("no tiktoken here")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_tiktoken)
    count, method = llm.tiktoken_counter("text-embedding-3-small")
    assert count("x" * 100) == 50 and "characters" in method


def test_chat_client_points_at_deepseek():
    chat = llm.ChatLLM(Settings(deepseek_api_key="k"))
    assert str(chat.client.base_url).rstrip("/") == "https://api.deepseek.com"
