"""Google News RSS parsing + register-gated move-lead detection + pipeline write."""

from __future__ import annotations

from frontier_intel.ingestion.google_news.parse import (
    NewsItem,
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
