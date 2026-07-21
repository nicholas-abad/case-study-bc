"""material_people: fresh insights attributed to register people via the
x_posts.entity_id join and the paper-author match — the Phase-2 shortlist."""

from __future__ import annotations

import pytest

from frontier_intel.registry.recent_window import material_people
from frontier_intel.storage import connect


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "material.sqlite")
    c.execute(
        "INSERT INTO entities (id, kind, canonical_name, origin, first_seen) VALUES"
        " (1,'person','alice lead','seed','t'), (2,'person','bob writer','seed','t')"
    )
    c.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, updated_at) VALUES"
        " (1,'openai','t'), (2,'meta_fair','t')"
    )
    # alice: a person X post with a fresh insight
    c.execute(
        "INSERT INTO x_posts (post_id, handle, lab_key, text, created_at, likes,"
        " entity_id, retrieved_at) VALUES"
        " ('p1','alice','openai','we shipped a thing','2026-07-10T00:00:00Z',500,1,'t')"
    )
    c.execute(
        "INSERT INTO insights (lab_key, source_type, source_url, kind, summary, quote,"
        " confidence, extracted_at) VALUES"
        " ('openai','x_post','https://x.com/alice/status/p1','release',"
        "  'alice shipped a new inference stack','q','high','2026-07-21T00:00:00Z')"
    )
    # bob: a paper_abstract insight on a paper he authored
    c.execute(
        "INSERT INTO papers (arxiv_id, title, primary_category, categories, published_at,"
        " retrieved_at) VALUES ('2607.00009','P','cs.LG','cs.LG','2026-07-01T00:00:00Z','t')"
    )
    c.execute(
        "INSERT INTO paper_authors (arxiv_id, position, name) VALUES"
        " ('2607.00009', 0, 'Bob Writer'), ('2607.00009', 1, 'Unknown Stranger')"
    )
    c.execute(
        "INSERT INTO insights (lab_key, source_type, source_url, kind, summary, quote,"
        " confidence, extracted_at) VALUES"
        " ('meta_fair','paper_abstract','https://arxiv.org/abs/2607.00009','capability',"
        "  'bob paper introduces sparse memory method','q','med','2026-07-21T00:00:00Z')"
    )
    # a STALE insight (before `since`) that must not flag anyone
    c.execute(
        "INSERT INTO insights (lab_key, source_type, source_url, kind, summary, quote,"
        " confidence, extracted_at) VALUES"
        " ('openai','x_post','https://x.com/alice/status/p1','other',"
        "  'old alice content from before the window','q','low','2026-01-01T00:00:00Z')"
    )
    c.commit()
    return c


def test_attribution_both_paths_and_since_filter(conn):
    flagged = material_people(conn, since="2026-07-20", as_of="2026-07-21")
    by_name = {m.name: m for m in flagged}
    assert set(by_name) == {"alice lead", "bob writer"}  # Unknown Stranger NOT minted
    a, b = by_name["alice lead"], by_name["bob writer"]
    assert (a.lab, a.n_insights) == ("openai", 1)  # stale insight filtered by since
    assert (b.lab, b.n_insights) == ("meta_fair", 1)
    assert "sparse memory" in b.evidence or "bob paper" in b.evidence
    # deterministic ordering
    assert [m.name for m in material_people(conn, since="2026-07-20", as_of="2026-07-21")] \
        == [m.name for m in flagged]
