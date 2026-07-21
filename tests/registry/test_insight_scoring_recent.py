"""New recent-lane source types in insight scoring: blog/paper_abstract get
their own authority tier (0.8, not the x_org bucket) and REAL event dates via
the blog_bodies / papers joins (not the 0.3 undated default)."""

from __future__ import annotations

from datetime import date

import pytest

from frontier_intel.registry.insight_scoring import _AUTHORITY, load_scored_insights
from frontier_intel.storage import connect


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "scoring.sqlite")
    # a recent paper + its abstract insight
    c.execute(
        "INSERT INTO papers (arxiv_id, title, primary_category, categories,"
        " published_at, retrieved_at) VALUES"
        " ('2607.00001','P','cs.LG','cs.LG','2026-07-01T00:00:00Z','t')"
    )
    # a captured blog body + its insight
    c.execute(
        "INSERT INTO blog_posts (lab_key, publisher, url, title, published_at, retrieved_at)"
        " VALUES ('mistral','mistral','https://lab/post','T','2026-07-10','t')"
    )
    c.execute(
        "INSERT INTO blog_bodies (url, text, published_iso, status, fetched_at)"
        " VALUES ('https://lab/post','body text','2026-07-10','ok','t')"
    )
    # different labs so the same-lab Jaccard clustering can't merge them
    for lab, st, url, summary in (
        ("meta_fair", "paper_abstract", "https://arxiv.org/abs/2607.00001",
         "sparse memory architecture scales linear recurrent state"),
        ("mistral", "blog", "https://lab/post",
         "new enterprise connector product released in studio"),
    ):
        c.execute(
            "INSERT INTO insights (lab_key, source_type, source_url, kind, summary,"
            " quote, confidence, extracted_at) VALUES"
            " (?, ?, ?, 'capability', ?, 'q', 'high', '2026-07-20T00:00:00Z')",
            (lab, st, url, summary),
        )
    c.commit()
    return c


def test_new_tiers_in_authority_map():
    assert _AUTHORITY["blog"] == 0.8
    assert _AUTHORITY["paper_abstract"] == 0.8
    assert _AUTHORITY["x_org"] == 0.6  # unchanged


def test_recent_sources_get_own_tier_and_real_dates(conn):
    scored = {s.source_tier: s for s in load_scored_insights(conn, date(2026, 7, 21))}
    # tier is the source_type itself — NOT bucketed to x_org
    assert set(scored) == {"paper_abstract", "blog"}
    # event dates joined from papers / blog_bodies — NOT None
    assert scored["paper_abstract"].event_date == "2026-07-01"
    assert scored["blog"].event_date == "2026-07-10"
    # authority contributes at 0.8 in the breakdown
    for s in scored.values():
        assert s.breakdown.get("authority") == pytest.approx(0.2 * 0.8)
