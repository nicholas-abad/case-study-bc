"""[HTTP] Fetch a conference virtual-site JSON (one GET per venue-year).

Files are large (14-27MB) but static — published once per conference. Polite:
real UA, generous timeout, no retries hammering (a miss is a yield-floor error
upstream, not a retry loop).
"""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)

USER_AGENT = "frontier-intel/0.1 (register discovery; polite; contact via repo)"


class ConferenceClient:
    def __init__(self, http: httpx.Client | None = None) -> None:
        self._http = http or httpx.Client(
            follow_redirects=True,
            timeout=httpx.Timeout(120.0, connect=15.0),  # 27MB files on slow links
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )

    def fetch_json(self, url: str) -> dict | list | None:
        """The venue-year JSON, parsed. None on HTTP error or non-JSON (the
        pipeline treats that as a zero-yield source)."""
        try:
            resp = self._http.get(url)
        except httpx.HTTPError as exc:
            logger.error("conference: GET %s failed: %s", url, exc)
            return None
        if resp.status_code >= 400:
            logger.error("conference: GET %s -> HTTP %d", url, resp.status_code)
            return None
        try:
            return resp.json()
        except ValueError:
            logger.error("conference: %s returned non-JSON", url)
            return None

    def close(self) -> None:
        self._http.close()
