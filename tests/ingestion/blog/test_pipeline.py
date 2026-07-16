"""blog.pipeline: the HTML byline path persists people (offline — fake client)."""

from __future__ import annotations

from frontier_intel.ingestion.blog.pipeline import ingest
from frontier_intel.storage import connect

BASE = "https://www.anthropic.com"


class FakeClient:
    """Stands in for BlogClient: canned index + post HTML, no network."""

    def __init__(self, index: str, posts: dict[str, str]):
        self.index = index
        self.posts = posts

    def fetch_page(self, url: str) -> str | None:
        if url == f"{BASE}/research":
            return self.index
        return self.posts.get(url)

    def fetch_feed(self, url: str) -> str | None:  # unused on the HTML path
        return None


def test_html_path_registers_bylined_people(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    index = '<a href="/research/p1">a</a><a href="/research/p2">b</a>'
    posts = {
        f"{BASE}/research/p1": "<p><em>Chris Olah, Nelson Elhage</em></p>",
        f"{BASE}/research/p2": "<p>We measured <em>value axes</em>.</p>",  # no byline
    }
    labs = [{"key": "anthropic", "channels": {"blog": f"{BASE}/research"}}]

    res = ingest(conn, client=FakeClient(index, posts), labs=labs)

    assert res.source == "blog" and res.errors == 0
    assert res.items_seen == 2 and res.items_new == 2  # Olah + Elhage; p2 yields none
    people = conn.execute("SELECT COUNT(*) c FROM entities WHERE kind='person'").fetchone()["c"]
    proms = conn.execute(
        "SELECT COUNT(*) c FROM entity_promotions WHERE reason='blog_author'"
    ).fetchone()["c"]
    assert people == 2 and proms == 2


def test_rerun_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    index = '<a href="/research/p1">a</a>'
    posts = {f"{BASE}/research/p1": "<p><em>Chris Olah, Nelson Elhage</em></p>"}
    labs = [{"key": "anthropic", "channels": {"blog": f"{BASE}/research"}}]
    ingest(conn, client=FakeClient(index, posts), labs=labs)
    ingest(conn, client=FakeClient(index, posts), labs=labs)  # again
    people = conn.execute("SELECT COUNT(*) c FROM entities WHERE kind='person'").fetchone()["c"]
    proms = conn.execute(
        "SELECT COUNT(*) c FROM entity_promotions WHERE reason='blog_author'"
    ).fetchone()["c"]
    assert people == 2 and proms == 2  # no duplication on re-run
