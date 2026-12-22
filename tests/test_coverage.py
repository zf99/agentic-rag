"""Spec for app/coverage.py and app/config.py. Run: pytest tests/test_coverage.py"""
from __future__ import annotations

from pathlib import Path

import pytest

from app import config, coverage
from app.coverage import V1, Coverage

ROOT = Path(__file__).resolve().parents[1]
WIDER = Coverage(sql_years=(("AAPL", 2019, 2026), ("MSFT", 2019, 2026), ("GOOGL", 2019, 2025)),
                 filings=(("AAPL", (2023, 2024, 2025, 2026)), ("MSFT", (2023, 2024, 2025, 2026)),
                          ("GOOGL", (2023, 2024, 2025))))


def test_v1_sentences_are_the_ones_the_take_home_prompt_used():
    assert V1.sql_years_phrase() == "2023-2025"
    assert V1.filings_phrase() == "the six 10-K filings (AAPL, MSFT, GOOGL; fiscal years 2024 and 2025)"
    assert V1.filing_years == (2024, 2025) and V1.filing_years_label() == "FY2024 and FY2025"
    assert V1.uncovered_example() == "FY2023 narrative" and V1.years_are_two()
    assert V1.comparatives_sentence() == ("so the FY2024 filing can supply FY2023 and FY2022 amounts; "
                                          "the FY2023 10-K itself is not available.")


def test_the_constant_matches_the_data_on_disk():
    assert coverage.read_coverage(ROOT / "data" / "financials.db", ROOT / "data" / "pdfs") == V1


def test_a_wider_dataset_names_the_company_that_ends_earlier():
    assert WIDER.sql_years_phrase() == "2019-2026 (GOOGL 2019-2025)"
    assert WIDER.filings_phrase() == ("the eleven 10-K filings (AAPL and MSFT: fiscal years 2023 to 2026; "
                                      "GOOGL: fiscal years 2023 to 2025)")
    assert WIDER.filing_years == (2023, 2024, 2025, 2026) and WIDER.filing_years_label() == "FY2023 to FY2026"
    assert WIDER.uncovered_example() == "narrative from before FY2023" and not WIDER.years_are_two()
    assert WIDER.has_filing("AAPL", 2026) and not WIDER.has_filing("GOOGL", 2026) and WIDER.filing_count == 11


def test_filings_are_read_from_file_names_only(tmp_path):
    for name in ("AAPL_FY2025_10-K.pdf", "AAPL_FY2024_10-K.pdf", "MSFT_FY2025_10-K.pdf", "notes.pdf", "AAPL_FY2025_10-Q.pdf"):
        (tmp_path / name).write_bytes(b"")
    assert coverage.filings_in(tmp_path) == (("AAPL", (2024, 2025)), ("MSFT", (2025,)))
    with pytest.raises(ValueError):
        coverage.read_coverage(ROOT / "data" / "financials.db", tmp_path / "empty")


# ---- settings ----------------------------------------------------------------

def test_settings_need_the_deepseek_and_openai_keys_but_not_fireworks(monkeypatch):
    for name in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "FIREWORKS_API_KEY", "DATASET"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(RuntimeError, match="DEEPSEEK_API_KEY and OPENAI_API_KEY are not set"):
        config.load_settings()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "d")
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
        config.load_settings()
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    settings = config.load_settings()
    assert settings.fireworks_api_key == "" and settings.chat_model == "deepseek-flash"
    assert settings.embedding_model == "text-embedding-3-small" and settings.deepseek_base_url == "https://api.deepseek.com"
    assert settings.dataset == "v1" and settings.db_path == config.DEFAULT_DB_PATH


def test_datasets_keep_v1_and_v2_apart(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "d")
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    v2 = config.load_settings("v2")
    assert v2.dataset == "v2" and v2.db_path == ROOT / "data" / "v2" / "financials.db"
    assert v2.pdf_dir == ROOT / "data" / "v2" / "pdfs" and v2.index_dir == ROOT / "data" / "v2" / "index"
    monkeypatch.setenv("DATASET", "v2")
    assert config.load_settings().dataset == "v2" and config.load_settings("v1").dataset == "v1"
    with pytest.raises(ValueError, match="unknown dataset"):
        config.dataset("v3")
