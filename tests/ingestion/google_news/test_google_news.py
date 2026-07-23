"""Google News RSS parsing + register-gated move-lead detection + pipeline write."""

from __future__ import annotations

from frontier_intel.ingestion.google_news.parse import (
    DEPARTED,
    NewsItem,
    detect_departure,
    detect_leads,
    parse_feed,
)
from frontier_intel.ingestion.google_news.pipeline import ingest
from frontier_intel.registry.leads import load_leads
from frontier_intel.storage import connect

# A faithful slice of a real Google News RSS response (the live Shazeer result).
FEED = """<rss><channel>
  <item>
    <title>Google Gemini co-lead Noam Shazeer leaving for OpenAI - CNBC</title>
    <link>https://news.google.com/rss/articles/abc</link>
    <pubDate>Wed, 17 Jun 2026 07:00:00 GMT</pubDate>
    <source url="https://cnbc.com">CNBC</source>
  </item>
  <item>
    <title>Noam Shazeer talks transformers at a conference - TechBlog</title>
    <link>https://news.google.com/rss/articles/def</link>
    <pubDate>Thu, 01 May 2026 07:00:00 GMT</pubDate>
    <source url="https://techblog.com">TechBlog</source>
  </item>
</channel></rss>"""


def test_parse_feed_extracts_items():
    items = parse_feed(FEED)
    assert len(items) == 2
    assert items[0].title.startswith("Google Gemini co-lead Noam Shazeer leaving")
    assert items[0].source == "CNBC"
    assert items[0].published == "Wed, 17 Jun 2026 07:00:00 GMT"


def test_detect_leads_gates_on_register_and_move_language():
    items = parse_feed(FEED)
    # only the move headline for a register person yields a lead
    leads = detect_leads(items, ["Noam Shazeer"])
    assert len(leads) == 1
    assert leads[0].person == "noam shazeer" and leads[0].to_org == "openai"
    # the non-move headline (transformers talk) produced nothing
    # a non-register person yields nothing even on a move headline
    assert detect_leads(items, ["Some Other Person"]) == []


def test_destination_not_origin():
    # "leaves Google DeepMind for OpenAI" -> destination is OpenAI, not DeepMind
    items = [NewsItem("Jane Roe leaves Google DeepMind for OpenAI", "http://x", None, "src")]
    leads = detect_leads(items, ["Jane Roe"])
    assert leads[0].to_org == "openai"


def test_founder_exit_destination():
    items = [NewsItem("Ilya Sutskever founding Safe Superintelligence", "http://x", None, None)]
    leads = detect_leads(items, ["Ilya Sutskever"])
    assert leads and leads[0].to_org == "ssi"


def test_pipeline_writes_unverified_leads(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    conn.execute(
        "INSERT INTO entities (kind, canonical_name, origin, first_seen) "
        "VALUES ('person','noam shazeer','seed','2026-01-01')"
    )
    conn.commit()

    class FakeClient:
        def search_person(self, person):
            return FEED

        def close(self):
            pass

    res = ingest(conn, client=FakeClient(), names=["Noam Shazeer"])
    assert res.items_new == 1 and res.source == "google_news"
    leads = load_leads(conn, status="unverified")
    assert len(leads) == 1
    assert leads[0]["person"] == "noam shazeer" and leads[0]["to_org"] == "openai"
    assert leads[0]["status"] == "unverified"  # a LEAD, not a fact
    # idempotent: a second run strengthens the standing lead, no duplicate
    ingest(conn, client=FakeClient(), names=["Noam Shazeer"])
    assert len(load_leads(conn, status="unverified")) == 1


def test_hires_pattern_the_hirer_is_the_destination():
    # "Anthropic hires former OpenAI X" — Anthropic (before 'hires') is the dest,
    # OpenAI (after 'former') is the origin. The naive later-lab rule got this wrong.
    items = [NewsItem("Anthropic hires former OpenAI researcher Jane Roe", "http://x", None, None)]
    leads = detect_leads(items, ["Jane Roe"])
    assert leads and leads[0].to_org == "anthropic"


def test_origin_only_mention_is_not_a_destination_lead():
    # "After leaving OpenAI …" — OpenAI is purely the origin; no destination lead.
    items = [NewsItem("Mira Murati drops a model after leaving OpenAI", "http://x", None, None)]
    assert detect_leads(items, ["Mira Murati"]) == []


def test_one_comma_headline_not_reordered():
    # regression: _fold must NOT surname-swap (normalize_person does) — a one-comma
    # headline was reordered, flipping the destination. Truth here is Anthropic.
    items = [NewsItem("At OpenAI, Jane Roe departs for Anthropic", "http://x", None, None)]
    leads = detect_leads(items, ["Jane Roe"])
    assert leads and leads[0].to_org == "anthropic"


def test_cue_matching_is_word_bounded():
    # "format"/"chat" end in "at" but must NOT count as the "at" destination cue.
    # Here OpenAI has no real cue and Anthropic follows "joins" -> Anthropic wins.
    items = [NewsItem("New chat format from OpenAI as Jane Roe joins Anthropic",
                      "http://x", None, None)]
    leads = detect_leads(items, ["Jane Roe"])
    assert leads and leads[0].to_org == "anthropic"


def test_detect_departure_fires_on_bare_departure_no_destination():
    # the Daya Guo case: a departure with NO named destination — missed by
    # detect_leads (needs a destination) and detect_founding (needs a founding verb)
    items = [NewsItem("DeepSeek Core Researcher Daya Guo Rumored to Have Left", "http://r/1",
                      "2026-07-21", "reddit")]
    dep = detect_departure(items, ["Daya Guo"])
    assert len(dep) == 1 and dep[0].to_org == DEPARTED
    assert dep[0].person == "daya guo"
    # detect_leads must NOT fire (no destination) — no double-count
    assert detect_leads(items, ["Daya Guo"]) == []


def test_detect_departure_yields_to_detect_leads_when_destination_named():
    # "leaves DeepSeek for OpenAI" has a destination -> detect_leads owns it,
    # detect_departure stays silent (no duplicate rumor)
    items = [NewsItem("Daya Guo leaves DeepSeek for OpenAI", "http://r/2", None, "reddit")]
    assert detect_departure(items, ["Daya Guo"]) == []
    assert len(detect_leads(items, ["Daya Guo"])) == 1


def test_detect_departure_needs_a_departure_cue():
    items = [NewsItem("Daya Guo publishes new DeepSeek paper", "http://r/3", None, "reddit")]
    assert detect_departure(items, ["Daya Guo"]) == []
