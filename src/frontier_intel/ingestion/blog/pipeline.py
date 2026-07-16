"""Lab-blog ingestion: posts + bylines -> blog_posts / blog_post_authors (+ register).

Every mechanism here was smoke-tested live (2026-07-16) before being encoded:
  * FEED mode — OpenAI (the only lab feed carrying <category>, 1k+ posts; HTML is
    Cloudflare-walled), Mistral (rss.xml, no categories in feed).
  * HTML mode — labs whose bylines/categories live on server-rendered pages:
    Anthropic (<em> name-list), DeepMind (JSON-LD Person authors + articleSection;
    NB unquoted attributes), Meta ("Written by:" italic block; needs browser-shaped
    Sec-Fetch headers), DeepSeek (Docusaurus release notes; no authors by design).
  * Documented gaps — xAI (403-walled; Wayback/agent lanes) and Qwen (JS SPA).

The post row carries the lab-theme signal (category); authorship is the separate
OPTIONAL link table (bylines are weak — absent/prose/team). Each byline records
HOW it was extracted (byline_source: jsonld | em | written_by | feed) and links to
the register (entities) so cross-source person queries work; a blog_author
promotion keeps register visibility. Idempotent: posts upsert by url; a post's
author rows are replaced on re-ingest. Bounded + polite (MAX_POSTS_PER_SOURCE,
client throttle) on public pages — distinct from the LinkedIn/X ToS no-go.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.blog.client import BlogClient
from frontier_intel.ingestion.blog.parse import (
    BlogPost,
    extract_bylines,
    extract_jsonld_meta,
    extract_post_links,
    extract_written_by,
    parse_feed,
)
from frontier_intel.registry import accumulator

logger = logging.getLogger(__name__)

SOURCE = "blog"
MAX_POSTS_PER_SOURCE = 15  # bound the HTML fan-out (politeness + runtime)

# Browser-shaped headers for sites that 400/403 plain clients (smoke-verified: Meta
# needs Sec-Fetch-*; harmless elsewhere so applied only where configured).
BROWSER_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Site": "none",
    "Upgrade-Insecure-Requests": "1",
}

# One entry per publisher. lab_key ties the rollup to a tracked lab (None for
# newsletters riding the same table). Meta's blog spans FAIR + MSL with no per-post
# distinction — attributed to meta_fair by convention.
BLOG_SOURCES: list[dict] = [
    {
        "publisher": "openai",
        "lab_key": "openai",
        "mode": "feed",
        "feed": "https://openai.com/news/rss.xml",
    },
    {
        "publisher": "mistral",
        "lab_key": "mistral",
        "mode": "feed",
        "feed": "https://mistral.ai/rss.xml",
    },  # categories live on pages, not the feed
    {
        "publisher": "anthropic",
        "lab_key": "anthropic",
        "mode": "html",
        "base": "https://www.anthropic.com",
        "index": "https://www.anthropic.com/research",
        "prefix": "/research/",
    },
    {
        "publisher": "google_deepmind",
        "lab_key": "google_deepmind",
        "mode": "html",
        "base": "https://deepmind.google",
        "index": "https://deepmind.google/blog/",
        "prefix": "/blog/",
    },
    {
        "publisher": "meta",
        "lab_key": "meta_fair",
        "mode": "html",
        "base": "https://ai.meta.com",
        "index": "https://ai.meta.com/blog/",
        "prefix": "/blog/",
        "browser_headers": True,
    },
    {
        "publisher": "deepseek",
        "lab_key": "deepseek",
        "mode": "html",
        "base": "https://api-docs.deepseek.com",
        "index": "https://api-docs.deepseek.com/news/news260424",  # any page carries the sidebar
        "prefix": "/news/news",
    },
    # xAI: 403-walled (Wayback/agent lanes). Qwen: JS SPA, stale feed. Documented gaps.
]


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _page_title(html: str) -> str:
    m = re.search(r'property="og:title" content="([^"]+)"', html)
    if m:
        return m.group(1).strip()
    m = re.search(r"<title>([^<]+)</title>", html)
    return m.group(1).split("|")[0].strip() if m else ""


def _extract_page(html: str) -> tuple[list[str], str | None, str]:
    """Byline chain for a post page: JSON-LD (structured) -> <em> name-list ->
    'Written by:' block. Returns (names, category, byline_source)."""
    names, section = extract_jsonld_meta(html)
    if names:
        return names, section, "jsonld"
    names = extract_bylines(html)
    if names:
        return names, section, "em"
    names = extract_written_by(html)
    if names:
        return names, section, "written_by"
    return [], section, "none"


def _scrape_html(client: BlogClient, cfg: dict) -> list[BlogPost]:
    """Index -> post links -> per-post (title, byline chain, category). Bounded.
    The byline_source rides in a parallel dict keyed by url (see ingest)."""
    headers = BROWSER_HEADERS if cfg.get("browser_headers") else None
    index_html = client.fetch_page(cfg["index"], headers=headers)
    if not index_html:
        return []
    posts: list[BlogPost] = []
    for path in extract_post_links(index_html, cfg["prefix"])[:MAX_POSTS_PER_SOURCE]:
        html = client.fetch_page(cfg["base"] + path + "/", headers=headers) or client.fetch_page(
            cfg["base"] + path, headers=headers
        )
        if not html:
            continue
        names, category, how = _extract_page(html)
        posts.append(
            BlogPost(
                title=_page_title(html),
                url=cfg["base"] + path,
                published=None,  # page dates are inconsistent; feed/None is honest
                authors=tuple(names),
                category=category,
            )
        )
        _BYLINE_SOURCE[cfg["base"] + path] = how
    return posts


# per-run url -> byline_source marker (reset each ingest; avoids widening BlogPost)
_BYLINE_SOURCE: dict[str, str] = {}


def _persist_post(
    conn: sqlite3.Connection, cfg: dict, post: BlogPost, byline_source: str, now: str
) -> tuple[int, int]:
    """Upsert one post + replace its author rows. Returns (seen, new)."""
    # existence check up front — ON CONFLICT DO UPDATE also bumps total_changes,
    # so a change-count heuristic would miscount updates as inserts on re-runs
    existed = conn.execute("SELECT 1 FROM blog_posts WHERE url=?", (post.url,)).fetchone()
    conn.execute(
        """INSERT INTO blog_posts (lab_key, publisher, url, title, category,
                                   published_at, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(url) DO UPDATE SET
             title=excluded.title, category=excluded.category,
             published_at=COALESCE(excluded.published_at, blog_posts.published_at),
             retrieved_at=excluded.retrieved_at""",
        (
            cfg.get("lab_key"),
            cfg["publisher"],
            post.url,
            post.title,
            post.category,
            post.published,
            now,
        ),
    )
    new = 0 if existed else 1
    post_id = conn.execute("SELECT id FROM blog_posts WHERE url=?", (post.url,)).fetchone()["id"]
    conn.execute("DELETE FROM blog_post_authors WHERE blog_post_id=?", (post_id,))
    for pos, name in enumerate(post.authors):
        eid = accumulator.get_or_create_entity(
            conn, kind="person", name=name, origin=SOURCE, now=now
        )
        conn.execute(
            """INSERT INTO blog_post_authors
               (blog_post_id, entity_id, name, position, byline_source)
               VALUES (?, ?, ?, ?, ?)""",
            (post_id, eid, name, pos, byline_source),
        )
        # register visibility: one blog_author promotion per person (idempotent)
        exists = conn.execute(
            "SELECT 1 FROM entity_promotions WHERE entity_id=? AND reason='blog_author' LIMIT 1",
            (eid,),
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO entity_promotions
                   (entity_id, reason, paper_id, burst_id, detail, observed_at)
                   VALUES (?, 'blog_author', NULL, NULL, ?, ?)""",
                (eid, f"bylined on the {cfg['publisher']} blog", now),
            )
    return 1, new


