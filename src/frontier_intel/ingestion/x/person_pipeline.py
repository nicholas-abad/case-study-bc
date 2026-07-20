"""Individuals' X posts -> x_posts (+ first-person move leads).

The other half of the brief's "especially X": what the RESEARCHERS themselves
post. Two payoffs per paid post: (1) content for the extraction layer, tagged to
the person (entity_id) AND their lab; (2) the freshest move evidence there is —
a first-person "excited to join…" / "I'm starting…" runs weeks ahead of any
publication or news trail, and lands in the rumor tier (unverified move_leads,
source='x_self') like all chatter.

Reads only people whose X identity is ALREADY resolved to a user id (the
namesake-safe path: x_user_metrics rows carrying entity_id — no fresh handle
guessing, no id spend). Money discipline: dry-run default; --live spends
through the ceiling ($0.005/post returned, since_id keeps refreshes new-only).
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.hn.chatter import NEW_VENTURE
from frontier_intel.ingestion.x.client import COST_PER_POST, XClient
from frontier_intel.ingestion.x.extract import detect_self_move
from frontier_intel.ingestion.x.org_pipeline import org_handles
from frontier_intel.ingestion.x.parse import parse_posts
from frontier_intel.registry.leads import record_lead

logger = logging.getLogger(__name__)
SOURCE = "x_person"
DEFAULT_MAX_POSTS = 10  # per person; announcements are rare, 10 recent originals suffice
CEILING_USD = 4.0  # 66 people x 10 posts x $0.005 = $3.30 worst case


@dataclass(frozen=True)
class TrackedPerson:
    handle: str
    user_id: str
    entity_id: int
    name: str
    lab_key: str


def tracked_people(conn: sqlite3.Connection) -> list[TrackedPerson]:
    """Register people with a resolved X user id (namesake-safe: only identities
    the resolution pass already confirmed)."""
    rows = conn.execute(
        """SELECT m.handle, m.user_id, m.entity_id, e.canonical_name AS name,
                  COALESCE(s.lab_key, '') AS lab_key
           FROM x_user_metrics m
           JOIN entities e ON e.id = m.entity_id
           LEFT JOIN contributor_signals s ON s.entity_id = m.entity_id
           WHERE m.user_id IS NOT NULL AND m.entity_id IS NOT NULL
           ORDER BY m.handle"""
    ).fetchall()
    return [TrackedPerson(r["handle"], r["user_id"], r["entity_id"], r["name"], r["lab_key"])
            for r in rows]


def _since_id(conn: sqlite3.Connection, handle: str) -> str | None:
    row = conn.execute(
        "SELECT MAX(CAST(post_id AS INTEGER)) FROM x_posts WHERE handle = ?", (handle,)
    ).fetchone()
    return str(row[0]) if row and row[0] else None


def _org_to_lab(org: str | None) -> str | None:
    """Map a detected org (@handle or name) to a lab_key via the configured org
    handles; unknown orgs pass through verbatim (the stealth-surfacing path)."""
    if not org:
        return None
    probe = org.lstrip("@").lower()
    for oh in org_handles():
        if probe == oh.handle:
            return oh.lab_key
    return org.lstrip("@")


UNKNOWN_DESTINATION = "unknown_destination"  # a departure is a first-class event even
# when the destination isn't announced yet — the verifier chases where they went.


def stage_self_moves(conn: sqlite3.Connection, now: str) -> int:
    """Scan ALL stored person posts for first-person move announcements and stage
    them as rumor-tier leads. A separate pass (not inline with ingest) so improved
    cue lists re-scan history for FREE — the pass that caught an xAI co-founder's
    resignation already sitting in paid-for data. Idempotent via record_lead."""
    staged = 0
    for r in conn.execute(
        """SELECT x.post_id, x.handle, x.text, x.created_at,
                  e.canonical_name AS name, COALESCE(s.lab_key, '') AS lab_key
           FROM x_posts x
           JOIN entities e ON e.id = x.entity_id
           LEFT JOIN contributor_signals s ON s.entity_id = x.entity_id"""
    ).fetchall():
        move = detect_self_move(r["text"])
        if not move:
            continue
        kind, org = move
        mapped = _org_to_lab(org)
        if kind == "leave":
            to_org = UNKNOWN_DESTINATION
            from_org = mapped or (r["lab_key"] or None)
        else:
            to_org = mapped or (NEW_VENTURE if kind == "found" else None)
            from_org = r["lab_key"] or None
        if not to_org:  # a join with no destination is unstageable — skip
            continue
        record_lead(
            conn,
            source=SOURCE,
            person=r["name"],
            to_org=to_org,
            now=now,
            from_org=from_org,
            when_hint=(r["created_at"] or "")[:10] or None,
            evidence_quote=r["text"][:280],
            evidence_url=f"https://x.com/{r['handle']}/status/{r['post_id']}",
        )
        staged += 1
    conn.commit()
    return staged


def ingest_person_posts(
    conn: sqlite3.Connection,
    *,
    client: XClient | None = None,
    live: bool = False,
    max_posts: int = DEFAULT_MAX_POSTS,
) -> IngestResult:
    """Pull recent original posts for every resolved register person; stage any
    first-person move announcements as rumor-tier leads. Dry-run by default."""
    people = tracked_people(conn)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    if not live:
        est = len(people) * max_posts * COST_PER_POST
        logger.info(
            "x_person DRY RUN: %d people x %d posts, worst-case ~$%.2f",
            len(people), max_posts, est,
        )
        return IngestResult(source=SOURCE, items_seen=0, items_new=0, errors=0)

    own = client is None
    client = client or XClient(ceiling_usd=CEILING_USD)
    seen = new = errors = 0
    try:
        for p in people:
            resp = client.user_tweets(
                p.user_id, max_results=max_posts, since_id=_since_id(conn, p.handle)
            )
            posts = parse_posts(resp)
            seen += len(posts)
            for post in posts:
                cur = conn.execute(
                    """INSERT OR IGNORE INTO x_posts
                           (post_id, handle, lab_key, text, created_at, likes, reposts,
                            entity_id, retrieved_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (post.post_id, p.handle, p.lab_key, post.text, post.created_at,
                     post.likes, post.reposts, p.entity_id, now),
                )
                new += cur.rowcount
            conn.commit()
    finally:
        if own:
            client.close()

    leads = stage_self_moves(conn, now)  # scans ALL stored posts (backfill-capable)
    logger.info(
        "x_person: seen=%d new=%d self-move leads=%d errors=%d spent=$%.2f",
        seen, new, leads, errors, client.spent_usd,
    )
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
