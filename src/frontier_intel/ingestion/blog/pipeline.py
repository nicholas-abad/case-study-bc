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

import html as htmllib
import logging
import re
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult, check_yield_floor
from frontier_intel.ingestion.blog.client import BlogClient
from frontier_intel.ingestion.blog.parse import (
    BlogPost,
    extract_bylines,
    extract_jsonld_meta,
    extract_post_links,
    extract_post_urls,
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
    #
    # NEWSROOMS — the corporate press channel, distinct from the research blog. This
    # is where the ticker-relevant events land first (partnership/funding/deal posts:
    # the registry.yaml public_proxies evidence is almost all newsroom URLs). OpenAI
    # needs no entry: its feed above IS the newsroom (news/rss.xml). Meta/Google use
    # absolute nested-dated links -> link_pattern mode (extract_post_urls).
    {
        "publisher": "anthropic_news",
        "lab_key": "anthropic",
        "mode": "html",
        "base": "https://www.anthropic.com",
        "index": "https://www.anthropic.com/news",
        "prefix": "/news/",
    },
    {
        "publisher": "meta_newsroom",
        "lab_key": "meta_fair",  # corporate parent news; attributed like the AI blog
        "mode": "html",
        "index": "https://about.fb.com/news/",
        "link_pattern": r'href="(https://about\.fb\.com/news/20\d{2}/\d{2}/[^"#?]+)"',
        "browser_headers": True,
    },
    {
        "publisher": "google_ai_news",
        "lab_key": "google_deepmind",
        "mode": "html",
        "index": "https://blog.google/technology/ai/",
        # articles sit >= 4 path segments deep; 1-3 segments are category pages
        "link_pattern": r'href="(https://blog\.google/[a-z0-9-]+/[a-z0-9-]+/[a-z0-9-]+/[a-z0-9-]+/?)"',
    },
]


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _page_title(html: str) -> str:
    # attribute order is not guaranteed — accept content= before property= too
    m = re.search(
        r'<meta[^>]*(?:property="og:title"[^>]*content="([^"]+)"'
        r'|content="([^"]+)"[^>]*property="og:title")',
        html,
    )
    if m:
        return htmllib.unescape((m.group(1) or m.group(2)).strip())
    m = re.search(r"<title>([^<]+)</title>", html)
    if not m:
        return ""
    # strip only a trailing "| Site Name" suffix, not legitimate mid-title pipes
    return htmllib.unescape(m.group(1).rsplit("|", 1)[0].strip())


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


def _scrape_html(client: BlogClient, cfg: dict) -> list[tuple[BlogPost, str]]:
    """Index -> post links (document order = newest first) -> per-post (title,
    byline chain, category). Bounded by MAX_POSTS_PER_SOURCE, which therefore
    keeps the NEWEST posts. Returns (post, byline_source) pairs."""
    headers = BROWSER_HEADERS if cfg.get("browser_headers") else None
    index_html = client.fetch_page(cfg["index"], headers=headers)
    if not index_html:
        return []
    # two link shapes: relative slugs under a prefix (base+path), or absolute
    # nested-dated URLs matched by a per-publisher pattern (newsrooms)
    if "link_pattern" in cfg:
        urls = extract_post_urls(index_html, cfg["link_pattern"])[:MAX_POSTS_PER_SOURCE]
        candidates = [(u, (u,)) for u in urls]  # post url = fetch url
    else:
        candidates = [
            (cfg["base"] + path, (cfg["base"] + path + "/", cfg["base"] + path))
            for path in extract_post_links(index_html, cfg["prefix"])[:MAX_POSTS_PER_SOURCE]
        ]
    out: list[tuple[BlogPost, str]] = []
    for post_url, fetch_urls in candidates:
        html = None
        for fu in fetch_urls:
            html = client.fetch_page(fu, headers=headers)
            if html:
                break
        if not html:
            continue
        names, category, how = _extract_page(html)
        post = BlogPost(
            title=_page_title(html),
            url=post_url,
            published=None,  # page dates are inconsistent; feed/None is honest
            authors=tuple(names),
            category=category,
        )
        out.append((post, how))
    return out


