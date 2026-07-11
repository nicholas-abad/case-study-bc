"""HN ingestion pipeline: one Algolia day-query -> signal rows + raw hits.

Idempotent per day: raw hits and signals key on objectID (+ arxiv_id), so
re-running refreshes fetch-time state and inserts nothing twice.

Caveats every downstream consumer must respect:
  * value (points) and comments are FETCH-TIME state — they drift after we
    poll. Backtests must never threshold on them; existence/count/timing of
    signals is the only backtestable content.
  * Backfilled history is survivorship-filtered: Algolia indexes only
    non-dead/non-deleted items, so backfill-calibrated thresholds transfer
    directionally, not numerically.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from frontier_intel.ingestion.base import IngestResult, check_yield_floor
from frontier_intel.ingestion.hn.client import HNClient
from frontier_intel.ingestion.hn.extract import extract_arxiv_ids
from frontier_intel.storage import queries

logger = logging.getLogger(__name__)

RAW_DIR = Path("data/raw/hn")
ISO_FMT = "%Y-%m-%dT%H:%M:%SZ"

# arXiv stories run ~8-10/day, seven days a week — HN never sleeps, so the
# floor is checked weekends included. It exists to catch a BROKEN adapter
# (zero yield), not natural variance.
EXPECTED_YIELD_FLOOR = 1


def ingest_day(
    conn: sqlite3.Connection,
    day: date,
    *,
    client: HNClient | None = None,
    raw_dir: Path = RAW_DIR,
) -> IngestResult:
    """Ingest one UTC day of arXiv-mentioning HN stories."""
    client = client or HNClient()
    start = int(datetime.combine(day, time.min, tzinfo=UTC).timestamp())
    end = int(datetime.combine(day + timedelta(days=1), time.min, tzinfo=UTC).timestamp())

    fetched = client.fetch_day(start, end)
    if fetched is None:
        result = IngestResult(source="hn", items_seen=0, items_new=0, errors=1)
        check_yield_floor(result, EXPECTED_YIELD_FLOOR)
        return result
    hits, _raw_response = fetched

    now = datetime.now(UTC).strftime(ISO_FMT)
    items_new = 0
    for hit in hits:
        object_id = str(hit.get("objectID") or "")
        if not object_id:
            logger.warning("HN hit without objectID skipped")
            continue
        _persist_raw_hit(conn, hit, object_id, raw_dir, now)
        arxiv_ids = extract_arxiv_ids(hit)
        if not arxiv_ids:
            # Still counted in items_seen; the raw hit is on disk, so
            # extraction misses stay re-runnable and measurable.
            continue
        created = hit.get("created_at_i")
        if not isinstance(created, int | float):
            logger.warning("HN hit %s has no created_at_i — signals skipped", object_id)
            continue
        event_at = datetime.fromtimestamp(created, tz=UTC).strftime(ISO_FMT)
        for arxiv_id in sorted(arxiv_ids):
            sig = queries.Signal(
                source="hn",
                external_id=object_id,
                arxiv_id=arxiv_id,
                kind="story",
                value=hit.get("points"),
                comments=hit.get("num_comments"),
                event_at=event_at,
                url=f"https://news.ycombinator.com/item?id={object_id}",
            )
            if queries.upsert_signal(conn, sig, observed_at=now):
                items_new += 1
    conn.commit()

    result = IngestResult(source="hn", items_seen=len(hits), items_new=items_new, errors=0)
    check_yield_floor(result, EXPECTED_YIELD_FLOOR)
    return result


def _persist_raw_hit(
    conn: sqlite3.Connection, hit: dict, object_id: str, raw_dir: Path, now: str
) -> None:
    """Persist the raw hit JSON before any interpretation.

    The Algolia index is a moving target (deletions, edits), so the hit as we
    saw it must survive on disk: extraction misses are re-runnable against
    data/raw/hn/ and measurable against raw_items. First write wins — the
    payload file is immutable acquisition, like every raw_items row.
    """
    payload = json.dumps(hit, sort_keys=True, ensure_ascii=False).encode()
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{object_id}.json"
    if not path.exists():
        path.write_bytes(payload)
    queries.record_raw_item(
        conn,
        source="hn",
        natural_key=object_id,
        payload_path=str(path),
        content_hash=hashlib.sha256(payload).hexdigest(),
        retrieved_at=now,
    )
