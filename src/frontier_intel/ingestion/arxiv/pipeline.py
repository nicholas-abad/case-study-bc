"""arXiv ingestion pipeline: metadata -> e-prints -> parsed rows.

Orchestrates client [HTTP] + pure parsers + storage. Idempotent end-to-end:
re-running a day re-fetches nothing already in raw_items and re-inserts
nothing already keyed in derived tables.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Mapping
from datetime import date

from frontier_intel.ingestion.arxiv.affiliations import (
    extract_acknowledgements,
    extract_affiliation_spans,
)
from frontier_intel.ingestion.arxiv.client import ArxivClient, utcnow_iso
from frontier_intel.ingestion.arxiv.references import PARSER_VERSION, extract_references
from frontier_intel.ingestion.arxiv.resolve import resolve_all
from frontier_intel.ingestion.base import IngestResult, check_yield_floor
from frontier_intel.storage import queries

logger = logging.getLogger(__name__)

CATEGORIES = ["cs.LG", "cs.CL", "cs.AI"]

# ~250 weekday papers observed in the spike; weekends/holidays are quiet, so
# the floor is deliberately low — it exists to catch a BROKEN adapter (zero
# yield on a weekday), not natural variance.
EXPECTED_YIELD_FLOOR = 1


class TitleIndex(Mapping):
    """Lazy read-through view of the title_index table (avoids loading ~2M rows)."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get(self, key: str, default=None):
        row = self._conn.execute(
            "SELECT arxiv_id FROM title_index WHERE normalized_title = ?", (key,)
        ).fetchone()
        return row["arxiv_id"] if row else default

    def __getitem__(self, key: str):
        value = self.get(key)
        if value is None:
            raise KeyError(key)
        return value

    def __iter__(self):
        raise NotImplementedError("iteration over the full index is not supported")

    def __len__(self) -> int:
        return self._conn.execute("SELECT COUNT(*) AS c FROM title_index").fetchone()["c"]


def ingest_day(
    conn: sqlite3.Connection,
    day: date,
    *,
    client: ArxivClient | None = None,
    max_eprints: int | None = None,
) -> IngestResult:
    """Ingest one submission day: metadata for all papers, e-prints + parse for each."""
    client = client or ArxivClient()
    now = utcnow_iso()
    title_index = TitleIndex(conn)

    entries, page_errors = client.fetch_day(day, CATEGORIES)
    new_papers = 0
    errors = page_errors

    for entry in entries:
        natural_key = f"{entry.arxiv_id}v{entry.version}"
        queries.record_raw_item(
            conn,
            source="arxiv_meta",
            natural_key=natural_key,
            payload_path=None,
            content_hash="meta",  # metadata is stored relationally, not as a blob
            retrieved_at=now,
        )
        if queries.upsert_paper(
            conn,
            queries.PaperMeta(
                arxiv_id=entry.arxiv_id,
                latest_version=entry.version,
                title=entry.title,
                abstract=entry.abstract,
                primary_category=entry.primary_category,
                categories=entry.categories,
                published_at=entry.published_at,
                updated_at=entry.updated_at,
                retrieved_at=now,
                authors=entry.authors,
            ),
        ):
            new_papers += 1
    conn.commit()

    # E-prints: papers never parsed OR parsed by an older parser version.
    # Day filter applied in SQL BEFORE the limit — otherwise backlog rows
    # (e.g. Kaggle backfill) consume the cap and the day silently starves.
    pending = queries.unparsed_paper_ids(
        conn,
        parser_version=PARSER_VERSION,
        among_ids=[e.arxiv_id for e in entries],
        limit=max_eprints or 10_000,
    )

    for arxiv_id in pending:
        if client.throttle.circuit_open:
            logger.error("circuit open; stopping e-print fetches for the day")
            break
        payload = client.fetch_eprint(arxiv_id)
        if payload is None:
            errors += 1
            continue
        queries.record_raw_item(
            conn,
            source="arxiv_eprint",
            natural_key=arxiv_id,
            payload_path=payload.payload_path,
            content_hash=payload.content_hash,
            retrieved_at=utcnow_iso(),
        )
        refs = extract_references(payload.files)
        resolved = resolve_all(refs, title_index)
        queries.store_parsed_eprint(
            conn,
            queries.ParsedEprint(
                arxiv_id=arxiv_id,
                source_kind=payload.source_kind,
                refs=tuple(resolved),
                affiliation_spans=tuple(extract_affiliation_spans(payload.files.tex)),
                acknowledgements=extract_acknowledgements(payload.files.tex),
                observed_at=utcnow_iso(),
                parser_version=PARSER_VERSION,
            ),
        )
        conn.commit()

    result = IngestResult(
        source="arxiv",
        items_seen=len(entries),
        items_new=new_papers,
        errors=errors,
    )
    if day.weekday() < 5:  # arXiv announces weekdays only
        check_yield_floor(result, EXPECTED_YIELD_FLOOR)
    return result
