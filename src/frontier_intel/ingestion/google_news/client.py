"""[HTTP] Google News RSS search client — the always-on per-person moves watch.

One polite GET per register person: a search feed scoped to move-language.
Google News RSS is unauthenticated; we throttle via the shared Throttle to stay
a good citizen.
"""

from __future__ import annotations

import urllib.parse

import httpx

from frontier_intel.ingestion.throttle import Throttle

RSS = "https://news.google.com/rss/search"
USER_AGENT = "frontier-intel/0.1 (register moves watch; polite; contact via repo)"
# Recall-oriented move-language OR-group appended to each person query.
MOVE_QUERY = "(joins OR joined OR leaving OR left OR founded OR hires OR recruits OR departs)"


class GoogleNewsClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 1.5) -> None:
        self._throttle = Throttle(min_interval)
        self._http = http or httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30
        )

    def search_person(self, person: str) -> str | None:
        """RSS XML for `"Person" <move-cues>`, or None on fetch failure."""
        if self._throttle.circuit_open:
            return None
        q = f'"{person}" {MOVE_QUERY}'
        self._throttle.wait()
        try:
            r = self._http.get(
                RSS,
                params={"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"},
            )
            r.raise_for_status()
        except httpx.HTTPError:
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        return r.text

    def close(self) -> None:
        self._http.close()


def query_url(person: str) -> str:
    """The exact RSS URL for a person (provenance/debugging)."""
    q = urllib.parse.quote(f'"{person}" {MOVE_QUERY}')
    return f"{RSS}?q={q}&hl=en-US&gl=US&ceid=US:en"
