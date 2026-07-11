"""Acquire S2 citation pages for the frozen cohort sample.

Cohort papers are mostly low-citation (one page each). Resumable exactly
like the label acquisition. With S2_API_KEY: ~15 min; unauthenticated:
patient mode, potentially hours.

Usage: uv run python scripts/acquire_s2_cohort.py [--limit N]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from frontier_intel.ingestion.arxiv.client import utcnow_iso
from frontier_intel.ingestion.semanticscholar.client import S2Client
from frontier_intel.storage import connect, queries

COHORT = Path("eval/labels/cohort_ids.txt")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="cap papers this run (resumable)")
    args = parser.parse_args()

    ids = [
        line.strip()
        for line in COHORT.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    if args.limit:
        ids = ids[: args.limit]

    conn = connect()
    client = S2Client()
    print(f"[cohort] {len(ids)} papers; auth: {'key' if client.keyed else 'UNAUTH (patient)'}")
    now = utcnow_iso()
    done = failed = skipped = 0
    try:
        for n, arxiv_id in enumerate(ids, 1):
            safe = arxiv_id.replace("/", "_")
            if list(client.raw_dir.glob(f"{safe}.citations.o*.json")):
                skipped += 1
                continue
            pages = client.fetch_all_citations(arxiv_id)
            if pages is None:
                # 404s happen (withdrawn papers); count and continue
                failed += 1
                continue
            for page in pages:
                queries.record_raw_item(
                    conn,
                    source="s2_citations",
                    natural_key=f"{arxiv_id}:o{page.offset}:{page.path.name.split('.')[-2]}",
                    payload_path=str(page.path),
                    content_hash=page.path.name.split(".")[-2],
                    retrieved_at=now,
                )
            conn.commit()
            done += 1
            if n % 25 == 0:
                print(f"[cohort] {n}/{len(ids)} (done={done} skipped={skipped} failed={failed})")
    finally:
        client.close()
    print(f"[cohort] finished: done={done} skipped={skipped} failed={failed}")


if __name__ == "__main__":
    main()
