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
from frontier_intel.ingestion.semanticscholar.client import S2Client, pages_look_complete
from frontier_intel.storage import connect, queries

COHORT = Path("eval/labels/cohort_ids.txt")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit", type=int, default=None, help="cap PENDING papers this run (done ones are free)"
    )
    args = parser.parse_args()

    all_ids = [
        line.strip()
        for line in COHORT.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]

    conn = connect()
    client = S2Client()
    # Filter to pending FIRST so --limit budgets actual work, not file reads
    # (PR #4 review: slicing the raw list let done papers consume the cap).
    pending_ids = []
    skipped = 0
    for arxiv_id in all_ids:
        safe = arxiv_id.replace("/", "_")
        existing = list(client.raw_dir.glob(f"{safe}.citations.o*.json"))
        if existing and pages_look_complete(existing):
            skipped += 1
        else:
            pending_ids.append(arxiv_id)
    ids = pending_ids[: args.limit] if args.limit else pending_ids

    print(
        f"[cohort] {len(all_ids)} total, {skipped} complete on disk, {len(ids)} to fetch; "
        f"auth: {'key' if client.keyed else 'UNAUTH (patient)'}"
    )
    now = utcnow_iso()
    done = failed = 0
    try:
        for n, arxiv_id in enumerate(ids, 1):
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
