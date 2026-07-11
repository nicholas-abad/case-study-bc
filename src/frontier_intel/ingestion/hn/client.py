"""[HTTP] Hacker News client over the Algolia Search API (search_by_date).

The only module in the hn package allowed to touch the network. One request
covers one UTC day — the CLI's per-day loop IS the time-slicing. Algolia caps
total retrievable hits per query at 1,000, and a day of arXiv stories runs
~10, far under it; if a day ever reports >= 1,000 hits we log an ERROR (data
gap) rather than attempt sub-slicing in v1.

Query is 'arxiv', NOT 'arxiv.org': Algolia requires every token to match, and
title-only mentions like "arXiv:2312.00752" lack the 'org' token.
"""

from __future__ import annotations

import logging

import httpx

from frontier_intel.ingestion.throttle import Throttle

logger = logging.getLogger(__name__)

API = "https://hn.algolia.com/api/v1/search_by_date"
USER_AGENT = "frontier-intel/0.1 (research prototype; polite; contact via repo)"
HITS_PER_PAGE = 1000  # accepted by Algolia; the 1,000 cap is on total retrievable hits


class HNClient:
    def __init__(self) -> None:
        self.throttle = Throttle(min_interval_seconds=1.0)
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30
        )

    def fetch_day(self, start_epoch: int, end_epoch: int) -> tuple[list[dict], bytes] | None:
        """arXiv-mentioning stories created in [start_epoch, end_epoch).

        Returns (hits, raw_response_bytes), or None when retries are exhausted
        (5xx/network) or the request is permanently rejected (4xx).
        """
        params = {
            "query": "arxiv",
            "tags": "story",
            "numericFilters": f"created_at_i>={start_epoch},created_at_i<{end_epoch}",
            "hitsPerPage": HITS_PER_PAGE,
        }
        for _attempt in range(3):
            if self.throttle.circuit_open:
                logger.error("HN Algolia circuit open; aborting day fetch")
                return None
            self.throttle.wait()
            try:
                resp = self._client.get(API, params=params)
            except httpx.HTTPError as exc:
                self.throttle.record_failure()
                logger.warning("HN fetch network error: %s — retrying", exc)
                continue
            if resp.status_code >= 500:
                self.throttle.record_failure()
                logger.warning("HN fetch http=%d — retrying", resp.status_code)
                continue
            if resp.status_code >= 400:
                # Permanent: the request itself is wrong; retrying cannot help.
                logger.error("HN fetch http=%d — permanent error, not retrying", resp.status_code)
                return None
            try:
                payload = resp.json()
            except ValueError:
                self.throttle.record_failure()
                logger.warning("HN fetch returned unparseable JSON — retrying")
                continue
            self.throttle.record_success()
            hits = payload.get("hits", [])
            if len(hits) >= HITS_PER_PAGE:
                logger.error(
                    "HN day window returned %d hits — at Algolia's retrievable cap; "
                    "anything beyond it is a DATA GAP (no sub-slicing in v1)",
                    len(hits),
                )
            return hits, resp.content
        logger.error("HN day fetch failed after retries — data gap")
        return None

    def close(self) -> None:
        self._client.close()
