"""Shared test setup: offline tests can neither spend money nor touch the real ledger.

Runs before any test module imports app.config, whose load_dotenv() does not
override variables that are already set. With RUN_INTEGRATION=1 the real keys
from .env and the real usage/ directory are used, because those tests do spend.
"""
import os
import tempfile

if not os.environ.get("RUN_INTEGRATION"):
    for _name in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "FIREWORKS_API_KEY"):
        os.environ[_name] = "test-only"
    os.environ["USAGE_DIR"] = tempfile.mkdtemp(prefix="usage-")
    os.environ["CACHE_DIR"] = tempfile.mkdtemp(prefix="cache-")
os.environ["LANGSMITH_TRACING"] = "false"
