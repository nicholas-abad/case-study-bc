"""podcast: pure feed parse (enclosure filter, inline-transcript flag), the
register-gated title matcher, and pipeline persistence (offline — fake client)."""

from __future__ import annotations

from frontier_intel.ingestion.podcast.parse import (
    match_register_names,
    parse_podcast_feed,
)
from frontier_intel.ingestion.podcast.pipeline import (
    ingest,
    register_matched_episodes,
)
from frontier_intel.registry import accumulator
from frontier_intel.storage import connect

FEED = """<?xml version="1.0"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
  <item>
    <title>Dario Amodei — Scaling, safety, and what's next</title>
    <link>https://show.example/p/dario</link>
    <pubDate>Fri, 10 Jul 2026 00:00:00 GMT</pubDate>
    <enclosure url="https://cdn.example/dario.mp3" type="audio/mpeg"/>
    <content:encoded>{transcript}</content:encoded>
  </item>
  <item>
    <title>[AINews] a text-only digest post</title>
    <link>https://show.example/p/ainews</link>
  </item>
  <item>
    <title>Ada Palmer — Machiavelli reconsidered</title>
    <link>https://show.example/p/ada</link>
    <enclosure url="https://cdn.example/ada.mp3" type="audio/mpeg"/>
    <content:encoded>short show notes</content:encoded>
  </item>
</channel></rss>""".format(transcript="x" * 25_000)


# --- pure parse -------------------------------------------------------------


def test_parse_drops_enclosureless_items_and_flags_inline_transcripts():
    eps = parse_podcast_feed(FEED, show="dwarkesh")
    assert [e.url for e in eps] == ["https://show.example/p/dario", "https://show.example/p/ada"]
    assert eps[0].transcript_available is True  # 25k chars inline
    assert eps[1].transcript_available is False  # short show notes
    assert eps[0].audio_url == "https://cdn.example/dario.mp3"


def test_parse_malformed_xml_returns_empty():
    assert parse_podcast_feed("<rss><channel><item>", show="x") == []


# --- register-gated title matcher --------------------------------------------


def test_title_match_requires_full_name_with_boundaries():
    names = ["dario amodei", "sam altman", "jeff dean"]
    assert match_register_names("Dario Amodei — Scaling laws", names) == ["dario amodei"]
    # substring inside other words must NOT match
    assert match_register_names("Balsam Altmann on gardening", names) == []
    # punctuation boundaries are fine
    assert match_register_names("#452 – Sam Altman: OpenAI", names) == ["sam altman"]


def test_title_match_ignores_single_token_names():
    assert match_register_names("Sam on everything", ["sam"]) == []


def test_title_match_handles_hyphenated_names():
    assert match_register_names(
        "Jean-Baptiste Alayrac on multimodality", ["jean-baptiste alayrac"]
    ) == ["jean-baptiste alayrac"]


# --- pipeline ---------------------------------------------------------------


class FakeClient:
    def __init__(self, feed: str | None):
        self.feed = feed

    def fetch_feed(self, url: str) -> str | None:
        return self.feed


SRC = {"show": "dwarkesh", "feed": "https://www.dwarkesh.com/feed"}


def test_ingest_persists_episodes_and_matched_people_only(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    accumulator.get_or_create_entity(
        conn, kind="person", name="Dario Amodei", origin="test", now="2026-01-01T00:00:00Z"
    )
    res = ingest(conn, client=FakeClient(FEED), sources=[SRC])
    assert res.errors == 0 and res.items_seen == 2 and res.items_new == 2

    people = conn.execute("SELECT name, role, match_source FROM episode_people").fetchall()
    assert len(people) == 1  # Dario matched; Ada Palmer is out-of-world -> NO row
    assert people[0]["name"] == "dario amodei"
    assert people[0]["role"] == "guest" and people[0]["match_source"] == "title"
    # Ada Palmer must NOT have been minted into the register (match-don't-create)
    n = conn.execute(
        "SELECT COUNT(*) c FROM entities WHERE canonical_name='ada palmer'"
    ).fetchone()["c"]
    assert n == 0

    shortlist = register_matched_episodes(conn)
    assert len(shortlist) == 1 and shortlist[0]["transcript_available"] == 1


def test_rerun_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    accumulator.get_or_create_entity(
        conn, kind="person", name="Dario Amodei", origin="test", now="2026-01-01T00:00:00Z"
    )
    ingest(conn, client=FakeClient(FEED), sources=[SRC])
    res2 = ingest(conn, client=FakeClient(FEED), sources=[SRC])
    assert res2.items_new == 0
    assert conn.execute("SELECT COUNT(*) c FROM podcast_episodes").fetchone()["c"] == 2
    assert conn.execute("SELECT COUNT(*) c FROM episode_people").fetchone()["c"] == 1


def test_zero_yield_show_counts_as_error(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=FakeClient(None), sources=[SRC])
    assert res.errors == 1 and res.items_seen == 0
