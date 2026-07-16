"""Lab-blog ingestion: post bylines -> register people (the source that sees the
labs OpenAlex can't).

Two paths, because the domain splits:
  * FEED — RSS/Atom where a lab has one. Reliable for posts, but these feeds almost
    never carry author bylines, so they yield posts, not people (measured).
  * HTML — for feed-less labs whose bylines live on server-rendered post pages
    (Anthropic — the OpenAlex gap). Fetch the index, follow post links, read the
    byline off each page. Site-specific and heuristic, so a redesign degrades to
    zero cleanly (never an error), and it captures the clean <em> name-list
    convention; prose/varied bylines are the recall ceiling an LLM pass would lift.

Current-state snapshot, not a day stream: re-running is idempotent (entities upsert
by canonical name; the blog_author promotion is INSERT OR IGNORE). HTML fan-out is
bounded (MAX_POSTS_PER_LAB) and rate-limited by the client — polite on public
research pages (distinct from the LinkedIn/X ToS no-go).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.blog.client import BlogClient
from frontier_intel.ingestion.blog.parse import (
    BlogAuthor,
    BlogPost,
    build_author_records,
    extract_bylines,
    extract_post_links,
    parse_feed,
)
from frontier_intel.registry import accumulator, discover

logger = logging.getLogger(__name__)

SOURCE = "blog"
MAX_POSTS_PER_LAB = 15  # bound the HTML fan-out (politeness + runtime)

# Feed-less labs whose bylines live on server-rendered post pages. Curated per lab
# because the index/post HTML structure is site-specific.
LAB_BLOG_HTML: dict[str, dict[str, str]] = {
    "anthropic": {
        "base": "https://www.anthropic.com",
        "index": "https://www.anthropic.com/research",
        "prefix": "/research/",
    },
}


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _scrape_html(client: BlogClient, cfg: dict[str, str]) -> list[BlogAuthor]:
    """Index -> post links -> per-post byline -> deduped authors. Bounded."""
    index_html = client.fetch_page(cfg["index"])
    if not index_html:
        return []
    posts: list[BlogPost] = []
    for path in extract_post_links(index_html, cfg["prefix"])[:MAX_POSTS_PER_LAB]:
        html = client.fetch_page(cfg["base"] + path)
        if not html:
            continue
        names = extract_bylines(html)
        if names:
            posts.append(
                BlogPost(title="", url=cfg["base"] + path, published=None, authors=tuple(names))
            )
    return build_author_records(posts)


def _persist(
    conn: sqlite3.Connection, lab_key: str, authors: list[BlogAuthor], now: str
) -> tuple[int, int]:
    seen = new = 0
    for author in authors:
        eid = accumulator.get_or_create_entity(
            conn, kind="person", name=author.name, origin=SOURCE, now=now
        )
        # Idempotent by design: one blog_author promotion per person. entity_promotions
        # has no unique constraint our row conflicts on, so INSERT OR IGNORE would
        # duplicate on re-run — guard on existence instead (a re-run refreshes nothing,
        # which is fine: the promotion records presence, not a post count).
        exists = conn.execute(
            "SELECT 1 FROM entity_promotions WHERE entity_id=? AND reason='blog_author' LIMIT 1",
            (eid,),
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO entity_promotions
                   (entity_id, reason, paper_id, burst_id, detail, observed_at)
                   VALUES (?, 'blog_author', NULL, NULL, ?, ?)""",
                (eid, f"{author.n_posts} post(s) on the {lab_key} blog", now),
            )
            new += 1
        seen += 1
    return seen, new


def ingest(
    conn: sqlite3.Connection,
    *,
    client: BlogClient | None = None,
    labs: list[dict] | None = None,
) -> IngestResult:
    """Fetch each lab's blog (HTML where configured, else feed), persisting distinct
    bylines as people. `labs` defaults to the living registry; pass a subset in tests."""
    client = client or BlogClient()
    if labs is None:
        labs = discover.load_registry()["labs"]
    now = _utcnow()
    seen = new = with_authors = errors = 0

    for lab in labs:
        key = lab["key"]
        try:
            if key in LAB_BLOG_HTML:
                authors = _scrape_html(client, LAB_BLOG_HTML[key])
                mode = "html"
            else:
                blog_url = (lab.get("channels") or {}).get("blog")
                if not blog_url:
                    continue
                xml = client.fetch_feed(blog_url)
                if not xml:
                    continue
                authors = build_author_records(parse_feed(xml))
                mode = "feed"
            if authors:
                with_authors += 1
            logger.info("blog: %s (%s) — %d bylined authors", key, mode, len(authors))
            s, n = _persist(conn, key, authors, now)
            seen += s
            new += n
        except Exception:  # one bad lab must not sink the rest
            logger.exception("blog: failed to ingest %s", key)
            errors += 1
    conn.commit()
    logger.info(
        "blog: %d bylines across %d labs with authors (%d newly registered)",
        seen,
        with_authors,
        new,
    )
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
