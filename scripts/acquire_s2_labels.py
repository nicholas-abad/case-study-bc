"""Acquire S2 citation pages for all label anchor + control papers.

RACE-SENSITIVE (run FIRST, before other harness work): the S2 /citations
endpoint caps retrievable citations at ~9,999/paper with no date filter —
DPO (2305.18290) is at ~9,574 and growing. Raw pages persisted by the client
may become the only durable copy of the early-citation history.

Resumable: papers whose page files already exist on disk are re-fetched only
if --refresh is passed; raw_items natural keys make re-recording a no-op.

Usage: uv run python scripts/acquire_s2_labels.py [--refresh]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from frontier_intel.ingestion.arxiv.client import utcnow_iso
from frontier_intel.ingestion.semanticscholar.client import S2Client
from frontier_intel.storage import connect, queries

LABELS_DIR = Path("eval/labels")
ID_PATTERN = re.compile(r'arxiv:\s*"([^"]+)"')


def label_paper_ids() -> list[str]:
    """All anchor + control arXiv IDs from the pre-registered label files."""
    ids: list[str] = []
    for name in ("breakouts.yaml", "non_winners.yaml"):
        text = (LABELS_DIR / name).read_text()
        ids.extend(ID_PATTERN.findall(text))
    seen: set[str] = set()
    ordered = []
    for i in ids:
        if i not in seen:
            seen.add(i)
            ordered.append(i)
    return ordered


def _looks_complete(pages: list[Path]) -> bool:
    """A paper's page set is complete iff its highest-offset page is short
    (fewer than the 1000-item page limit) — a full final page means more
    pages were pending when a previous run died."""
    import json as _json

    last = max(pages, key=lambda p: int(p.name.split(".o")[1].split(".")[0]))
    try:
        items = _json.loads(last.read_bytes()).get("data", [])
    except _json.JSONDecodeError:
        return False
    return len(items) < 1000


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="re-fetch even if pages exist")
    args = parser.parse_args()

    ids = label_paper_ids()
    print(f"[acquire] {len(ids)} label/control papers: {', '.join(ids)}")

    conn = connect()
    client = S2Client()
    print(f"[acquire] auth: {'API key' if client.keyed else 'UNAUTHENTICATED (patient mode)'}")
    now = utcnow_iso()
    failures = 0

    try:
        for n, arxiv_id in enumerate(ids, 1):
            safe = arxiv_id.replace("/", "_")
            existing = list(client.raw_dir.glob(f"{safe}.citations.o*.json"))
            if existing and not args.refresh and _looks_complete(existing):
                print(f"[{n}/{len(ids)}] {arxiv_id}: {len(existing)} pages on disk — skipping")
                continue
            if existing:
                print(f"[{n}/{len(ids)}] {arxiv_id}: partial on disk — re-fetching")

            meta = client.paper_meta(arxiv_id)
            count = (meta or {}).get("citationCount", "?")
            print(f"[{n}/{len(ids)}] {arxiv_id}: citationCount={count} — fetching pages...")
            pages = client.fetch_all_citations(arxiv_id)
            if pages is None:
                print(f"[{n}/{len(ids)}] {arxiv_id}: FAILED")
                failures += 1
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
            total = sum(len(p.items) for p in pages)
            print(f"[{n}/{len(ids)}] {arxiv_id}: {len(pages)} pages, {total} citation records")
    finally:
        client.close()

    print(f"[acquire] done — {failures} failures")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
