"""Brave Search API client — a real, ToS-clean web-search backend for the
per-person moves watch (the source-agnostic replacement for the dead Reddit API:
one search surfaces the rumor wherever it was indexed — Reddit, LinkedIn, news).

Uses the Search product (raw results: titles/URLs/snippets), NOT Answers — we
want evidence to gate + corroborate ourselves, never an LLM's summary to trust.
Needs BRAVE_SEARCH_API_KEY in env; missing key or any HTTP error -> search
returns None (the pipeline records an error, like every offline source).
"""

from __future__ import annotations

import logging
import os
import time

import httpx

logger = logging.getLogger(__name__)

_URL = "https://api.search.brave.com/res/v1/web/search"
_UA = "frontier-intel-research/0.1 (moves watch; low-volume, read-only)"
_MIN_INTERVAL_S = 1.1  # Brave free tier is ~1 query/sec


class BraveSearchClient:
    def __init__(self) -> None:
        self._key = os.environ.get("BRAVE_SEARCH_API_KEY")
        self._client = httpx.Client(
            timeout=20,
            headers={"User-Agent": _UA, "Accept": "application/json", "Accept-Encoding": "gzip"},
        )
        self._last = 0.0

    def _throttle(self) -> None:
        wait = _MIN_INTERVAL_S - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def search(
        self, query: str, *, count: int = 10, freshness: str | None = None
    ) -> list[dict] | None:
        """Web results for `query` (raw dicts: title/url/description/page_age), or
        None on missing key / HTTP error. `freshness` (pd|pw|pm|py) biases recency
        for a routine watch; leave None to search all-time (catches older rumors)."""
        if not self._key:
            logger.warning("brave: no BRAVE_SEARCH_API_KEY in env — search unavailable")
            return None
        self._throttle()
        params: dict[str, object] = {"q": query, "count": count}
        if freshness:
            params["freshness"] = freshness
        try:
            r = self._client.get(_URL, params=params, headers={"X-Subscription-Token": self._key})
            r.raise_for_status()
            return r.json().get("web", {}).get("results", []) or []
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("brave: search %r failed (%s)", query, type(exc).__name__)
            return None

    def close(self) -> None:
        self._client.close()
