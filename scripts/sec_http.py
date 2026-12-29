"""Polite HTTP access to sec.gov and data.sec.gov for the data scripts.

The SEC asks automated clients to identify themselves and to keep the request
rate low. The User-Agent comes from the SEC_USER_AGENT environment variable (a
name and an e-mail address, set in .env). Its value is never printed, logged or
written to a file by these scripts.

    from sec_http import PoliteSession
    with PoliteSession() as session:
        response = session.get("https://data.sec.gov/submissions/CIK0000320193.json")
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
USER_AGENT_VARIABLE = "SEC_USER_AGENT"
ALLOWED_HOSTS = ("sec.gov", "www.sec.gov", "data.sec.gov")
MIN_INTERVAL_SECONDS = 0.6               # at most ~1.7 requests per second
RETRY_STATUS = (403, 429, 500, 502, 503, 504)
RETRY_PAUSES_SECONDS = (15, 45, 120)     # one pause per retry; the SEC blocks a noisy client for minutes
BLOCK_MARKER = "Your Request Originates from an Undeclared Automated Tool"


def sec_user_agent() -> str:
    """The declared User-Agent for SEC requests; raises when SEC_USER_AGENT is unset."""
    if not os.environ.get(USER_AGENT_VARIABLE):
        try:
            from dotenv import load_dotenv
        except ImportError:
            pass
        else:
            load_dotenv(PROJECT_ROOT / ".env")
    value = os.environ.get(USER_AGENT_VARIABLE, "").strip()
    if not value:
        raise RuntimeError(
            f"{USER_AGENT_VARIABLE} is not set. The SEC requires automated clients to identify "
            f"themselves: add {USER_AGENT_VARIABLE}=\"Your Name your.email@example.com\" to .env "
            "(see https://www.sec.gov/os/accessing-edgar-data)."
        )
    return value


def sec_headers() -> dict[str, str]:
    """Request headers for sec.gov: the declared User-Agent and gzip."""
    return {"User-Agent": sec_user_agent(), "Accept-Encoding": "gzip, deflate"}


def utc_now() -> str:
    """Current UTC time as ISO-8601 with a Z suffix, to the second."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class PoliteSession(requests.Session):
    """A requests session for the SEC: declared User-Agent, a minimum interval
    between requests, a host allow-list and patient retries.

    Every request made through the session is throttled, so helpers that call
    session.get() directly (scripts/download_filings.py) are rate-limited too.
    """

    def __init__(self, min_interval: float = MIN_INTERVAL_SECONDS) -> None:
        super().__init__()
        self.headers.update(sec_headers())
        self.min_interval = min_interval
        self.request_count = 0
        self._last_request = 0.0

    def request(self, method, url, **kwargs):  # noqa: D102 - same contract as requests.Session.request
        host = (urlparse(url).hostname or "").lower()
        if host not in ALLOWED_HOSTS:
            raise ValueError(f"refusing to request {host or url!r}: only {', '.join(ALLOWED_HOSTS)} are allowed")
        kwargs.setdefault("timeout", 120)
        response = None
        for attempt in range(len(RETRY_PAUSES_SECONDS) + 1):
            wait = self.min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            self.request_count += 1
            response = super().request(method, url, **kwargs)
            if response.status_code not in RETRY_STATUS or attempt == len(RETRY_PAUSES_SECONDS):
                return response
            pause = RETRY_PAUSES_SECONDS[attempt]
            print(f"  HTTP {response.status_code} from {host}; waiting {pause}s before retry {attempt + 1}")
            time.sleep(pause)
        return response


def get_checked(session: requests.Session, url: str) -> requests.Response:
    """GET that raises on an HTTP error or on the SEC's 'undeclared automated tool' page."""
    response = session.get(url)
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "")
    if "html" in content_type and BLOCK_MARKER in response.text:
        raise RuntimeError(f"SEC blocked the request for {url}. Wait a few minutes and retry.")
    return response
