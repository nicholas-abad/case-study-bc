"""Analysis math on hand-built verdicts — agreement, concordance (overall +
layer_below), permutation determinism, and fame-baseline lift."""

from __future__ import annotations

from frontier_intel.panel import analysis


def _pair(conn, pid, ea, eb, ra, rb, stratum):
    conn.execute(
        """INSERT INTO panel_pairs
           (pair_id, entity_a, entity_b, stratum, rank_a, rank_b, seed, created_at)
           VALUES (?,?,?,?,?,?,1,'t')""",
        (pid, ea, eb, stratum, ra, rb),
    )


def _verdict(conn, pid, judge, choice):
    conn.execute(
        """INSERT INTO panel_verdicts (pair_id, judge, choice, presented_a, created_at)
           VALUES (?,?,?,1,'t')""",
        (pid, judge, choice),
    )


def _build(conn):
    # P1: score prefers A (1<2); jurors unanimous A  -> agree + concordant
    _pair(conn, "p1", 1, 2, 1, 2, "layer_below")
    for j, ch in (("claude", "A"), ("gemini", "A"), ("openai", "A")):
        _verdict(conn, "p1", j, ch)
    # P2: score prefers B (rank_b 1 < rank_a 3); majority B (2 of 3) -> concordant, not unanimous
    _pair(conn, "p2", 2, 3, 3, 1, "adjacent")
    for j, ch in (("claude", "B"), ("gemini", "B"), ("openai", "A")):
        _verdict(conn, "p2", j, ch)
    conn.commit()


def test_wilson_edges():
    assert analysis.wilson(0, 0).n == 0
    full = analysis.wilson(1, 1)
    assert full.p == 1.0 and full.hi == 1.0


def test_majority():
    assert analysis._majority(["A", "A", "B"]) == "A"
    assert analysis._majority(["A", "B", "tie"]) is None


def test_inter_model_agreement(conn):
    _build(conn)
    p = analysis.inter_model_agreement(conn)
    assert (p.k, p.n) == (1, 2)  # p1 unanimous, p2 not


def test_concordance_overall_and_layer(conn):
    _build(conn)
    overall = analysis.score_jury_concordance(conn)
    assert (overall.k, overall.n) == (2, 2)
    layer = analysis.score_jury_concordance(conn, stratum="layer_below")
    assert (layer.k, layer.n) == (1, 1)


def test_permutation_is_seeded_and_deterministic(conn):
    a = analysis.permutation_p(2, 2, seed=1, iters=2000)
    b = analysis.permutation_p(2, 2, seed=1, iters=2000)
    assert a == b


def test_fame_baseline_lift(conn):
    _build(conn)
    # entity 1: few followers, entity 2: many. On p1 the score prefers A (entity1),
    # but the follower baseline prefers B (entity2) -> score beats fame here.
    conn.execute("INSERT INTO x_user_metrics (handle, entity_id, followers, retrieved_at)"
                 " VALUES ('h1', 1, 10, 't')")
    conn.execute("INSERT INTO x_user_metrics (handle, entity_id, followers, retrieved_at)"
                 " VALUES ('h2', 2, 100, 't')")
    conn.commit()
    fb = analysis.fame_baseline_lift(conn)
    assert fb["score"].k == 1 and fb["fame"].k == 0
    assert fb["lift"] == 1.0  # +100%: score concordant, fame not
