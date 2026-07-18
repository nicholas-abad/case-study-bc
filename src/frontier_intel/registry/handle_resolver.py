"""X-handle resolution for register people — populate the visibility axis's inputs.

Two strategies, both PRECISION-first (a wrong handle attributes someone else's
followers, so provenance and verification matter more than coverage):

  resolve_from_sites  — ② fetch a person's OWN site (from their `website` identity,
                        e.g. the GitHub-profile blog URL) and extract self-linked X
                        handles. Self-asserted → namesake-safe, no model needed.
  (④ web-search resolution lives in scripts/handle_resolve_spike.py — it needs an
   LLM + a verification gate and is budget-gated, so it's kept out of this pure-ish
   module.)

Both ATTACH to an existing register entity (match-don't-create) and never overwrite
a handle already present. Scoped by the caller to the top-N ranked people, since
visibility only matters for people who already score on contribution.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable

from frontier_intel.ingestion.x.extract import extract_x_handles
from frontier_intel.registry import accumulator

logger = logging.getLogger(__name__)


def people_with_sites(conn: sqlite3.Connection, *, only_missing_x: bool = True) -> list[dict]:
    """(entity_id, name, url) for person entities carrying a `website` identity.
    only_missing_x skips people who already have an X handle (the common case after
    the GitHub twitter pass — the site fetch is for those still missing one)."""
    rows = conn.execute(
        """SELECT e.id AS eid, e.canonical_name AS name, i.value AS url
           FROM identities i JOIN entities e ON e.id = i.entity_id
           WHERE i.namespace = 'website' AND e.kind = 'person'"""
    ).fetchall()
    out = []
    for r in rows:
        if only_missing_x and conn.execute(
            "SELECT 1 FROM identities WHERE entity_id=? AND namespace='x' LIMIT 1", (r["eid"],)
        ).fetchone():
            continue
        out.append({"entity_id": r["eid"], "name": r["name"], "url": r["url"]})
    return out


def resolve_from_sites(
    conn: sqlite3.Connection,
    fetch_page: Callable[[str], str | None],
    now: str,
    *,
    limit: int | None = None,
) -> int:
    """Fetch each candidate's personal site, extract a self-linked X handle, attach
    it as a strong-tier x identity (evidence = the site URL). Returns # attached.
    A fetch failure or a site with no X link is skipped, never fatal."""
    candidates = people_with_sites(conn)
    if limit:
        candidates = candidates[:limit]
    attached = 0
    for c in candidates:
        html = fetch_page(c["url"])
        if not html:
            continue
        handles = extract_x_handles(html)
        if not handles:
            continue
        accumulator.add_identity(
            conn,
            c["entity_id"],
            namespace="x",
            value=handles[0],  # first self-linked handle on their own page
            tier="strong",
            evidence_url=c["url"],
            now=now,
        )
        attached += 1
    conn.commit()
    logger.info("handle_resolver: attached %d X handles from %d personal sites",
                attached, len(candidates))
    return attached
