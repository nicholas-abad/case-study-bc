"""Visibility scoring (pure) + the talent-map classifier."""

from __future__ import annotations

from frontier_intel.registry.visibility import (
    VisibilitySignals,
    classify,
    load_visibility_signals,
    score,
)
from frontier_intel.storage import connect


def test_score_weights_reach_dominant_and_breaks_down():
    # a highly-followed, podcasted researcher scores high; breakdown sums to score
    s = score(
        VisibilitySignals("Star", followers=100_000, listed=1000, podcasts=5, conf_prominent=8)
    )
    assert s.score > 0.9
    assert abs(sum(s.breakdown.values()) - s.score) < 1e-6
    assert s.breakdown["x_reach"] > s.breakdown["podcast"]  # reach is the dominant signal


def test_no_signal_scores_zero():
    s = score(VisibilitySignals("Nobody"))
    assert s.score == 0.0 and s.breakdown == {}


def test_reach_saturates_at_cap():
    # Musk-scale and a 100k researcher score the SAME on reach (cap), by design
    a = score(VisibilitySignals("a", followers=100_000))
    b = score(VisibilitySignals("b", followers=240_000_000))
    assert a.breakdown["x_reach"] == b.breakdown["x_reach"]


def test_classify_quadrants():
    # the money quadrant: high contribution, MEASURED-low visibility
    assert classify(0.55, 0.05, c_hi=0.4, v_hi=0.3) == "hidden_gem"
    assert classify(0.55, 0.60, c_hi=0.4, v_hi=0.3) == "marquee"
    assert classify(0.10, 0.60, c_hi=0.4, v_hi=0.3) == "rising_or_noise"
    assert classify(0.10, 0.05, c_hi=0.4, v_hi=0.3) == "under_radar"


def test_no_visibility_data_is_unmeasured_not_hidden_gem():
    # the honest guard: a high-contribution person with NO visibility signal is
    # UNMEASURED, not a false "hidden gem" (that would brand every data gap alpha).
    assert classify(0.55, None, c_hi=0.4, v_hi=0.3) == "unmeasured"
    assert classify(0.10, None, c_hi=0.4, v_hi=0.3) == "unmeasured"


def test_load_aggregates_signals_per_person(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    conn.execute(
        "INSERT INTO entities (id, kind, canonical_name, origin, first_seen) "
        "VALUES (1,'person','jane roe','seed','2026-01-01')"
    )
    conn.execute(
        "INSERT INTO x_user_metrics (handle, entity_id, followers, listed, verified, "
        "retrieved_at) VALUES ('jroe',1,52000,480,1,'2026-07-18')"
    )
    conn.execute(
        "INSERT INTO podcast_episodes (id, show, title, natural_key, transcript_available,"
        " retrieved_at) VALUES (1,'dwarkesh','ep','g1',0,'2026-07-18')"
    )
    conn.execute(
        "INSERT INTO episode_people (episode_id, entity_id, name, role, match_source) "
        "VALUES (1,1,'jane roe','guest','x')"
    )
    conn.execute(
        "INSERT INTO conference_talks (id, conference, year, title, session_type, url, "
        "retrieved_at) VALUES (1,'icml',2025,'t','oral','http://x','2026-07-18')"
    )
    conn.execute(
        "INSERT INTO conference_talks (id, conference, year, title, session_type, url, "
        "retrieved_at) VALUES (2,'icml',2025,'p','poster','http://y','2026-07-18')"
    )
    conn.execute(
        "INSERT INTO talk_speakers (talk_id, entity_id, name, position) VALUES (1,1,'jr',0)"
    )
    conn.execute(
        "INSERT INTO talk_speakers (talk_id, entity_id, name, position) VALUES (2,1,'jr',0)"
    )
    conn.commit()

    sigs = {s.name: s for s in load_visibility_signals(conn)}
    j = sigs["jane roe"]
    assert j.followers == 52000 and j.listed == 480 and j.podcasts == 1
    assert j.conf_prominent == 1  # only the ORAL talk counts, the poster is excluded
