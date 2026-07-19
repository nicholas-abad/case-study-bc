"""HN move-chatter: founding detection, rumor staging, attention weight."""

from __future__ import annotations

from frontier_intel.ingestion.google_news.parse import NewsItem
from frontier_intel.ingestion.hn.chatter import NEW_VENTURE, attention_of, detect_founding
from frontier_intel.ingestion.hn.chatter_pipeline import ingest_move_chatter
from frontier_intel.storage import connect


def _item(title, link="https://news.ycombinator.com/item?id=1", published="2026-07-01"):
    return NewsItem(title=title, link=link, published=published, source="hn")


def test_detect_founding_named_org():
    leads = detect_founding(
        [_item("Mira Murati founds Thinking Machines Lab after OpenAI exit")],
        ["Mira Murati"],
    )
    # 'thinking machines' IS a known lab alias -> google_news territory, NOT here
    assert leads == []
    leads = detect_founding(
        [_item("Jane Chen founds Parallel Compute after leaving Anthropic")],
        ["Jane Chen"],
    )
    assert len(leads) == 1
    assert leads[0].to_org == "Parallel Compute"


def test_detect_founding_unnamed_venture():
    leads = detect_founding(
        [_item("Report: John Smith leaving OpenAI, starting a new company in stealth")],
        ["John Smith"],
    )
    assert len(leads) == 1 and leads[0].to_org == NEW_VENTURE


def test_detect_founding_requires_person_in_title():
    # the person is discussed in the thread but not the headline -> too noisy, skip
    leads = detect_founding(
        [_item("A researcher founds Parallel Compute")], ["Jane Chen"]
    )
    assert leads == []


def test_detect_founding_ignores_non_move_titles():
    leads = detect_founding(
        [_item("Jane Chen on the future of interpretability")], ["Jane Chen"]
    )
    assert leads == []


def test_attention_of():
    assert attention_of({"points": 823, "num_comments": 599}) == 1422
    assert attention_of({}) == 0


class _FakeHN:
    def __init__(self):
        self.queries = []

    def search_stories(self, query, **kw):
        self.queries.append(query)
        return [
            {"objectID": "101", "title": f"{query} leaves OpenAI to join Anthropic",
             "points": 800, "num_comments": 500, "created_at": "2026-07-01T00:00:00Z"},
            {"objectID": "102", "title": f"{query} founds Parallel Compute",
             "points": 55, "num_comments": 20, "created_at": "2026-07-02T00:00:00Z"},
            {"objectID": "103", "title": "Unrelated Show HN", "points": 3, "num_comments": 0,
             "created_at": "2026-07-03T00:00:00Z"},
        ]

    def close(self):
        pass


def test_pipeline_stages_rumors_with_attention(tmp_path):
    from frontier_intel.registry.accumulator import get_or_create_entity

    conn = connect(tmp_path / "t.sqlite")
    get_or_create_entity(conn, kind="person", name="Jane Chen", origin="test", now="now")
    conn.commit()

    res = ingest_move_chatter(conn, client=_FakeHN(), names=["Jane Chen"])
    assert res.errors == 0 and res.items_seen == 2  # known-lab move + founding

    rows = conn.execute(
        "SELECT to_org, status, attention, evidence_url FROM move_leads "
        "WHERE source='hn_chatter' ORDER BY to_org"
    ).fetchall()
    assert len(rows) == 2
    by_org = {r["to_org"]: r for r in rows}
    assert by_org["anthropic"]["status"] == "unverified"  # a RUMOR, never a fact
    assert by_org["anthropic"]["attention"] == 1300  # 800 + 500 crowd weight
    assert by_org["Parallel Compute"]["attention"] == 75
    assert "news.ycombinator.com" in by_org["anthropic"]["evidence_url"]

    # idempotent: re-run stages the same leads, no duplicates, status preserved
    conn.execute("UPDATE move_leads SET status='confirmed' WHERE to_org='anthropic'")
    conn.commit()
    ingest_move_chatter(conn, client=_FakeHN(), names=["Jane Chen"])
    n = conn.execute("SELECT COUNT(*) FROM move_leads WHERE source='hn_chatter'").fetchone()[0]
    assert n == 2
    status = conn.execute(
        "SELECT status FROM move_leads WHERE to_org='anthropic'"
    ).fetchone()[0]
    assert status == "confirmed"  # a re-run never un-confirms a verified lead
