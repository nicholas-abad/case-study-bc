"""Blog body capture: pure article-text extraction, feed-date parsing, and the
fetch_bodies pipeline (fake client — ok/blocked/empty all recorded honestly)."""

from __future__ import annotations

import pytest

from frontier_intel.ingestion.blog.parse import (
    extract_article_text,
    extract_published_date,
    parse_feed_date,
)
from frontier_intel.ingestion.blog.pipeline import fetch_bodies
from frontier_intel.storage import connect

LONG_A = "First real paragraph of the announcement, definitely long enough to keep."
LONG_B = "Second paragraph, detailing evaluation results and availability, also long."


def test_article_region_preferred_and_chrome_stripped():
    html = (
        "<html><script>var x=1;</script><nav><p>Home / Blog / Post navigation area</p></nav>"
        f"<article><p>{LONG_A}</p><p>tiny</p><p>{LONG_B}</p></article>"
        "<footer><p>Copyright legal footer text that is long enough to keep</p></footer></html>"
    )
    out = extract_article_text(html)
    assert LONG_A in out and LONG_B in out
    assert "tiny" not in out  # short crumbs dropped
    assert "Home / Blog" not in out and "Copyright" not in out  # nav/footer stripped


def test_p_fallback_when_no_article_tag():
    html = f"<div><p>{LONG_A}</p></div>"
    assert LONG_A in extract_article_text(html)


def test_empty_when_nothing_article_shaped():
    assert extract_article_text("<html><div>hi</div></html>") == ""


def test_parse_feed_date_formats():
    assert parse_feed_date("Thu, 16 Jul 2026 16:00:00 GMT") == "2026-07-16"
    assert parse_feed_date("2026-05-05") == "2026-05-05"
    assert parse_feed_date("not a date") is None
    assert parse_feed_date(None) is None


def test_extract_published_date_sources():
    assert extract_published_date('{"datePublished":"2026-06-15T09:00Z"}') == "2026-06-15"
    assert extract_published_date(
        '<meta property="article:published_time" content="2026-05-01">'
    ) == "2026-05-01"
    assert extract_published_date('<time datetime="2026-07-03T00:00">x</time>') == "2026-07-03"
    assert extract_published_date("", "https://blog.google/x/y/2026/06/12/thing/") == "2026-06-12"
    assert extract_published_date("", "https://api-docs.deepseek.com/news/news260424") == "2026-04-24"  # noqa: E501
    assert extract_published_date("<div>no date</div>", "https://x/y") is None


class FakeClient:
    """fetch_page stand-in: url -> html | None (None = blocked)."""

    def __init__(self, pages):
        self.pages = pages
        self.calls: list[str] = []

    def fetch_page(self, url, headers=None):
        self.calls.append(url)
        return self.pages.get(url)


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "bodies.sqlite")
    rows = [
        # (url, lab_key, published_at raw)
        ("https://lab/a", "openai", "Thu, 16 Jul 2026 16:00:00 GMT"),  # feed date in-window -> ok
        ("https://lab/b", "openai", "2026-06-01"),  # in-window feed, but page blocked
        ("https://lab/c", "openai", "2026-06-02"),  # in-window feed, page has no article
        ("https://lab/d", None, "2026-06-03"),  # newsletter -> skipped (lab NULL)
        ("https://lab/e", "openai", "2024-01-01"),  # feed date out-of-window -> not queued
        ("https://lab/g", "google_deepmind", None),  # UNDATED -> page date (in-window) resolves
        ("https://lab/h", "meta_fair", None),  # UNDATED -> page date out-of-window -> stale
        ("https://lab/i", "anthropic", None),  # UNDATED -> body but no date anywhere -> undated
    ]
    for url, lab, pub in rows:
        c.execute(
            "INSERT INTO blog_posts (lab_key, publisher, url, title, published_at,"
            " retrieved_at) VALUES (?,?,?,?,?,?)",
            (lab, "pub", url, "T", pub, "t"),
        )
    c.commit()
    return c


def test_fetch_bodies_resolves_page_dates(conn):
    art = f"<article><p>{LONG_A}</p><p>{LONG_B}</p><p>{LONG_A}</p></article>"
    pages = {
        "https://lab/a": art,
        "https://lab/c": "<html><div>nothing</div></html>",
        # undated posts: date must come from the PAGE (the new capability)
        "https://lab/g": '<meta property="article:published_time" content="2026-06-20">' + art,
        "https://lab/h": '<script>{"datePublished":"2024-01-01"}</script>' + art,
        "https://lab/i": art,  # body present, no date signal anywhere
    }
    client = FakeClient(pages)
    tally = fetch_bodies(conn, client, as_of="2026-07-21", days=90)
    assert tally == {
        "candidates": 6, "fetched_ok": 2, "empty": 1, "blocked": 1,
        "stale": 1, "undated": 1, "skipped": 0,
    }
    rows = {
        r["url"]: (r["status"], r["published_iso"])
        for r in conn.execute("SELECT url, status, published_iso FROM blog_bodies")
    }
    assert rows["https://lab/a"] == ("ok", "2026-07-16")  # feed date
    assert rows["https://lab/g"] == ("ok", "2026-06-20")  # date RESOLVED from the page meta
    assert rows["https://lab/h"][0] == "stale"  # page date out of window
    assert rows["https://lab/i"][0] == "undated"  # body, no date
    assert rows["https://lab/b"][0] == "blocked"
    assert rows["https://lab/c"][0] == "empty"
    assert "https://lab/d" not in rows and "https://lab/e" not in rows  # newsletter / out-of-window

    # idempotent: second run fetches nothing (every url now has a blog_bodies row)
    again = fetch_bodies(conn, FakeClient(pages), as_of="2026-07-21", days=90)
    assert again["candidates"] == 0