def _persist_post(
    conn: sqlite3.Connection, cfg: dict, post: BlogPost, byline_source: str, now: str
) -> tuple[int, int]:
    """Upsert one post + replace its author rows. Returns (seen, new)."""
    # existence check up front — ON CONFLICT DO UPDATE also bumps total_changes,
    # so a change-count heuristic would miscount updates as inserts on re-runs
    existed = conn.execute("SELECT 1 FROM blog_posts WHERE url=?", (post.url,)).fetchone()
    # NULLIF/COALESCE: a re-fetch whose extraction regressed (markup drift → empty
    # title / NULL category) must never overwrite previously-good values (review).
    conn.execute(
        """INSERT INTO blog_posts (lab_key, publisher, url, title, category,
                                   published_at, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(url) DO UPDATE SET
             title=COALESCE(NULLIF(excluded.title, ''), blog_posts.title),
             category=COALESCE(excluded.category, blog_posts.category),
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
    if not post.authors:
        # same guard for bylines: keep previously-captured rows rather than wiping
        # them because a re-fetch found none
        return 1, new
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
    `sources` defaults to BLOG_SOURCES; pass a subset in tests.

    A ZERO-YIELD source counts as an error (yield floor, per the ingestion
    contract in base.py): these scrapers are brittle to redesigns by design, and
    a source that silently returns nothing is indistinguishable from a broken
    parser — it must alert, never pass quietly."""
    own_client = client is None
    client = client or BlogClient()
    sources = BLOG_SOURCES if sources is None else sources
    now = _utcnow()
    seen = new = errors = 0

    try:
        for cfg in sources:
            try:
                if cfg["mode"] == "feed":
                    xml = client.fetch_feed(cfg["feed"])
                    pairs = [(p, "feed") for p in (parse_feed(xml) if xml else [])]
                else:
                    pairs = _scrape_html(client, cfg)
                per_source = IngestResult(
                    source=f"blog:{cfg['publisher']}",
                    items_seen=len(pairs),
                    items_new=0,
                    errors=0,
                )
                if not check_yield_floor(per_source, cfg.get("yield_floor", 1)):
                    errors += 1
                    continue
                n_authors = sum(len(p.authors) for p, _ in pairs)
                logger.info(
                    "blog: %s (%s) — %d posts, %d bylines",
                    cfg["publisher"],
                    cfg["mode"],
                    len(pairs),
                    n_authors,
                )
                for post, byline_source in pairs:
                    if not post.url:
                        continue
                    s, n = _persist_post(conn, cfg, post, byline_source, now)
                    seen += s
                    new += n
            except Exception:  # one bad source must not sink the rest
                logger.exception("blog: failed to ingest %s", cfg.get("publisher"))
                errors += 1
        conn.commit()
    finally:
        if own_client:
            client.close()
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


def fetch_bodies(
    conn: sqlite3.Connection,
    client: BlogClient,
    *,
    as_of: str,
    days: int = 90,
    limit: int | None = None,
) -> dict[str, int]:
    """Capture article BODIES for in-window lab-blog posts that lack one — the
    text the recent-extraction lane grounds against (blog_posts is titles-only).

    Free (HTTP, no LLM). Idempotent: a URL with ANY blog_bodies row is skipped
    (including blocked ones — no infinite retries; clear the row to refetch).
    Newsletters (lab_key IS NULL) are skipped: insights.lab_key is NOT NULL.
    Returns an honest tally {candidates, fetched_ok, empty, blocked, skipped}."""
    from datetime import date as _date
    from datetime import timedelta

    from frontier_intel.ingestion.blog.parse import (
        extract_article_text,
        extract_published_date,
        parse_feed_date,
    )

    cutoff = (_date.fromisoformat(as_of[:10]) - timedelta(days=days)).isoformat()
    hi = as_of[:10]
    now = _utcnow()
    rows = conn.execute(
        """SELECT url, published_at FROM blog_posts
           WHERE lab_key IS NOT NULL
             AND url NOT IN (SELECT url FROM blog_bodies)
           ORDER BY id"""
    ).fetchall()
    # Queue in-window-by-feed-date posts AND undated ones (feed carried no date —
    # HTML-scraped labs); the undated ones get their date resolved from the page.
    # Skip posts whose feed date is present AND out-of-window (no need to fetch).
    todo: list[tuple[str, str | None]] = []
    for r in rows:
        feed_iso = parse_feed_date(r["published_at"])
        if feed_iso is None or cutoff <= feed_iso <= hi:
            todo.append((r["url"], feed_iso))
    tally = {"candidates": len(todo), "fetched_ok": 0, "empty": 0,
             "blocked": 0, "stale": 0, "undated": 0, "skipped": 0}
    if limit is not None:
        tally["skipped"] = max(0, len(todo) - limit)
        todo = todo[:limit]
    for url, feed_iso in todo:
        # browser-shaped headers throughout: required by some labs (Meta),
        # harmless elsewhere (the _scrape_html lesson)
        page = client.fetch_page(url, headers=BROWSER_HEADERS)
        iso = feed_iso
        if page is None:
            status, text = "blocked", None
        else:
            body = extract_article_text(page)
            iso = feed_iso or extract_published_date(page, url)  # page date if feed had none
            if len(body) < 200:
                status, text = "empty", None
            elif iso is None:
                status, text = "undated", None  # body present, but no datable signal
            elif not (cutoff <= iso <= hi):
                status, text = "stale", None  # resolved page date is out of window
            else:
                status, text = "ok", body
        conn.execute(
            """INSERT OR REPLACE INTO blog_bodies
               (url, text, published_iso, status, fetched_at) VALUES (?,?,?,?,?)""",
            (url, text, iso, status, now),
        )
        conn.commit()
        tally["fetched_ok" if status == "ok" else status] += 1
    return tally
