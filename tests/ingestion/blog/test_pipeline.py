"""blog.pipeline: feed + HTML modes persist into blog_posts/blog_post_authors,
idempotently, with the category rollup on top (offline — fake client)."""

from __future__ import annotations

from frontier_intel.ingestion.blog.pipeline import category_counts, ingest
from frontier_intel.storage import connect

BASE = "https://www.anthropic.com"

HTML_SOURCE = {
    "publisher": "anthropic",
    "lab_key": "anthropic",
    "mode": "html",
    "base": BASE,
    "index": f"{BASE}/research",
    "prefix": "/research/",
}
FEED_SOURCE = {
    "publisher": "openai",
    "lab_key": "openai",
    "mode": "feed",
    "feed": "https://openai.com/news/rss.xml",
}

FEED_XML = """<?xml version="1.0"?>
<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>
  <item><title>Post One</title><link>https://openai.com/index/one</link>
    <pubDate>Tue, 01 Jul 2026 00:00:00 GMT</pubDate>
    <category><![CDATA[Research]]></category></item>
  <item><title>Post Two</title><link>https://openai.com/index/two</link>
    <category><![CDATA[Research]]></category></item>
  <item><title>Post Three</title><link>https://openai.com/index/three</link>
    <category><![CDATA[Safety]]></category><dc:creator>Jan Doe</dc:creator></item>
</channel></rss>"""


class FakeClient:
    def __init__(self, index: str = "", posts: dict | None = None, feed: str | None = None):
        self.index = index
        self.posts = posts or {}
        self.feed = feed

    def fetch_page(self, url: str, headers=None) -> str | None:
        if url == f"{BASE}/research":
            return self.index
        return self.posts.get(url.rstrip("/")) or self.posts.get(url)

    def fetch_feed(self, url: str) -> str | None:
        return self.feed


def _html_client() -> FakeClient:
    index = '<a href="/research/p1">a</a><a href="/research/p2">b</a>'
    posts = {
        f"{BASE}/research/p1": (
            "<title>Post P1 | Anthropic</title><p><em>Chris Olah, Nelson Elhage</em></p>"
        ),
        f"{BASE}/research/p2": "<title>Post P2</title><p>We measured <em>value axes</em>.</p>",
    }
    return FakeClient(index=index, posts=posts)


def test_html_mode_persists_posts_and_linked_bylines(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=_html_client(), sources=[HTML_SOURCE])
    assert res.errors == 0 and res.items_seen == 2 and res.items_new == 2

    posts = conn.execute("SELECT * FROM blog_posts ORDER BY url").fetchall()
    assert [p["publisher"] for p in posts] == ["anthropic", "anthropic"]
    assert posts[0]["title"] == "Post P1"  # og/title captured, ' | ' suffix stripped

    authors = conn.execute(
        "SELECT name, byline_source, entity_id FROM blog_post_authors ORDER BY position"
    ).fetchall()
    assert [a["name"] for a in authors] == ["Chris Olah", "Nelson Elhage"]
    assert all(a["byline_source"] == "em" for a in authors)
    assert all(a["entity_id"] is not None for a in authors)  # linked into the register
    proms = conn.execute(
        "SELECT COUNT(*) c FROM entity_promotions WHERE reason='blog_author'"
    ).fetchone()["c"]
    assert proms == 2


def test_feed_mode_persists_categories(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=FakeClient(feed=FEED_XML), sources=[FEED_SOURCE])
    assert res.errors == 0 and res.items_seen == 3

    cats = category_counts(conn, lab_key="openai")
    assert cats == [("Research", 2), ("Safety", 1)]  # the lab-theme rollup
    # feed byline landed with its source marker
    a = conn.execute("SELECT name, byline_source FROM blog_post_authors").fetchone()
    assert a["name"] == "Jan Doe" and a["byline_source"] == "feed"


def test_rerun_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    ingest(conn, client=_html_client(), sources=[HTML_SOURCE])
    res2 = ingest(conn, client=_html_client(), sources=[HTML_SOURCE])
    assert res2.items_new == 0  # same urls upserted, nothing new
    n_posts = conn.execute("SELECT COUNT(*) c FROM blog_posts").fetchone()["c"]
    n_auth = conn.execute("SELECT COUNT(*) c FROM blog_post_authors").fetchone()["c"]
    n_prom = conn.execute(
        "SELECT COUNT(*) c FROM entity_promotions WHERE reason='blog_author'"
    ).fetchone()["c"]
    assert (n_posts, n_auth, n_prom) == (2, 2, 2)  # no duplication anywhere


def test_bad_source_does_not_sink_the_rest(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    good = _html_client()

    class Both(FakeClient):
        def fetch_feed(self, url):
            raise RuntimeError("boom")

        def fetch_page(self, url, headers=None):
            return good.fetch_page(url, headers)

    res = ingest(conn, client=Both(), sources=[FEED_SOURCE, HTML_SOURCE])
    assert res.errors == 1 and res.items_seen == 2  # feed exploded, html landed


def test_zero_yield_source_counts_as_error(tmp_path):
    # yield floor (ingestion contract): a source returning nothing must alert,
    # never pass silently — a redesigned index is indistinguishable from quiet
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=FakeClient(feed=None), sources=[FEED_SOURCE])
    assert res.errors == 1 and res.items_seen == 0


def test_browser_headers_are_forwarded(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    seen_headers: list[dict | None] = []

    class Capturing(FakeClient):
        def fetch_page(self, url, headers=None):
            seen_headers.append(headers)
            return '<a href="/blog/p1">a</a>' if url.endswith("/blog/") else "<title>T</title>"

    cfg = {
        "publisher": "meta",
        "lab_key": "meta_fair",
        "mode": "html",
        "base": "https://ai.meta.com",
        "index": "https://ai.meta.com/blog/",
        "prefix": "/blog/",
        "browser_headers": True,
    }
    ingest(conn, client=Capturing(), sources=[cfg])
    assert seen_headers and all(h and h.get("Sec-Fetch-Mode") == "navigate" for h in seen_headers)


def test_regressed_refetch_keeps_good_title_and_bylines(tmp_path):
    # markup drift on re-fetch (empty title, no byline) must not clobber good data
    conn = connect(tmp_path / "t.sqlite")
    ingest(conn, client=_html_client(), sources=[HTML_SOURCE])

    degraded = FakeClient(
        index='<a href="/research/p1">a</a>',
        posts={f"{BASE}/research/p1": "<p>redesigned page, nothing extractable</p>"},
    )
    ingest(conn, client=degraded, sources=[HTML_SOURCE])
    row = conn.execute(
        "SELECT title, (SELECT COUNT(*) FROM blog_post_authors a WHERE a.blog_post_id=b.id) n "
        "FROM blog_posts b WHERE url=?",
        (f"{BASE}/research/p1",),
    ).fetchone()
    assert row["title"] == "Post P1" and row["n"] == 2  # good data survives


def test_category_counts_without_lab_filter(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    ingest(conn, client=FakeClient(feed=FEED_XML), sources=[FEED_SOURCE])
    assert category_counts(conn) == [("Research", 2), ("Safety", 1)]
