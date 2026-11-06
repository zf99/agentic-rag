"""Runtime settings: paths, model ids and the Fireworks API key.

Values come from environment variables; a local .env file is loaded first.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

FIREWORKS_BASE_URL = "https://api.fireworks.ai/inference/v1"

DEFAULT_DB_PATH = Path(os.environ.get("FINANCIALS_DB", PROJECT_ROOT / "data" / "financials.db"))
DEFAULT_PDF_DIR = Path(os.environ.get("PDF_DIR", PROJECT_ROOT / "data" / "pdfs"))
DEFAULT_CACHE_DIR = Path(os.environ.get("CACHE_DIR", PROJECT_ROOT / ".cache"))
# Prebuilt filings index ships with the submission; .cache/ is git-ignored, data/index/ is not.
DEFAULT_INDEX_DIR = Path(os.environ.get("INDEX_DIR", PROJECT_ROOT / "data" / "index"))

# Chosen after the tool-calling smoke test (scripts/smoke_test_models.py).
DEFAULT_CHAT_MODEL = "accounts/fireworks/models/qwen3p8-max"
DEFAULT_EMBEDDING_MODEL = "accounts/fireworks/models/qwen3-embedding-8b"


@dataclass(frozen=True)
class Settings:
    fireworks_api_key: str
    chat_model: str = DEFAULT_CHAT_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    db_path: Path = DEFAULT_DB_PATH
    pdf_dir: Path = DEFAULT_PDF_DIR
    cache_dir: Path = DEFAULT_CACHE_DIR
    index_dir: Path = DEFAULT_INDEX_DIR


def load_settings() -> Settings:
    """Build Settings from the environment; fails fast without an API key."""
    key = os.environ.get("FIREWORKS_API_KEY", "")
    if not key:
        raise RuntimeError(
            "FIREWORKS_API_KEY is not set. Copy .env.example to .env and fill it in."
        )
    return Settings(
        fireworks_api_key=key,
        chat_model=os.environ.get("FIREWORKS_MODEL", DEFAULT_CHAT_MODEL),
        embedding_model=os.environ.get("FIREWORKS_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
    )
