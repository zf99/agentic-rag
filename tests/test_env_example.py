"""The example env file ships with the project; it must never carry real values."""
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"


def test_env_example_has_no_values():
    for line in EXAMPLE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        assert value == "", f"{key} has a value in .env.example; keep secrets in .env"
