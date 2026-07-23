"""Brave per-person moves watch -> move_leads (rumor tier).

The source-agnostic lane: search each top-N register person on the open web and
run the SAME three pure detectors a Reddit/HN/news story would hit —
  * detect_leads      — moves to a KNOWN lab
  * detect_founding   — founder-exits to UNKNOWN orgs
  * detect_departure  — a bare departure, no destination ("X rumored to have left
                        DeepSeek") — the earliest trace, wherever it was indexed.

Because a real move surfaces across sources (Reddit + LinkedIn + news at once),
one web search catches it AND the multiplicity feeds corroboration. Every hit is
an UNVERIFIED lead; promotion needs the citation gate. Uses Brave Search (raw
results), never Answers — we gate + corroborate the evidence ourselves.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.brave.client import BraveSearchClient
from frontier_intel.ingestion.google_news.parse import (
    DEPARTED,
    NewsItem,
    detect_departure,
    detect_leads,
)
from frontier_intel.ingestion.hn.chatter import detect_founding
from frontier_intel.registry.leads import record_lead

logger = logging.getLogger(__name__)
SOURCE = "brave_search"
_TAG = re.compile(r"<[^>]+>")  # Brave highlights matched terms with <strong> in titles


def _as_items(results: list[dict]) -> list[NewsItem]:
    out: list[NewsItem] = []
    for r in results:
        title = _TAG.sub("", r.get("title") or "").strip()
        url = r.get("url")
        if not title or not url:
            continue
        # LinkedIn is an off-limits source AND a namesake trap (a "<name>" search
        # returns the wrong person's profile — the FinTech CEO Jared Kaplan read as
        # Anthropic's). Never let it into the move lane.
        if "linkedin.com" in url.lower():
            continue
        age = r.get("page_age") or r.get("age") or ""
        published = age[:10] if age[:4].isdigit() else None
        out.append(NewsItem(title=title, link=url, published=published, source="brave"))
    return out


def _register_labs(conn: sqlite3.Connection) -> dict[str, str]:
    return {
        r["name"]: r["lab_key"]
        for r in conn.execute(
            "SELECT e.canonical_name AS name, s.lab_key FROM contributor_signals s "
            "JOIN entities e ON e.id = s.entity_id"
        )
    }


def ingest_brave_moves(
    conn: sqlite3.Connection,
    *,
    client: BraveSearchClient | None = None,
    top_n: int = 60,
    names: list[str] | None = None,
    freshness: str | None = None,
) -> IngestResult:
    """Search Brave per top-N register person; stage move leads. Idempotent via
    record_lead. `freshness` (e.g. 'pm') restricts to recent results for a routine
    watch; None searches all-time."""
    from frontier_intel.ingestion.hn.chatter_pipeline import probe_names

    own = client is None
    client = client or BraveSearchClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    names = names if names is not None else probe_names(conn, top_n)
    labs = _register_labs(conn)
    seen = new = errors = 0

    try:
        for name in names:
            results = client.search(f'"{name}"', freshness=freshness)
            if results is None:
                errors += 1
                continue
            items = _as_items(results)
            leads = (
                [(nl.person, nl.to_org, nl.title, nl.link, nl.published)
                 for nl in detect_leads(items, [name])]
                + [(fl.person, fl.to_org, fl.title, fl.link, fl.published)
                   for fl in detect_founding(items, [name])]
                + [(dl.person, dl.to_org, dl.title, dl.link, dl.published)
                   for dl in detect_departure(items, [name])]
            )
            seen += len(leads)
            for person, to_org, title, link, published in leads:
                new += 1
                from_org = labs.get(name) if to_org == DEPARTED else None
                record_lead(
                    conn, source=SOURCE, person=person, to_org=to_org, now=now,
                    from_org=from_org, when_hint=published,
                    evidence_quote=title, evidence_url=link,
                )
            conn.commit()
    finally:
        if own:
            client.close()

    n_leads = conn.execute(
        "SELECT COUNT(*) FROM move_leads WHERE source = ?", (SOURCE,)
    ).fetchone()[0]
    logger.info("brave_search: %d leads staged; %d %s total", seen, n_leads, SOURCE)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
