"""Metadata-ONLY arXiv ingestion for a day range (no e-print downloads).

The live citation-burst test on a late-2025 cohort needs the candidate
papers' metadata, not their reference lists — citation edges come from
Semantic Scholar. `fi ingest arxiv` always downloads e-prints too (and
max_eprints=0 is a trap: `0 or 10_000` = unlimited), so this reuses just the
metadata half of the pipeline. Idempotent (upsert on arxiv_id); resumable.

Usage: uv run python scripts/ingest_metadata.py --since 2025-08-01 --until 2025-10-31
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

from frontier_intel.ingestion.arxiv.client import ArxivClient, utcnow_iso
from frontier_intel.ingestion.arxiv.pipeline import CATEGORIES
from frontier_intel.storage import connect, queries


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", required=True)
    args = ap.parse_args()

    start, end = date.fromisoformat(args.since), date.fromisoformat(args.until)
    conn = connect()
    client = ArxivClient()
    total_seen = total_new = total_err = 0
    day = start
    try:
        while day <= end:
            now = utcnow_iso()
            entries, page_errors = client.fetch_day(day, CATEGORIES)
            new = 0
            for e in entries:
                queries.record_raw_item(
                    conn,
                    source="arxiv_meta",
                    natural_key=f"{e.arxiv_id}v{e.version}",
                    payload_path=None,
                    content_hash="meta",
                    retrieved_at=now,
                )
                if queries.upsert_paper(
                    conn,
                    queries.PaperMeta(
                        arxiv_id=e.arxiv_id,
                        latest_version=e.version,
                        title=e.title,
                        abstract=e.abstract,
                        primary_category=e.primary_category,
                        categories=e.categories,
                        published_at=e.published_at,
                        updated_at=e.updated_at,
                        retrieved_at=now,
                        authors=e.authors,
                    ),
                ):
                    new += 1
            conn.commit()
            total_seen += len(entries)
            total_new += new
            total_err += page_errors
            print(f"{day}  seen={len(entries)} new={new} errors={page_errors}", flush=True)
            day += timedelta(days=1)
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    print(f"TOTAL seen={total_seen} new={total_new} errors={total_err}", flush=True)


if __name__ == "__main__":
    main()
