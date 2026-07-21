"""Pool + sampler: eligibility (report_authorships, not a handle), seeded
determinism, dedup, and canonical pair ids."""

from __future__ import annotations

from frontier_intel.panel.sample import _pid, eligible_pool, sample_pairs


def test_pool_is_report_linked_not_handle_gated(conn):
    pool = eligible_pool(conn)
    ids = {p.entity_id for p in pool}
    # entity 2 has NO github/x handle but IS report-linked -> must be eligible
    assert ids == {1, 2, 3}


def test_pool_ranked_by_score_descending(conn):
    pool = eligible_pool(conn)
    scores = [p.score for p in pool]
    assert scores == sorted(scores, reverse=True)
    assert [p.rank for p in pool] == [1, 2, 3]


def test_sampler_is_seeded_and_deterministic(conn):
    a = sample_pairs(conn, n=10, seed=7)
    b = sample_pairs(conn, n=10, seed=7)
    assert [p.pair_id for p in a] == [p.pair_id for p in b]


def test_pairs_are_deduped_and_canonical(conn):
    pairs = sample_pairs(conn, n=10, seed=1)
    keys = [tuple(sorted((p.a.entity_id, p.b.entity_id))) for p in pairs]
    assert len(keys) == len(set(keys))  # no dup pair regardless of order
    for p in pairs:
        assert p.pair_id == _pid(1, p.a, p.b)
        assert p.a.entity_id != p.b.entity_id
