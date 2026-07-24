"""xAI roster recovery via Wayback: the founding /about page -> register members.

xAI is a named tracked lab that is invisible to every other source — no OpenAlex
institution presence, no big author-listed papers, an X (ToS) gap on socials. Its
public team listing was removed, but the 2023 founding /about snapshot survives on
the Wayback Machine and names all ~16 founders (with X handles). This lane parses
that archived roster and persists each founder as an xAI register member, taking
the lab from 0 people to its founding team.

Persisted via the SAME machinery as report authors (entities + identities +
contributor_signals under lab_key='xai'), so they flow into ranking and, once the
eval view includes them, rediscovery (two of them — Szegedy, Jimmy Ba — are gold
held-out names currently MISSED). Match-don't-create at the register level, but a
team-page listing DOES imply membership, so unlike academic co-authorship this
lane mints the entity. Idempotent (entities/identities/signals all upsert).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.wayback.client import WaybackClient
from frontier_intel.ingestion.wayback.parse import parse_team_members
from frontier_intel.registry import accumulator, scoring

logger = logging.getLogger(__name__)

SOURCE = "wayback"
LAB_KEY = "xai"
XAI_ABOUT = "https://x.ai/about"
# The founding-team era: x.ai/about listed the full roster in 2023 (before it was
# removed). Bound the CDX search to that window so we don't parse a later product page.
FOUNDING_FROM, FOUNDING_TO = "20230701", "20240101"


def ingest(
    conn: sqlite3.Connection,
    *,
    client: WaybackClient | None = None,
    about_url: str = XAI_ABOUT,
) -> IngestResult:
    """Recover the xAI founding roster from Wayback and persist as xAI members."""
    own = client is None
    client = client or WaybackClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    seen = new = errors = 0
    try:
        snaps = client.cdx(about_url, from_ts=FOUNDING_FROM, to_ts=FOUNDING_TO, limit=5)
        if not snaps:
            logger.warning("wayback: no 2023 snapshot for %s", about_url)
            return IngestResult(source=SOURCE, items_seen=0, items_new=0, errors=1)
        ts, original = snaps[0]  # oldest founding-era snapshot
        html = client.snapshot(ts, original)
        if html is None:
            return IngestResult(source=SOURCE, items_seen=0, items_new=0, errors=1)

        members = parse_team_members(html)
        seen = len(members)
        evidence = f"https://web.archive.org/web/{ts}/{original}"
        weight = scoring.report_size_weight(len(members)) if members else 0.0
        for m in members:
            eid = accumulator.get_or_create_entity(
                conn, kind="person", name=m.name, origin="wayback_xai_team", now=now
            )
            accumulator.add_identity(
                conn, eid, namespace="xai_team_page", value=m.name,
                tier="strong", evidence_url=evidence, now=now,
            )
            if m.x_handle:  # a public handle from xAI's OWN page (not scraped from X)
                accumulator.add_identity(
                    conn, eid, namespace="x", value=m.x_handle.lower(),
                    tier="strong", evidence_url=evidence, now=now,
                )
            # Register xAI membership as a minimal signal row — but INSERT OR IGNORE,
            # NOT persist_contributor_signals (which overwrites): a founder already
            # scored via OpenAlex/reports (e.g. Szegedy) keeps their RICHER discovery
            # signal; only a wayback-ONLY founder gets this minimal xai row.
            cur = conn.execute(
                """INSERT OR IGNORE INTO contributor_signals
                       (entity_id, lab_key, n_reports, report_credit, sources, updated_at)
                   VALUES (?, ?, 1, ?, 'wayback', ?)""",
                (eid, LAB_KEY, round(weight, 4), now),
            )
            new += cur.rowcount  # 0 when OR IGNORE was a no-op — re-runs report 0 new
        conn.commit()
    finally:
        if own:
            client.close()
    logger.info("wayback: xAI roster — %d founders persisted (snapshot %s)", new, ts)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)


def xai_member_names(conn: sqlite3.Connection) -> list[str]:
    """Register names discovered via the xAI team page — for the eval view so
    rediscovery credits them (they exist in no other source)."""
    return [
        r["canonical_name"]
        for r in conn.execute(
            "SELECT canonical_name FROM entities WHERE kind='person' AND origin='wayback_xai_team'"
        )
    ]
