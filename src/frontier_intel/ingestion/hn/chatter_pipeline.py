"""HN move-chatter ingestion -> move_leads (the rumor tier, free).

One Algolia search per top-N register person; two pure detectors over the hits:
  * detect_leads (google_news — reused verbatim: an HN story maps onto NewsItem)
    for moves to a KNOWN lab ("Mira Murati leaves OpenAI", 823pts day-of);
  * detect_founding (hn/chatter) for founder-exits to UNKNOWN orgs — the stealth-
    startup surfacing, anchored to the closed-world register (only orgs attached
    to tracked people; never open-web trawling).

Every hit is recorded as an UNVERIFIED lead (a rumor, explicitly): promotion to
a move goes through the citation gate, the eval scores confirmed moves only, and
`attention` (points+comments, refreshed to the max seen) gives the alert layer a
crowd-materiality weight — Mira at 1,400+ vs a 5-point junior departure.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.google_news.parse import NewsItem, detect_leads
from frontier_intel.ingestion.hn.chatter import attention_of, detect_founding
from frontier_intel.ingestion.hn.client import HNClient
from frontier_intel.registry.leads import record_lead

logger = logging.getLogger(__name__)
SOURCE = "hn_chatter"
ITEM_URL = "https://news.ycombinator.com/item?id={id}"


def _as_items(hits: list[dict]) -> list[tuple[NewsItem, int]]:
    """(NewsItem, attention) per story hit — link points at the HN thread (the
    discussion IS the evidence), not the submitted article."""
    out: list[tuple[NewsItem, int]] = []
    for h in hits:
        title = (h.get("title") or "").strip()
        oid = h.get("objectID")
        if not title or not oid:
            continue
        item = NewsItem(
            title=title,
            link=ITEM_URL.format(id=oid),
            published=(h.get("created_at") or "")[:10] or None,
            source="hn",
        )
        out.append((item, attention_of(h)))
    return out


def _top_names(conn: sqlite3.Connection, top_n: int) -> list[str]:
    from frontier_intel.registry.discover import load_contributor_signals
    from frontier_intel.registry.scoring import rank

    signals = load_contributor_signals(conn)
    return [s.name for s in rank(signals)[:top_n]]


def ingest_move_chatter(
    conn: sqlite3.Connection,
    *,
    client: HNClient | None = None,
    top_n: int = 60,
    names: list[str] | None = None,
) -> IngestResult:
    """Search HN for move chatter about the top-N register people; stage leads.
    Free (Algolia, polite throttle: ~1s/person). Idempotent via record_lead."""
    own = client is None
    client = client or HNClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    names = names if names is not None else _top_names(conn, top_n)
    seen = new = errors = 0

    try:
        for name in names:
            hits = client.search_stories(name)
            if hits is None:
                errors += 1
                continue
            pairs = _as_items(hits)
            items = [it for it, _ in pairs]
            attention = {it.link: att for it, att in pairs}
            leads = [
                (nl.person, nl.to_org, nl.title, nl.link, nl.published)
                for nl in detect_leads(items, [name])
            ] + [
                (fl.person, fl.to_org, fl.title, fl.link, fl.published)
                for fl in detect_founding(items, [name])
            ]
            seen += len(leads)
            for person, to_org, title, link, published in leads:
                new += 1  # staged this run (record_lead dedupes across runs)
                lead_id = record_lead(
                    conn,
                    source=SOURCE,
                    person=person,
                    to_org=to_org,
                    now=now,
                    when_hint=published,
                    evidence_quote=title,
                    evidence_url=link,
                )
                # crowd-materiality weight; keep the max the story ever showed
                conn.execute(
                    "UPDATE move_leads SET attention = MAX(COALESCE(attention,0), ?) "
                    "WHERE id = ?",
                    (attention.get(link, 0), lead_id),
                )
            conn.commit()
    finally:
        if own:
            client.close()

    n_leads = conn.execute(
        "SELECT COUNT(*) FROM move_leads WHERE source = ?", (SOURCE,)
    ).fetchone()[0]
    logger.info("hn_chatter: %d hits staged; %d %s leads total", seen, n_leads, SOURCE)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
