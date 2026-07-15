"""Detection runner: streams -> bursts -> clusters -> registry promotions.

Runs the validated detector configuration (the backtest's budget-eligible
operating point) over stored citation streams and persists what fires.
Channels:
  * 's2'   — the backtest reconstruction (label/control/cohort papers):
             real fires with provenance, seeds the registry TODAY.
  * 'live' — our own citation_edges; meaningful once daily ingestion has
             accumulated weeks of history (mechanism ships now, value grows).

Flow (orchestrated by `fi detect`): detect -> fetch author metadata for
fired papers (CLI layer — this module stays HTTP-free) -> promote authors
-> cluster with titles.

The operating config is fixed to the backtest's ex-ante winner; changing it
is a protocol event, not a tuning knob.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from frontier_intel.detection.clustering import co_citation_clusters
from frontier_intel.detection.detectors import acceleration
from frontier_intel.registry.accumulator import promote_burst_authors

OPERATING = {"name": "accel-q0.95-s3.0", "rank_quantile": 0.95, "surge_multiple": 3.0}
MAX_WEEKS = 104


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _weekly(dates: list[date], v1: date) -> list[int]:
    counts = [0] * MAX_WEEKS
    for d in dates:
        w = (d - v1).days // 7
        if 0 <= w < MAX_WEEKS:
            counts[w] += 1
    return counts


def detect_s2_channel(conn: sqlite3.Connection) -> dict:
    """Run the operating detector over the S2 backtest streams; persist fires."""
    now = _now()
    papers: dict[str, dict] = {}
    for r in conn.execute(
        "SELECT arxiv_id, role, v1_date, year_cohort FROM backtest_papers WHERE v1_date IS NOT NULL"
    ):
        papers[r["arxiv_id"]] = {
            "v1": date.fromisoformat(r["v1_date"][:10]),
            "year": r["year_cohort"],
            "role": r["role"],
            "dates": [],
        }
    for r in conn.execute(
        "SELECT cited_arxiv_id, citing_v1_date FROM backtest_citations"
        " WHERE citing_v1_date IS NOT NULL"
    ):
        p = papers.get(r["cited_arxiv_id"])
        if p:
            p["dates"].append(date.fromisoformat(r["citing_v1_date"][:10]))

    cohort_by_year: dict[int, list[list[int]]] = defaultdict(list)
    for p in papers.values():
        p["weekly"] = _weekly(p["dates"], p["v1"])
        if p["role"] == "cohort" and p["year"]:
            cohort_by_year[p["year"]].append(p["weekly"])

    fired: set[str] = set()
    new_bursts = 0
    for pid, p in papers.items():
        prior = [s for y, series in cohort_by_year.items() if y < (p["year"] or 0) for s in series]
        if not prior:
            continue
        fire = acceleration(
            p["weekly"],
            prior,
            rank_quantile=OPERATING["rank_quantile"],
            surge_multiple=OPERATING["surge_multiple"],
        )
        if fire is None:
            continue
        fired.add(pid)
        fire_date = (p["v1"] + timedelta(days=7 * (fire.week + 1))).isoformat()
        cur = conn.execute(
            """INSERT OR IGNORE INTO bursts
               (paper_id, detector, channel, fire_week, fire_date, run_at)
               VALUES (?, ?, 's2', ?, ?, ?)""",
            (pid, OPERATING["name"], fire.week, fire_date, now),
        )
        new_bursts += cur.rowcount
    conn.commit()
    return {
        "channel": "s2",
        "papers_scored": len(papers),
        "fired": len(fired),
        "new_bursts": new_bursts,
    }


def fired_paper_ids(conn: sqlite3.Connection, channel: str = "s2") -> set[str]:
    return {
        r["paper_id"]
        for r in conn.execute("SELECT DISTINCT paper_id FROM bursts WHERE channel = ?", (channel,))
    }


def promote_all_bursts(conn: sqlite3.Connection) -> int:
    """Promote authors for every stored burst (idempotent; run AFTER author
    metadata has been fetched — the CLI layer's job)."""
    now = _now()
    touched = 0
    for r in conn.execute("SELECT id FROM bursts"):
        touched += promote_burst_authors(conn, r["id"], now)
    conn.commit()
    return touched


def cluster_bursts(conn: sqlite3.Connection, channel: str = "s2") -> int:
    """Co-citation clustering over the fired set (presentation only)."""
    now = _now()
    fired = fired_paper_ids(conn, channel)
    if not fired:
        return 0
    citing_to_cited: dict[str, set[str]] = defaultdict(set)
    for r in conn.execute(
        "SELECT cited_arxiv_id, citing_arxiv_id FROM backtest_citations"
        " WHERE citing_v1_date IS NOT NULL"
    ):
        if r["cited_arxiv_id"] in fired:
            citing_to_cited[r["citing_arxiv_id"]].add(r["cited_arxiv_id"])
    titles = {
        r["arxiv_id"]: r["title"]
        for r in conn.execute("SELECT arxiv_id, title FROM papers")
        if r["arxiv_id"] in fired
    }
    # Tuned on the real fired set: outliers separate cleanly; the dense
    # hot-LLM core remains one honest component (see clustering.py header).
    clusters = co_citation_clusters(
        fired, dict(citing_to_cited), titles, min_weight=8, max_bursting_cited=2
    )
    for c in clusters:
        for member in c.members:
            conn.execute(
                """INSERT OR IGNORE INTO burst_clusters (run_at, cluster_key, paper_id, label)
                   VALUES (?, ?, ?, ?)""",
                (now, c.key, member, c.label),
            )
    conn.commit()
    return len(clusters)
