"""Runtime settings: paths, model ids and API keys.

Values come from environment variables; a local .env file is loaded first.
Chat goes to DeepSeek and embeddings to OpenAI. The Fireworks key is optional:
only a judge hosted there needs it.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
FIREWORKS_BASE_URL = "https://api.fireworks.ai/inference/v1"

DEFAULT_DB_PATH = Path(os.environ.get("FINANCIALS_DB", PROJECT_ROOT / "data" / "financials.db"))
DEFAULT_PDF_DIR = Path(os.environ.get("PDF_DIR", PROJECT_ROOT / "data" / "pdfs"))
DEFAULT_CACHE_DIR = Path(os.environ.get("CACHE_DIR", PROJECT_ROOT / ".cache"))
# Prebuilt filings index ships with the repository; .cache/ is git-ignored, data/index/ is not.
DEFAULT_INDEX_DIR = Path(os.environ.get("INDEX_DIR", PROJECT_ROOT / "data" / "index"))
# Spend ledger and run log (app/budget.py). Tests point this at a temporary directory.
DEFAULT_USAGE_DIR = Path(os.environ.get("USAGE_DIR", PROJECT_ROOT / "usage"))

# deepseek-flash is the default; deepseek-v4-pro is tried only where an evaluation shows flash is not enough.
DEFAULT_CHAT_MODEL = "deepseek-flash"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


@dataclass(frozen=True)
class Dataset:
    """One self-contained set of inputs: a database, its filings and their index."""

    name: str
    db_path: Path
    pdf_dir: Path
    index_dir: Path


# v1 is the take-home's data and the regression baseline; it is never modified.
# v2 adds years, filings and the cash-flow table (docs/decisions.md).
DATASETS: dict[str, Dataset] = {
    "v1": Dataset("v1", DEFAULT_DB_PATH, DEFAULT_PDF_DIR, DEFAULT_INDEX_DIR),
    "v2": Dataset("v2", PROJECT_ROOT / "data" / "v2" / "financials.db",
                  PROJECT_ROOT / "data" / "v2" / "pdfs", PROJECT_ROOT / "data" / "v2" / "index"),
}
DEFAULT_DATASET = "v1"


def dataset(name: str | None = None) -> Dataset:
    """The named dataset; None means the DATASET environment variable, else v1."""
    name = name or os.environ.get("DATASET") or DEFAULT_DATASET
    if name not in DATASETS:
        raise ValueError(f"unknown dataset {name!r}; choose one of {sorted(DATASETS)}")
    return DATASETS[name]


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    openai_api_key: str = ""
    fireworks_api_key: str = ""           # optional: only a judge hosted on Fireworks uses it
    deepseek_base_url: str = DEEPSEEK_BASE_URL
    chat_model: str = DEFAULT_CHAT_MODEL
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    db_path: Path = DEFAULT_DB_PATH
    pdf_dir: Path = DEFAULT_PDF_DIR
    cache_dir: Path = DEFAULT_CACHE_DIR
    index_dir: Path = DEFAULT_INDEX_DIR
    dataset: str = DEFAULT_DATASET


def load_settings(dataset_name: str | None = None) -> Settings:
    """Build Settings from the environment; fails fast without the two required keys."""
    missing = [name for name in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY") if not os.environ.get(name)]
    if missing:
        raise RuntimeError(
            f"{' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} not set. "
            "Copy .env.example to .env and fill it in."
        )
    data = dataset(dataset_name)
    return Settings(
        deepseek_api_key=os.environ["DEEPSEEK_API_KEY"],
        openai_api_key=os.environ["OPENAI_API_KEY"],
        fireworks_api_key=os.environ.get("FIREWORKS_API_KEY", ""),
        deepseek_base_url=os.environ.get("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL),
        chat_model=os.environ.get("DEEPSEEK_MODEL", DEFAULT_CHAT_MODEL),
        embedding_model=os.environ.get("OPENAI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
        db_path=data.db_path, pdf_dir=data.pdf_dir, index_dir=data.index_dir, dataset=data.name,
    )
