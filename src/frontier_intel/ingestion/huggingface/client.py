"""[HTTP] HuggingFace daily-papers client.

The only module in the huggingface package allowed to touch the network. Raw
pages are written to data/raw/huggingface/ before the pipeline parses them so
acquisition is never repeated (parsing is re-runnable; downloads are not).
Payloads for the same day legitimately drift across polls (upvotes
accumulate), so raw files are hash-suffixed instead of overwritten.

Endpoint contract (live-probed):
  * GET /api/daily_papers?date=YYYY-MM-DD&p=N — no auth, paginated via p.
  * Termination is a page returning []. A Link: rel="next" header appears
    even on the final non-empty page, so Link is NOT a termination signal.
  * Missing days (weekends, holidays, pre-2023-05) are HTTP 200 with [] —
    there is no 404.
  * Future dates are HTTP 400. 4xx (except 429/408) are permanent,
    non-retryable, and touch neither side of the backoff/circuit; 429/408 are
    the retryable 4xx (the server asked us to slow down) and feed
    record_failure; 5xx feeds record_failure.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from frontier_intel.ingestion.throttle import Throttle

logger = logging.getLogger(__name__)

API = "https://huggingface.co/api/daily_papers"
USER_AGENT = "frontier-intel/0.1 (research prototype; polite; contact via repo)"
DEFAULT_RAW_DIR = Path("data/raw/huggingface")
MAX_PAGES = 100  # ~30 items/page; a real day never comes close — runaway-loop guard
RETRYABLE_4XX = {408, 429}


@dataclass(frozen=True)
class RawPage:
    page: int
    blob: bytes
    path: Path  # where THIS blob is persisted — the pipeline records exactly this


def page_path(day: date, page: int, blob: bytes, raw_dir: Path = DEFAULT_RAW_DIR) -> Path:
    """Raw-persistence convention; hash-suffixed because payloads drift across polls."""
    digest = hashlib.sha256(blob).hexdigest()[:12]
    return raw_dir / f"{day.isoformat()}.p{page}.{digest}.json"


class HFPapersClient:
    def __init__(self, raw_dir: Path = DEFAULT_RAW_DIR, http: httpx.Client | None = None) -> None:
        self.raw_dir = raw_dir
        self.throttle = Throttle(min_interval_seconds=1.0)
        self._client = http or httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30
        )

    def fetch_day(self, day: date) -> list[RawPage] | None:
        """All non-empty pages for one featured day, persisted raw before return.

        Each RawPage carries the exact path its blob was persisted to, so the
        pipeline's raw_items rows always reference a file that exists.
        Returns None only on permanent failure (4xx, invalid body, or retries
        exhausted) — a partial day must never masquerade as a complete one.
        """
        pages: list[RawPage] = []
        for page in range(MAX_PAGES):
            blob = self._fetch_page(day, page)
            if blob is None:
                return None
            try:
                items = json.loads(blob)
            except json.JSONDecodeError:
                logger.error("hf_papers day=%s p=%d returned invalid JSON", day, page)
                return None
            if not isinstance(items, list):
                # Valid JSON but not a list (e.g. an error object with HTTP
                # 200): termination can't be determined — fail fast instead
                # of paginating garbage to MAX_PAGES.
                logger.error("hf_papers day=%s p=%d returned non-list JSON", day, page)
                return None
            if items == []:
                return pages  # an empty array is the ONLY termination signal
            path = self._persist(day, page, blob)
            pages.append(RawPage(page=page, blob=blob, path=path))
        logger.error("hf_papers day=%s exceeded %d pages — treating as failure", day, MAX_PAGES)
        return None

    def _fetch_page(self, day: date, page: int) -> bytes | None:
        for _attempt in range(3):
            if self.throttle.circuit_open:
                logger.error("hf_papers circuit open; aborting day fetch")
                return None
            self.throttle.wait()
            try:
                resp = self._client.get(API, params={"date": day.isoformat(), "p": page})
            except httpx.HTTPError as exc:
                self.throttle.record_failure()
                logger.warning("hf_papers fetch day=%s p=%d err=%s", day, page, exc)
                continue
            if resp.status_code >= 500 or resp.status_code in RETRYABLE_4XX:
                self.throttle.record_failure()
                logger.warning("hf_papers day=%s p=%d http=%d", day, page, resp.status_code)
                continue
            if 400 <= resp.status_code < 500:
                # Permanent (e.g. future date): non-retryable; touches
                # NEITHER side of the throttle — a malformed request says
                # nothing about source health.
                logger.error(
                    "hf_papers day=%s p=%d http=%d (permanent)", day, page, resp.status_code
                )
                return None
            self.throttle.record_success()
            return resp.content
        return None

    def _persist(self, day: date, page: int, blob: bytes) -> Path:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        path = page_path(day, page, blob, self.raw_dir)
        if not path.exists():  # immutable acquisition layer
            path.write_bytes(blob)
        return path

    def close(self) -> None:
        self._client.close()


def utcnow_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
