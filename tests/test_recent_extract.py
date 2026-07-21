"""The Phase-1 lane builders — the secondary (paper) lane's tightened gate:
register-author-anchored AND community-vetted (attention), so the namesake
firehose can't reach extraction."""

from __future__ import annotations

import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

from frontier_intel.storage import connect  # noqa: E402
from recent_extract import paper_items  # noqa: E402

AS_OF = "2026-07-21"


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "pe.sqlite")
    c.execute(
        "INSERT INTO entities (id, kind, canonical_name, origin, first_seen)"
        " VALUES (1,'person','alice lead','seed','t')"
    )
    c.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, updated_at) VALUES (1,'openai','t')"
    )
    for aid in ("2607.00001", "2607.00002", "2607.00003"):
        c.execute(
            "INSERT INTO papers (arxiv_id, title, abstract, primary_category, categories,"
            " published_at, retrieved_at) VALUES (?,?,?,?,?,?,?)",
            (aid, "T", "a sufficiently long abstract body", "cs.LG", "cs.LG",
             "2026-06-01T00:00:00Z", "t"),
        )
    # p1,p2 authored by a register person; p3 by a non-register namesake
    c.execute(
        "INSERT INTO paper_authors (arxiv_id, position, name) VALUES"
        " ('2607.00001',0,'Alice Lead'), ('2607.00002',0,'Alice Lead'),"
        " ('2607.00003',0,'Random Stranger')"
    )
    # attention: p1 HF-featured, p3 HN story; p2 has NONE
    c.execute(
        "INSERT INTO signals (source, external_id, arxiv_id, kind, event_at, observed_at,"
        " last_observed_at, tier) VALUES"
        " ('hf_papers','f1','2607.00001','feature','t','t','t','cheap'),"
        " ('hn','h3','2607.00003','story','t','t','t','cheap')"
    )
    c.commit()
    return c


def test_paper_lane_requires_register_author_and_attention(conn):
    urls = {i.source_url for i in paper_items(conn, AS_OF)}
    # only p1 clears BOTH gates
    assert urls == {"https://arxiv.org/abs/2607.00001"}
    # p2: register author but NO attention -> excluded (not corroboration signal)
    assert "https://arxiv.org/abs/2607.00002" not in urls
    # p3: attention but NO register author (namesake) -> excluded
    assert "https://arxiv.org/abs/2607.00003" not in urls


def test_paper_items_shape(conn):
    items = paper_items(conn, AS_OF)
    assert len(items) == 1
    assert items[0].source_type == "paper_abstract" and items[0].lab_key == "openai"
