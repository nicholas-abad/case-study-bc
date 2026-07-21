"""Blog body capture: pure article-text extraction, feed-date parsing, and the
fetch_bodies pipeline (fake client — ok/blocked/empty all recorded honestly)."""

from __future__ import annotations

import pytest

from frontier_intel.ingestion.blog.parse import extract_article_text, parse_feed_date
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
        ("https://lab/a", "openai", "Thu, 16 Jul 2026 16:00:00 GMT"),  # ok
        ("https://lab/b", "openai", "2026-06-01"),  # blocked (client returns None)
        ("https://lab/c", "openai", "2026-06-02"),  # empty page
        ("https://lab/d", None, "2026-06-03"),  # newsletter -> skipped (lab NULL)
        ("https://lab/e", "openai", "2024-01-01"),  # out of window
        ("https://lab/f", "openai", "junk date"),  # unparseable -> not a candidate
    ]
    for url, lab, pub in rows:
        c.execute(
            "INSERT INTO blog_posts (lab_key, publisher, url, title, published_at,"
            " retrieved_at) VALUES (?,?,?,?,?,?)",
            (lab, "openai", url, "T", pub, "t"),
        )
    c.commit()
    return c


def test_fetch_bodies_tally_and_idempotence(conn):
    pages = {
        "https://lab/a": f"<article><p>{LONG_A}</p><p>{LONG_B}</p><p>{LONG_A}</p></article>",
        "https://lab/c": "<html><div>nothing</div></html>",
    }
    client = FakeClient(pages)
    tally = fetch_bodies(conn, client, as_of="2026-07-21", days=90)
    assert tally == {"candidates": 3, "fetched_ok": 1, "empty": 1, "blocked": 1, "skipped": 0}
    rows = {
        r["url"]: (r["status"], r["published_iso"])
        for r in conn.execute("SELECT url, status, published_iso FROM blog_bodies")
    }
    assert rows["https://lab/a"] == ("ok", "2026-07-16")
    assert rows["https://lab/b"][0] == "blocked"
    assert rows["https://lab/c"][0] == "empty"
    assert "https://lab/d" not in rows and "https://lab/e" not in rows

    # idempotent: second run fetches nothing (even blocked rows are not retried)
    again = fetch_bodies(conn, FakeClient(pages), as_of="2026-07-21", days=90)
    assert again["candidates"] == 0
