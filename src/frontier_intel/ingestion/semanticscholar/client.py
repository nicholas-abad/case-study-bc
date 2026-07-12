"""[HTTP] Semantic Scholar Graph API client — citation-page acquisition.

Backtest-critical and RACE-SENSITIVE: the /citations endpoint hard-caps
pagination at offset+limit < 10,000 with no sort or date filter, and DPO
(2305.18290) sits at ~9,574 citations and growing — once a paper crosses the
cap its early-citation history becomes unreconstructable via this endpoint.
Every fetched page is therefore persisted raw (data/raw/s2/ + raw_items):
these files may end up being the only durable copy.

Auth: uses S2_API_KEY from the environment when present (dedicated 1 req/s);
unauthenticated requests share a global pool and are 429-heavy — the client
tolerates that with patient exponential backoff rather than failing.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

API = "https://api.semanticscholar.org/graph/v1"
USER_AGENT = "frontier-intel/0.1 (research prototype; polite; contact via repo)"
DEFAULT_RAW_DIR = Path("data/raw/s2")
PAGE_LIMIT = 1000
OFFSET_CAP = 10_000  # offset + limit must be < 10,000 (verified live)
CITATION_FIELDS = "externalIds,publicationDate,title"


@dataclass(frozen=True)
class CitationPage:
    arxiv_id: str  # the CITED paper
    offset: int
    items: list[dict]
    path: Path  # persisted raw page


class S2Client:
    def __init__(self, raw_dir: Path = DEFAULT_RAW_DIR, http: httpx.Client | None = None) -> None:
        self.raw_dir = raw_dir
        api_key = os.environ.get("S2_API_KEY", "").strip()
        headers = {"User-Agent": USER_AGENT}
        if api_key:
            headers["x-api-key"] = api_key
        self.keyed = bool(api_key)
        self.min_interval = 1.1 if self.keyed else 3.0
        self._last_request = 0.0
        self._client = http or httpx.Client(headers=headers, follow_redirects=True, timeout=60)

    def fetch_all_citations(self, arxiv_id: str) -> list[CitationPage] | None:
        """Every retrievable citation page for one paper, persisted raw.

        Returns None on unrecoverable failure. Hitting the 10k offset cap
        logs an ERROR (permanent data truncation for this paper) but returns
        what was retrieved — partial early-history is still valuable.
        """
        pages: list[CitationPage] = []
        offset = 0
        while offset < OFFSET_CAP - 1:
            # offset + limit must be STRICTLY < 10,000: the final page shrinks
            # to 999 items so the cap's last sliver is still retrievable.
            limit = min(PAGE_LIMIT, OFFSET_CAP - offset - 1)
            blob = self.get_with_patience(
                f"{API}/paper/arXiv:{arxiv_id}/citations",
                params={"fields": CITATION_FIELDS, "limit": limit, "offset": offset},
            )
            if blob is None:
                logger.error("s2 citations %s offset=%d unrecoverable", arxiv_id, offset)
                return pages or None
            try:
                payload = json.loads(blob)
                items = payload.get("data", [])
            except (json.JSONDecodeError, AttributeError):
                logger.error("s2 citations %s offset=%d bad JSON", arxiv_id, offset)
                return pages or None
            # ALWAYS persist — including empty pages. The empty page is the
            # resumability sentinel: without it, zero-citation papers and
            # exact-multiple-of-1000 papers have no on-disk proof of
            # completion and get re-fetched on every run (PR #4 review).
            path = self._persist(arxiv_id, offset, blob)
            if not items:
                return pages  # empty page persisted above = completion sentinel
            pages.append(CitationPage(arxiv_id=arxiv_id, offset=offset, items=items, path=path))
            if len(items) < limit:
                return pages
            offset += limit
        logger.error(
            "s2 citations %s HIT THE 10k OFFSET CAP — early history beyond this "
            "is permanently unreachable via this endpoint (Datasets API is the recovery path)",
            arxiv_id,
        )
        return pages

    def paper_meta(self, arxiv_id: str) -> dict | None:
        """Citation count + basics for one paper (cap monitoring, cohorts)."""
        blob = self.get_with_patience(
            f"{API}/paper/arXiv:{arxiv_id}",
            params={"fields": "citationCount,externalIds,publicationDate,title"},
        )
        if blob is None:
            return None
        try:
            return json.loads(blob)
        except json.JSONDecodeError:
            return None

    # ------------------------------------------------------------------ http
    def get_with_patience(self, url: str, params: dict) -> bytes | None:
        """GET with polite spacing and 429-tolerant exponential backoff.

        Unauthenticated S2 shares a global pool: 429s are NORMAL, not errors.
        We back off up to ~2 minutes and try many times before giving up.
        """
        backoff = 4.0
        for attempt in range(12):
            elapsed = time.monotonic() - self._last_request
            if elapsed < self.min_interval:
                time.sleep(self.min_interval - elapsed)
            self._last_request = time.monotonic()
            try:
                resp = self._client.get(url, params=params)
            except httpx.HTTPError as exc:
                logger.warning("s2 network error (attempt %d): %s", attempt + 1, exc)
                time.sleep(backoff)
                backoff = min(backoff * 2, 120)
                continue
            if resp.status_code == 200:
                return resp.content
            if resp.status_code == 404:
                logger.warning("s2 404 for %s", url)
                return None
            if resp.status_code == 429 or resp.status_code >= 500:
                logger.info(
                    "s2 http=%d (attempt %d) — backing off %.0fs",
                    resp.status_code,
                    attempt + 1,
                    backoff,
                )
                time.sleep(backoff)
                backoff = min(backoff * 2, 120)
                continue
            logger.error("s2 http=%d — permanent for %s", resp.status_code, url)
            return None
        logger.error("s2 gave up after retries: %s", url)
        return None

    def _persist(self, arxiv_id: str, offset: int, blob: bytes) -> Path:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(blob).hexdigest()[:12]
        safe_id = arxiv_id.replace("/", "_")
        path = self.raw_dir / f"{safe_id}.citations.o{offset}.{digest}.json"
        if not path.exists():
            path.write_bytes(blob)
        return path

    def close(self) -> None:
        self._client.close()


def pages_look_complete(page_files: list[Path]) -> bool:
    """True iff a paper's on-disk page set is complete.

    Complete = the highest-offset page is SHORT (fewer items than its page
    limit) or empty. A full final page means more pages were pending when a
    previous run died. Shared by every acquisition script (PR #4 review:
    the cohort script had no completeness check at all — partial fetches
    were silently truncated forever).
    """
    import json as _json

    if not page_files:
        return False
    last = max(page_files, key=lambda p: int(p.name.split(".o")[1].split(".")[0]))
    try:
        items = _json.loads(last.read_bytes()).get("data", [])
    except (_json.JSONDecodeError, AttributeError):
        return False
    return len(items) < PAGE_LIMIT
