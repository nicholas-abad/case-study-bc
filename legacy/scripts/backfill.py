"""One-time backfill: Kaggle metadata snapshot -> baselines + title index,
then e-print download for the last 14 days.

Usage:
  1. Download the snapshot (requires kaggle CLI or manual download):
       kaggle datasets download -d Cornell-University/arxiv -p data/raw/kaggle --unzip
     (file: arxiv-metadata-oai-snapshot.json, ~4GB JSONL)
  2. uv run python scripts/backfill.py [--snapshot PATH] [--days 14]

What it builds:
  * papers rows for the last 12 months in our categories (burst baselines,
    age cohorts — consumed by the detectors branch)
  * title_index rows for ALL CS papers in the snapshot (resolution rung 3;
    titles cited by new papers are often years old, so the index is not
    limited to 12 months)
  * e-print downloads + parsing for the last N days (resumable: raw_items
    natural keys skip already-fetched items)
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from frontier_intel.ingestion.arxiv.client import utcnow_iso
from frontier_intel.ingestion.arxiv.pipeline import CATEGORIES, ingest_day
from frontier_intel.ingestion.arxiv.resolve import normalize_title
from frontier_intel.storage import connect

SNAPSHOT_DEFAULT = Path("data/raw/kaggle/arxiv-metadata-oai-snapshot.json")
BASELINE_MONTHS = 12


def load_snapshot(conn, snapshot_path: Path) -> None:
    """Stream the Kaggle JSONL snapshot into papers (12mo) + title_index (all CS)."""
    cutoff = (date.today() - timedelta(days=30 * BASELINE_MONTHS)).isoformat()
    our_cats = set(CATEGORIES)
    n_papers = 0
    n_titles = 0
    started = time.monotonic()

    with snapshot_path.open() as fh:
        for line_no, line in enumerate(fh, 1):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            cats = set((rec.get("categories") or "").split())
            if not cats & our_cats and not any(c.startswith("cs.") for c in cats):
                continue

            # Title index: every CS paper, all years (cheap, WITHOUT ROWID table)
            title = " ".join((rec.get("title") or "").split())
            arxiv_id = rec.get("id") or ""
            if title and arxiv_id:
                norm = normalize_title(title)
                if len(norm) >= 20:
                    cur = conn.execute(
                        "INSERT OR IGNORE INTO title_index (normalized_title, arxiv_id)"
                        " VALUES (?, ?)",
                        (norm, arxiv_id),
                    )
                    n_titles += cur.rowcount  # count actual inserts, not attempts

            # Baseline papers: our categories, last 12 months only
            if cats & our_cats:
                versions = rec.get("versions") or []
                published = _version_date(versions[0]) if versions else None
                if published and published >= cutoff:
                    conn.execute(
                        """INSERT OR IGNORE INTO papers
                           (arxiv_id, latest_version, title, abstract, primary_category,
                            categories, published_at, updated_at, retrieved_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            arxiv_id,
                            len(versions),
                            title,
                            " ".join((rec.get("abstract") or "").split())[:5000],
                            (rec.get("categories") or "").split()[0],
                            rec.get("categories") or "",
                            published,
                            _version_date(versions[-1]) if versions else None,
                            utcnow_iso(),
                        ),
                    )
                    for pos, author in enumerate(_authors(rec)):
                        conn.execute(
                            "INSERT OR IGNORE INTO paper_authors (arxiv_id, position, name)"
                            " VALUES (?, ?, ?)",
                            (arxiv_id, pos, author),
                        )
                    n_papers += 1

            if line_no % 200_000 == 0:
                conn.commit()
                rate = line_no / (time.monotonic() - started)
                print(
                    f"  {line_no:,} lines | {n_papers:,} baseline papers | "
                    f"{n_titles:,} titles | {rate:,.0f} lines/s"
                )
    conn.commit()
    print(f"snapshot done: {n_papers:,} baseline papers, {n_titles:,} title-index rows")


def _version_date(version: dict) -> str | None:
    """Kaggle 'created' is RFC822, e.g. 'Mon, 2 Apr 2007 19:18:42 GMT'."""
    raw = version.get("created")
    if not raw:
        return None
    try:
        return datetime.strptime(raw, "%a, %d %b %Y %H:%M:%S %Z").strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def _authors(rec: dict) -> list[str]:
    parsed = rec.get("authors_parsed")
    if parsed:
        return [" ".join(reversed([p for p in a[:2] if p])).strip() for a in parsed]
    raw = rec.get("authors") or ""
    return [a.strip() for a in raw.split(",") if a.strip()]


def backfill_eprints(conn, days: int) -> None:
    """Fetch + parse e-prints for recent submission days (resumable).

    No weekday skip: arXiv SUBMISSIONS happen 24/7 — only announcements are
    weekday-bound; skipping weekends silently drops papers.
    """
    day = date.today() - timedelta(days=days)
    while day <= date.today():
        result = ingest_day(conn, day)
        print(f"{day}  seen={result.items_seen} new={result.items_new} errors={result.errors}")
        day += timedelta(days=1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT_DEFAULT)
    parser.add_argument("--days", type=int, default=14, help="e-print backfill window")
    parser.add_argument("--skip-snapshot", action="store_true")
    parser.add_argument("--skip-eprints", action="store_true")
    args = parser.parse_args()

    conn = connect()
    if not args.skip_snapshot:
        if not args.snapshot.exists():
            raise SystemExit(
                f"snapshot not found at {args.snapshot}\n"
                "download: kaggle datasets download -d Cornell-University/arxiv "
                "-p data/raw/kaggle --unzip"
            )
        print("[1/2] Loading Kaggle snapshot (baselines + title index) ...")
        load_snapshot(conn, args.snapshot)
    if not args.skip_eprints:
        print(f"[2/2] Backfilling e-prints for the last {args.days} days (polite rate) ...")
        backfill_eprints(conn, args.days)


if __name__ == "__main__":
    main()