def ingest(
    conn: sqlite3.Connection,
    *,
    client: BlogClient | None = None,
    sources: list[dict] | None = None,
) -> IngestResult:
    """Ingest every configured blog source (feed or HTML mode) into blog_posts.
    `sources` defaults to BLOG_SOURCES; pass a subset in tests."""
    client = client or BlogClient()
    sources = BLOG_SOURCES if sources is None else sources
    now = _utcnow()
    seen = new = errors = 0

    for cfg in sources:
        _BYLINE_SOURCE.clear()
        try:
            if cfg["mode"] == "feed":
                xml = client.fetch_feed(cfg["feed"])
                posts = parse_feed(xml) if xml else []
                get_src = lambda _u: "feed"  # noqa: E731
            else:
                posts = _scrape_html(client, cfg)
                get_src = lambda u: _BYLINE_SOURCE.get(u, "none")  # noqa: E731
            n_authors = sum(len(p.authors) for p in posts)
            logger.info(
                "blog: %s (%s) — %d posts, %d bylines",
                cfg["publisher"],
                cfg["mode"],
                len(posts),
                n_authors,
            )
            for post in posts:
                if not post.url:
                    continue
                s, n = _persist_post(conn, cfg, post, get_src(post.url), now)
                seen += s
                new += n
        except Exception:  # one bad source must not sink the rest
            logger.exception("blog: failed to ingest %s", cfg.get("publisher"))
            errors += 1
    conn.commit()
    logger.info("blog: %d posts seen, %d new, %d source errors", seen, new, errors)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)


def category_counts(
    conn: sqlite3.Connection, *, lab_key: str | None = None, limit: int = 12
) -> list[tuple[str, int]]:
    """The lab-theme signal: category distribution over stored posts — a plain
    GROUP BY, no LLM. Filter to one lab or take the whole table."""
    where = "WHERE category IS NOT NULL" + (" AND lab_key = ?" if lab_key else "")
    args: tuple = (lab_key, limit) if lab_key else (limit,)
    rows = conn.execute(
        f"""SELECT category, COUNT(*) AS n FROM blog_posts {where}
            GROUP BY category ORDER BY n DESC LIMIT ?""",
        args,
    ).fetchall()
    return [(r["category"], r["n"]) for r in rows]
