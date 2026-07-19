"""[HTTP] OpenRouter rankings fetch — the live per-model usage endpoint.

OpenRouter's public /rankings page is client-rendered; the data comes from an
undocumented frontend JSON endpoint (discovered via a one-time headless-browser
network trace — production needs no browser). It returns per-model inference
usage (prompt/completion tokens + request count) for BOTH open and closed models,
no auth. Historic reconstruction is done separately via WaybackClient (the page
was server-rendered with the data embedded until ~2026, and the API URL itself is
archived from mid-2026) — see pipeline.py.
"""

from __future__ import annotations

import httpx

from frontier_intel.ingestion.throttle import Throttle

RANKINGS = "https://openrouter.ai/api/frontend/v1/rankings/models"
# Wayback targets (pipeline.py): the API url (JSON, 2026+) and the page (RSC, 2023-25).
API_BASE_URL = RANKINGS  # prefix-matched in CDX to catch ?view= variants
PAGE_URL = "https://openrouter.ai/rankings"
VIEWS = ("day", "week", "month", "trending")
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
}


class OpenRouterClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 1.0) -> None:
        self._throttle = Throttle(min_interval)
        self._http = http or httpx.Client(headers=BROWSER, follow_redirects=True, timeout=45)

    def fetch_rankings(self, view: str = "month") -> str | None:
        """Raw JSON text of the live rankings for one view, or None on failure."""
        if self._throttle.circuit_open:
            return None
        self._throttle.wait()
        try:
            r = self._http.get(RANKINGS, params={"view": view})
            r.raise_for_status()
        except httpx.HTTPError:
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        return r.text

    def close(self) -> None:
        self._http.close()
