"""Populate backtest_papers: label anchors + controls + cohort, with v1 dates.

Anchor/control IDs come from the pre-registered label YAMLs; cohort IDs from
the frozen eval/labels/cohort_ids.txt. Own-paper v1 dates are resolved via
the arXiv API id_list endpoint (batched, polite). Idempotent.

Usage: uv run python scripts/build_backtest_roster.py
"""

from __future__ import annotations

from pathlib import Path

import yaml

from frontier_intel.ingestion.arxiv.client import ArxivClient
from frontier_intel.storage import connect

LABELS = Path("eval/labels")


def collect() -> list[tuple[str, str, str | None]]:
    """(arxiv_id, role, label_id) triples from the frozen inputs."""
    rows: list[tuple[str, str, str | None]] = []
    breakouts = yaml.safe_load((LABELS / "breakouts.yaml").read_text())
    for label in breakouts["labels"]:
        for anchor in label["anchor_papers"]:
            rows.append((str(anchor["arxiv"]), "anchor", label["id"]))
    non_winners = yaml.safe_load((LABELS / "non_winners.yaml").read_text())
    for control in non_winners["controls"]:
        for anchor in control["anchor_papers"]:
            rows.append((str(anchor["arxiv"]), "control", control["id"]))
    for line in (LABELS / "cohort_ids.txt").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            rows.append((line, "cohort", None))
    return rows


def main() -> None:
    conn = connect()
    rows = collect()
    for arxiv_id, role, label_id in rows:
        conn.execute(
            """INSERT OR IGNORE INTO backtest_papers (arxiv_id, role, label_id)
               VALUES (?, ?, ?)""",
            (arxiv_id, role, label_id),
        )
    conn.commit()

    pending = [
        r["arxiv_id"]
        for r in conn.execute("SELECT arxiv_id FROM backtest_papers WHERE v1_date IS NULL")
    ]
    print(f"[roster] {len(rows)} papers; resolving v1 dates for {len(pending)}")
    if pending:
        client = ArxivClient()
        try:
            entries = client.fetch_by_ids(pending)
        finally:
            client.close()
        for e in entries:
            conn.execute(
                "UPDATE backtest_papers SET v1_date = ?, year_cohort = ? WHERE arxiv_id = ?",
                (e.published_at, int(e.published_at[:4]) if e.published_at else None, e.arxiv_id),
            )
        conn.commit()
    unresolved = conn.execute(
        "SELECT COUNT(*) c FROM backtest_papers WHERE v1_date IS NULL"
    ).fetchone()["c"]
    print(f"[roster] done; {unresolved} unresolved v1 dates (excluded from replay, reported)")


if __name__ == "__main__":
    main()
