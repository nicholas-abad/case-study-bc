"""Brave moves lane: a fake client returns the REAL 'daya guo deepseek' web
results (Reddit + LinkedIn titles carry 'resigned'/'left'); the departure
detector must stage an unverified lead. Live access needs BRAVE_SEARCH_API_KEY;
this proves the logic deterministically."""

from __future__ import annotations

from frontier_intel.ingestion.brave.search_pipeline import _as_items, ingest_brave_moves
from frontier_intel.registry.leads import load_leads
from frontier_intel.storage import connect

# faithful Brave web results for "daya guo" (titles as Brave returns them, with
# its <strong> term-highlighting on one, to exercise the tag-strip)
RESULTS = [
    {"title": "DeepSeek Core Researcher <strong>Daya Guo</strong> Rumored to Have Resigned",
     "url": "https://www.reddit.com/r/LocalLLaMA/comments/1rzu7rc/x/", "page_age": "2026-03-21"},
    {"title": "DeepSeek Researcher Daya Guo Resigns Amid AI Talent War",
     "url": "https://www.linkedin.com/posts/x_deepseek-daya-guo", "page_age": "2026-03-21"},
    {"title": "DeepSeek-R1 incentivizes reasoning in LLMs",  # a paper hit — NOT a move
     "url": "https://www.nature.com/articles/s41586-025-09422-z", "page_age": "2025-09-17"},
]


def test_as_items_strips_highlight_tags():
    items = _as_items(RESULTS)
    assert items[0].title == "DeepSeek Core Researcher Daya Guo Rumored to Have Resigned"
    assert items[0].published == "2026-03-21"


class FakeBrave:
    def search(self, query, *, count=10, freshness=None):
        return RESULTS

    def close(self):
        pass


def test_detects_daya_guo_departure_from_web_search(tmp_path):
    conn = connect(tmp_path / "b.sqlite")
    conn.execute(
        "INSERT INTO entities (id, kind, canonical_name, origin, first_seen) "
        "VALUES (1,'person','daya guo','seed','2026-01-01')"
    )
    conn.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, updated_at) VALUES (1,'deepseek','t')"
    )
    conn.commit()
    res = ingest_brave_moves(conn, client=FakeBrave(), names=["daya guo"])
    assert res.source == "brave_search" and res.items_new >= 1
    leads = load_leads(conn, status="unverified")
    assert len(leads) == 1  # the two departure hits collapse to one (source,person,to_org) lead
    lead = leads[0]
    assert lead["person"] == "daya guo" and lead["to_org"] == "departed"
    assert lead["from_org"] == "deepseek"
    # the Nature paper hit (no departure cue) did NOT create a lead
    assert lead["status"] == "unverified"


def test_no_key_records_error(tmp_path):
    conn = connect(tmp_path / "b2.sqlite")

    class Dead:
        def search(self, *a, **k):
            return None

        def close(self):
            pass

    res = ingest_brave_moves(conn, client=Dead(), names=["daya guo"])
    assert res.errors == 1 and res.items_new == 0
