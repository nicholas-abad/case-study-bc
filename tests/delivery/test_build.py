"""delivery.build: the two-version pin against a seeded DB (F1).

The critical property: a report mixes facts from different prompt versions on
PURPOSE — v2 materiality/names/claims, v1 techniques — and stray rows of the
wrong version must not leak in.
"""

from __future__ import annotations

import pytest

from frontier_intel.delivery.build import build_bundle, latest_run
from frontier_intel.storage import connect

RUN = "2026-07-13T05:55:18Z"


def _seed(conn):
    now = "2026-07-13T00:00:00Z"
    conn.execute(
        """INSERT INTO llm_runs (id, task, subject_id, model, prompt_version, status, created_at)
           VALUES (1, 'x', 's', 'm', 'v2', 'ok', ?)""",
        (now,),
    )
    for pid, title in (("2301.00001", "Mamba"), ("2301.00002", "RWKV")):
        conn.execute(
            """INSERT INTO papers (arxiv_id, title, primary_category, categories,
                                   published_at, retrieved_at)
               VALUES (?, ?, 'cs.LG', 'cs.LG', ?, ?)""",
            (pid, title, now, now),
        )
        conn.execute(
            "INSERT INTO bursts (paper_id, detector, channel, fire_week, fire_date, run_at)"
            " VALUES (?, 'd', 's2', 1, ?, ?)",
            (pid, now, now),
        )
        conn.execute(
            "INSERT INTO burst_clusters (run_at, cluster_key, paper_id) VALUES (?, 'A', ?)",
            (RUN, pid),
        )
    # names + materiality: both v1 and v2 present; only v2 must be picked.
    for ver, name in (("v1", "OLD NAME"), ("v2", "Efficient architectures")):
        conn.execute(
            """INSERT INTO cluster_names
               (run_at, cluster_key, prompt_version, run_id, name, summary, observed_at)
               VALUES (?, 'A', ?, 1, ?, 'summary', ?)""",
            (RUN, ver, name, now),
        )
    for ver, score in (("v1", 1), ("v2", 4)):
        for persona, verdict in (("investment", "thesis-relevant"), ("ai_team", "investigate")):
            conn.execute(
                """INSERT INTO cluster_materiality
                   (run_at, cluster_key, persona, prompt_version, run_id, score, verdict,
                    rationale, observed_at)
                   VALUES (?, 'A', ?, ?, 1, ?, ?, 'why', ?)""",
                (RUN, persona, ver, score, verdict, now),
            )
    # claims: a v1 and a v2 grounded claim; only v2 must appear.
    for ver, text in (("v1", "OLD CLAIM"), ("v2", "2x faster")):
        conn.execute(
            """INSERT INTO claims (paper_id, run_id, prompt_version, claim_type, claim_text,
                                   span_text, source_doc_hash, grounded, observed_at)
               VALUES ('2301.00001', 1, ?, 'result', ?, 'span', 'h', 1, ?)""",
            (ver, text, now),
        )
    # an ungrounded v2 claim must be excluded too
    conn.execute(
        """INSERT INTO claims (paper_id, run_id, prompt_version, claim_type, claim_text,
                               span_text, source_doc_hash, grounded, observed_at)
           VALUES ('2301.00001', 1, 'v2', 'result', 'HALLUCINATED', 'span2', 'h', 0, ?)""",
        (now,),
    )
    # technique classified under v1 only -> value-chain implication
    conn.execute(
        """INSERT INTO paper_techniques
           (paper_id, prompt_version, run_id, technique, confidence, observed_at)
           VALUES ('2301.00001', 'v1', 1, 'efficient_architectures', 'high', ?)""",
        (now,),
    )
    conn.commit()


@pytest.fixture
def seeded(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed(conn)
    return conn


def test_latest_run_uses_pinned_version(seeded):
    assert latest_run(seeded) == RUN


def test_pins_v2_names_and_materiality(seeded):
    bundle = build_bundle(seeded, run_at=RUN)
    (m,) = bundle.movements
    assert m.name == "Efficient architectures"  # not "OLD NAME"
    assert m.take("investment").score == 4  # v2, not the v1 score of 1


def test_pins_v2_grounded_claims_only(seeded):
    (m,) = build_bundle(seeded, run_at=RUN).movements
    texts = {c.claim_text for c in m.claims}
    assert texts == {"2x faster"}  # v1 and ungrounded/hallucinated excluded


def test_v1_techniques_map_to_implications(seeded):
    (m,) = build_bundle(seeded, run_at=RUN).movements
    (imp,) = m.implications
    assert imp.family_key == "efficient_architectures"
    assert imp.tickers  # real tickers from value_chain.yaml
    assert m.kind == "movement"  # 2 papers


def test_context_stamps_backtest_channel(seeded):
    ctx = build_bundle(seeded, run_at=RUN).context
    assert ctx.channel == "s2" and ctx.is_backtest
    assert ctx.total_movements == 1


def test_raises_when_no_scored_run(tmp_path):
    conn = connect(tmp_path / "empty.sqlite")
    with pytest.raises(ValueError):
        build_bundle(conn)
