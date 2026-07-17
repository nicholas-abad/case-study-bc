"""Wikidata moves lane: register person -> employment history -> DATED move leads.

For each register person with a Wikidata entry, resolve the QID, read P108
employment, and emit dated lab->lab transitions as move_leads (status
'unverified'; the cited moves-agent confirms). The value here is the DATE: a
Wikidata transition carries a real start date, so a confirmed lead lands in the
eval with precise timing that news/conference sources can't match.

Idempotent (leads dedup on source+person+to_org). Match-don't-create: leads
attach to the register person we queried; no new entities are minted.

YIELD (smoke-measured 2026-07-17): PRECISION-first, LOW-recall on the closed
8-lab set. Few register people yield a dated tracked-lab->tracked-lab transition
because real Wikidata entries (a) name PARENT companies (Google Q95, Tesla) we
deliberately DON'T map — mapping the parent would falsely attribute every
Googler; (b) are incomplete (Jan Leike's entry omits Anthropic); (c) involve
untracked orgs (SSI). The upside: ZERO false moves, and when an entry IS clean
(e.g. dated OpenAI->Anthropic as specific items) the lead lands precisely dated —
which news/conference sources can't match. A supplementary marquee source, not a
volume driver; that trade is the point.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.wikidata.client import WikidataClient
from frontier_intel.ingestion.wikidata.parse import detect_moves, employments_from_entity
from frontier_intel.registry.leads import record_lead

logger = logging.getLogger(__name__)

SOURCE = "wikidata"


def _register_names(conn: sqlite3.Connection) -> list[str]:
    return [
        r["canonical_name"]
        for r in conn.execute("SELECT canonical_name FROM entities WHERE kind='person'")
    ]


def ingest(
    conn: sqlite3.Connection,
    *,
    client: WikidataClient | None = None,
    limit: int | None = None,
    names: list[str] | None = None,
) -> IngestResult:
    """Resolve each register person on Wikidata and record dated lab-move leads.
    `limit` caps people per run; `names` overrides the register set (tests)."""
    own = client is None
    client = client or WikidataClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = names if names is not None else _register_names(conn)
    people = register[:limit] if limit else register

    seen = new = errors = 0
    try:
        for person in people:
            qid = client.qid_for(person)
            if qid is None:
                errors += 1  # search failed (vs simply no entry) — count as an error
                continue
            entity = client.entity(qid)
            if entity is None:
                errors += 1
                continue
            seen += 1
            for mv in detect_moves(employments_from_entity(entity, qid)):
                record_lead(
                    conn,
                    source=SOURCE,
                    person=person,
                    to_org=mv.to_lab,
                    from_org=mv.from_lab,
                    when_hint=mv.date,
                    evidence_quote=f"Wikidata P108: {mv.from_lab} -> {mv.to_lab} ({mv.date})",
                    evidence_url=f"https://www.wikidata.org/wiki/{qid}",
                    now=now,
                )
                new += 1
            conn.commit()
    finally:
        if own:
            client.close()
    logger.info("wikidata: %d people with entries, %d dated move leads", seen, new)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
