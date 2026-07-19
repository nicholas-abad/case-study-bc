"""[HTTP] Wayback Machine client — CDX snapshot lookup + archived-page fetch.

Two calls: cdx() lists archived snapshots of a URL (timestamp + original), and
snapshot() fetches one snapshot's raw bytes via the `id_` (identity) form, which
returns the ORIGINAL page without the Wayback toolbar/rewrite. Polite throttle;
the Internet Archive is a nonprofit.
"""

from __future__ import annotations

import httpx

from frontier_intel.ingestion.throttle import Throttle

CDX = "https://web.archive.org/cdx/search/cdx"
SNAPSHOT = "https://web.archive.org/web/{ts}id_/{url}"
USER_AGENT = "frontier-intel/0.1 (register discovery; polite; contact via repo)"


class WaybackClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 1.0) -> None:
        self._throttle = Throttle(min_interval)
        self._http = http or httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=45
        )

    def cdx(
        self,
        url: str,
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
        limit: int = 20,
        match_type: str | None = None,
    ) -> list[tuple[str, str]]:
        """(timestamp, original_url) for 200-status snapshots of `url`, oldest first,
        deduped by content digest. Empty on failure.

        `match_type` ('prefix'|'host'|'domain') widens the match — e.g. prefix-matching
        a base URL captures its query-string variants (?view=day/week/month). When set,
        pass `url` WITHOUT a query string and filter the returned originals yourself."""
        if self._throttle.circuit_open:
            return []
        params: dict[str, str] = {
            "url": url, "output": "json", "filter": "statuscode:200",
            "collapse": "digest", "limit": str(limit),
        }
        if match_type:
            params["matchType"] = match_type
        if from_ts:
            params["from"] = from_ts
        if to_ts:
            params["to"] = to_ts
        self._throttle.wait()
        try:
            r = self._http.get(CDX, params=params)
            r.raise_for_status()
            rows = r.json()
        except (httpx.HTTPError, ValueError):
            self._throttle.record_failure()
            return []
        self._throttle.record_success()
        # rows[0] is the CDX header: [urlkey, timestamp, original, mime, status, digest, length]
        return [(row[1], row[2]) for row in rows[1:]] if len(rows) > 1 else []

    def snapshot(self, timestamp: str, url: str) -> str | None:
        """Raw archived page text (original, un-rewritten), or None on failure."""
        if self._throttle.circuit_open:
            return None
        self._throttle.wait()
        try:
            r = self._http.get(SNAPSHOT.format(ts=timestamp, url=url))
            r.raise_for_status()
        except httpx.HTTPError:
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        return r.text

    def close(self) -> None:
        self._http.close()
