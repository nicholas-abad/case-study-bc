"""Google News moves watch: per-register-person RSS search -> move_leads.

The always-on complement to the conference lane. Conference transitions need two
venue-years to align; a news headline reports a move the day it's announced (the
Shazeer->OpenAI move surfaced here in the top results before it was anywhere in
publication metadata). Every hit is a LEAD (status='unverified') — the cited
moves-agent confirms it. Register-gated: we only query names already in the
register, and only headlines naming a register person + a destination lab become
leads, so the volume that reaches the verifier is small and on-topic.

Idempotent: leads dedup on (source, person, to_org) in record_lead, so re-running
the watch strengthens a standing lead rather than duplicating it.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.google_news.client import GoogleNewsClient, query_url
from frontier_intel.ingestion.google_news.parse import detect_leads, parse_feed
from frontier_intel.registry.leads import record_lead

logger = logging.getLogger(__name__)

SOURCE = "google_news"


def _register_names(conn: sqlite3.Connection) -> list[str]:
    return [
        r["canonical_name"]
        for r in conn.execute("SELECT canonical_name FROM entities WHERE kind='person'")
    ]


def ingest(
    conn: sqlite3.Connection,
    *,
    client: GoogleNewsClient | None = None,
    limit: int | None = None,
    names: list[str] | None = None,
) -> IngestResult:
    """Query Google News for each register person, record move leads. `limit`
    caps the number of people queried per run (politeness + cost of a big sweep);
    `names` overrides the register set (tests / targeted runs)."""
    own = client is None
    client = client or GoogleNewsClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    register = names if names is not None else _register_names(conn)
    people = register[:limit] if limit else register

    seen = new = errors = 0
    try:
        for person in people:
            xml = client.search_person(person)
            if xml is None:
                errors += 1
                continue
            items = parse_feed(xml)
            seen += len(items)
            # gate this person's headlines against the WHOLE register (a headline
            # about person A may name person B's destination, but we only credit
            # the person we searched — pass [person] to keep leads attributable).
            for lead in detect_leads(items, [person]):
                record_lead(
                    conn,
                    source=SOURCE,
                    person=lead.person,
                    to_org=lead.to_org,
                    when_hint=lead.published,
                    evidence_quote=lead.title,
                    evidence_url=lead.link or query_url(person),
                    now=now,
                )
                new += 1
            conn.commit()  # per-person: a later failure never loses earlier leads
    finally:
        if own:
            client.close()
    logger.info("google_news: %d people, %d headlines, %d move leads", len(people), seen, new)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
