"""Build backtest_citations from persisted raw S2 pages + resolve v1 dates.

Two passes, both idempotent and re-runnable:
  1. LOAD: parse every data/raw/s2/*.citations.*.json page; keep citing
     papers WITH arXiv IDs (protocol.yaml: arxiv_only_citers); dedupe on
     (cited, citing) — S2's unordered pagination can duplicate across pages.
  2. RESOLVE: for citing IDs with NULL citing_v1_date, batch-resolve v1
     submission dates via the arXiv API id_list endpoint (100/request).

Usage: uv run python scripts/build_backtest_citations.py [--skip-resolve]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from frontier_intel.ingestion.arxiv.client import ArxivClient
from frontier_intel.storage import connect

RAW_DIR = Path("data/raw/s2")
PAGE_NAME = re.compile(r"^(?P<cited>.+)\.citations\.o\d+\..+\.json$")


def load_pages(conn) -> None:
    files = sorted(RAW_DIR.glob("*.citations.o*.json"))
    print(f"[load] {len(files)} raw pages")
    inserted = 0
    skipped_no_arxiv = 0
    for path in files:
        m = PAGE_NAME.match(path.name)
        if not m:
            continue
        cited = m.group("cited").replace("_", "/")  # undo old-style escaping
        try:
            items = json.loads(path.read_bytes()).get("data", [])
        except json.JSONDecodeError:
            print(f"[load] bad JSON: {path.name}")
            continue
        for item in items:
            citing = ((item.get("citingPaper") or {}).get("externalIds") or {}).get("ArXiv")
            if not citing:
                skipped_no_arxiv += 1
                continue
            cur = conn.execute(
                """INSERT OR IGNORE INTO backtest_citations
                   (cited_arxiv_id, citing_arxiv_id) VALUES (?, ?)""",
                (cited, citing),
            )
            inserted += cur.rowcount
    conn.commit()
    total = conn.execute("SELECT COUNT(*) c FROM backtest_citations").fetchone()["c"]
    print(
        f"[load] +{inserted} edges (total {total}); "
        f"{skipped_no_arxiv} non-arXiv citers excluded (protocol: arxiv_only_citers)"
    )


def resolve_v1_dates(conn) -> None:
    rows = conn.execute(
        "SELECT DISTINCT citing_arxiv_id FROM backtest_citations WHERE citing_v1_date IS NULL"
    ).fetchall()
    pending = [r["citing_arxiv_id"] for r in rows]
    n_req = len(pending) // 100 + 1
    print(f"[resolve] {len(pending)} citing papers need v1 dates (~{n_req} requests)")
    if not pending:
        return
    client = ArxivClient()
    # Sustained id_list bursts at 3s tripped the export API's limiter (429s,
    # circuit open). 10s between batches keeps us under it; the script is
    # loop-resumable — every batch commits, only NULLs are re-attempted.
    client.throttle.min_interval = 10.0
    resolved = 0
    try:
        for i in range(0, len(pending), 100):
            batch = pending[i : i + 100]
            entries = client.fetch_by_ids(batch)
            for entry in entries:
                cur = conn.execute(
                    "UPDATE backtest_citations SET citing_v1_date = ? WHERE citing_arxiv_id = ?",
                    (entry.published_at, entry.arxiv_id),
                )
                resolved += 1 if cur.rowcount else 0
            conn.commit()
            if client.throttle.circuit_open:
                print(f"[resolve] circuit open after batch {i // 100} — resume later")
                break
            if (i // 100) % 10 == 9:
                print(f"[resolve] {i + 100}/{len(pending)} attempted, {resolved} resolved")
    finally:
        client.close()
    unresolved = conn.execute(
        "SELECT COUNT(DISTINCT citing_arxiv_id) c FROM backtest_citations"
        " WHERE citing_v1_date IS NULL"
    ).fetchone()["c"]
    print(f"[resolve] resolved {resolved}; {unresolved} still unresolved (reported, not imputed)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-resolve", action="store_true")
    args = parser.parse_args()
    conn = connect()
    load_pages(conn)
    if not args.skip_resolve:
        resolve_v1_dates(conn)


if __name__ == "__main__":
    main()
