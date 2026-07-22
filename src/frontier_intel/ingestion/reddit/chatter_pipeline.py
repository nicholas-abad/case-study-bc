"""Reddit move-chatter ingestion -> move_leads (rumor tier, free).

Mirrors hn_chatter: one search per top-N register person, three PURE detectors
over the hits (a Reddit post maps onto NewsItem):
  * detect_leads       — moves to a KNOWN lab ("X joins Anthropic")
  * detect_founding    — founder-exits to UNKNOWN orgs (stealth startups)
  * detect_departure   — a bare DEPARTURE with no destination ("X rumored to have
                         left DeepSeek") — the gap the other two miss, and the
                         earliest trace of a flight (e.g. the Daya Guo rumor).

Every hit lands as an UNVERIFIED lead (a rumor, never a fact); promotion needs
the citation gate. Reddit access is the official OAuth API (anonymous .json is
403'd) — no creds => the client returns None and this records an error, same as
any offline source.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.google_news.parse import (
    DEPARTED,
    NewsItem,
    detect_departure,
    detect_leads,
)
from frontier_intel.ingestion.hn.chatter import detect_founding
from frontier_intel.ingestion.reddit.client import RedditClient
from frontier_intel.registry.leads import record_lead

logger = logging.getLogger(__name__)
SOURCE = "reddit_chatter"
_PERMALINK = "https://www.reddit.com{p}"


def _as_items(hits: list[dict]) -> list[tuple[NewsItem, int]]:
    """(NewsItem, attention) per post — link is the thread permalink (the
    discussion IS the evidence); attention = score + comments."""
    out: list[tuple[NewsItem, int]] = []
    for h in hits:
        title = (h.get("title") or "").strip()
        perm = h.get("permalink")
        if not title or not perm:
            continue
        created = h.get("created_utc")
        published = (
            datetime.fromtimestamp(created, UTC).strftime("%Y-%m-%d") if created else None
        )
        item = NewsItem(title=title, link=_PERMALINK.format(p=perm), published=published,
                        source="reddit")
        att = int(h.get("score") or 0) + int(h.get("num_comments") or 0)
        out.append((item, att))
    return out


def _register_labs(conn: sqlite3.Connection) -> dict[str, str]:
    """canonical person name -> their register lab_key (for from_org on departures)."""
    return {
        r["name"]: r["lab_key"]
        for r in conn.execute(
            "SELECT e.canonical_name AS name, s.lab_key FROM contributor_signals s "
            "JOIN entities e ON e.id = s.entity_id"
        )
    }


def ingest_reddit_chatter(
    conn: sqlite3.Connection,
    *,
    client: RedditClient | None = None,
    top_n: int = 60,
    names: list[str] | None = None,
    subreddit: str = "LocalLLaMA",
) -> IngestResult:
    """Search Reddit for move chatter about the top-N register people; stage leads.
    Idempotent via record_lead. `names` overrides the probe set (used in tests)."""
    from frontier_intel.ingestion.hn.chatter_pipeline import probe_names

    own = client is None
    client = client or RedditClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    names = names if names is not None else probe_names(conn, top_n)
    labs = _register_labs(conn)
    seen = new = errors = 0

    try:
        for name in names:
            hits = client.search(name, subreddit=subreddit)
            if hits is None:
                errors += 1
                continue
            pairs = _as_items(hits)
            items = [it for it, _ in pairs]
            attention = {it.link: att for it, att in pairs}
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
                # a bare departure has an unknown destination — set from_org from
                # the register so the lead reads "left <their lab>", not "-> ?".
                from_org = labs.get(name) if to_org == DEPARTED else None
                lead_id = record_lead(
                    conn, source=SOURCE, person=person, to_org=to_org, now=now,
                    from_org=from_org, when_hint=published,
                    evidence_quote=title, evidence_url=link,
                )
                conn.execute(
                    "UPDATE move_leads SET attention = MAX(COALESCE(attention,0), ?) WHERE id = ?",
                    (attention.get(link, 0), lead_id),
                )
            conn.commit()
    finally:
        if own:
            client.close()

    n_leads = conn.execute(
        "SELECT COUNT(*) FROM move_leads WHERE source = ?", (SOURCE,)
    ).fetchone()[0]
    logger.info("reddit_chatter: %d leads staged; %d %s total", seen, n_leads, SOURCE)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
