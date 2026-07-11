"""HuggingFace daily-papers pipeline: featured papers -> signals.

CORROBORATION-ONLY source. An HF feature is community curation, not an
independent event stream. Upvotes/comments are cumulative fetch-time state:
the per-day rows are NOT a time series — value/comments refresh on every
re-poll (the CLI re-polls a 7-day window by design because values drift).
Backtests must EXCLUDE this source's value/comments and key on
existence/timing (event_at, first observed_at) only.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from datetime import UTC, date, datetime

from frontier_intel.ingestion.base import IngestResult, check_yield_floor
from frontier_intel.ingestion.huggingface.client import HFPapersClient, utcnow_iso
from frontier_intel.ingestion.huggingface.parse import entry_count, parse_day
from frontier_intel.storage import queries

logger = logging.getLogger(__name__)

SOURCE = "hf_papers"

# HF features ~10-30 papers on weekdays; zero on a weekday means a broken
# adapter, not a quiet day. Weekend lists are legitimately empty, so the
# floor is checked WEEKDAYS ONLY (mirrors arxiv/pipeline.py).
EXPECTED_YIELD_FLOOR = 1


def ingest_day(
    conn: sqlite3.Connection,
    day: date,
    *,
    client: HFPapersClient | None = None,
) -> IngestResult:
    """Ingest one featured day. Idempotent; re-polls refresh value/comments."""
    if day > datetime.now(UTC).date():
        # The endpoint 400s on future dates; never even ask.
        logger.info("hf_papers: %s is in the future — skipping without HTTP", day)
        return IngestResult(source=SOURCE, items_seen=0, items_new=0, errors=0)

    client = client or HFPapersClient()
    pages = client.fetch_day(day)
    if pages is None:
        result = IngestResult(source=SOURCE, items_seen=0, items_new=0, errors=1)
        if day.weekday() < 5:
            check_yield_floor(result, EXPECTED_YIELD_FLOOR)
        return result

    now = utcnow_iso()
    for page in pages:
        # Keyed by the raw-byte hash and recording the EXACT path the client
        # persisted this blob to — raw_items rows always reference a file
        # that exists. Volatile unread fields minting extra snapshots is the
        # accepted cost of exact file/DB correspondence (bounded; documented
        # trade-off from the PR review).
        digest = hashlib.sha256(page.blob).hexdigest()
        queries.record_raw_item(
            conn,
            source=SOURCE,
            natural_key=f"{day.isoformat()}:p{page.page}:{digest[:12]}",
            payload_path=str(page.path),
            content_hash=digest,
            retrieved_at=now,
        )

    blobs = [page.blob for page in pages]
    signals, skipped = parse_day(blobs, day)
    if skipped:
        logger.warning("hf_papers day=%s skipped %d malformed/non-arXiv entries", day, skipped)

    new = 0
    for sig in signals:
        if queries.upsert_signal(conn, sig, observed_at=now):
            new += 1
    conn.commit()

    result = IngestResult(source=SOURCE, items_seen=entry_count(blobs), items_new=new, errors=0)
    if day.weekday() < 5:
        check_yield_floor(result, EXPECTED_YIELD_FLOOR)
    return result
