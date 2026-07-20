"""Pure contributor scorer + the role-separation validation metric."""

from __future__ import annotations

import math

from frontier_intel.registry.scoring import (
    WEIGHTS,
    ContributorSignals,
    position_weight,
    rank,
    role_separation_auc,
    score,
)


def test_default_position_is_an_asymmetric_u():
    n = 10
    w = [position_weight(p, n) for p in range(n)]
    half = n // 2
    assert all(w[i] > w[i + 1] for i in range(half - 1))  # front decays to the middle
    assert all(w[i] < w[i + 1] for i in range(half, n - 1))  # rises back to the last
    assert w[-1] > w[0]  # asymmetric: senior/PI end outweighs the first author
    assert position_weight(0, 1) == 3.0  # sole author: both ends, senior-weighted
    assert position_weight(0, 0) == 0.0 and position_weight(5, 3) == 0.0  # guards


def test_position_models_have_expected_shapes():
    from frontier_intel.registry.scoring import POSITION_MODELS

    n = 10
    flat = POSITION_MODELS["flat_ends"]
    assert flat(0, n) == 1.0 and flat(n - 1, n) == 1.0 and flat(5, n) == 0.0  # ends only
    front = POSITION_MODELS["front_only"]
    assert front(0, n) > front(1, n) > front(n - 1, n)  # no back bump
    uh, us = POSITION_MODELS["u_harmonic"], POSITION_MODELS["u_sqrt"]
    assert us(4, n) > uh(4, n)  # sqrt is the gentler U (more mid-list credit)
    for fn in POSITION_MODELS.values():
        assert fn(0, 0) == 0.0 and fn(5, 3) == 0.0  # guards on every model


def test_breakdown_sums_to_score_and_is_bounded():
    s = score(ContributorSignals("x", n_lab_works=10, position_credit=1.5, n_sources=2))
    assert abs(sum(s.breakdown.values()) - s.score) < 1e-9
    assert 0.0 <= s.score <= 1.0


def test_a_senior_lead_outranks_a_junior():
    lead = ContributorSignals(
        "lead",
        n_lab_works=18,
        position_credit=2.5,
        n_reports=3,
        report_credit=2.5,
        n_repos_owned=5,
        n_sources=3,
    )
    junior = ContributorSignals("junior", n_lab_works=2, position_credit=0.5, n_sources=1)
    assert score(lead).score > score(junior).score


def test_saturation_caps_prevent_single_signal_dominance():
    # frequency saturates at CAP_WORKS: 20 and 200 lab-works score identically
    a = score(ContributorSignals("a", n_lab_works=20))
    b = score(ContributorSignals("b", n_lab_works=200))
    assert a.score == b.score == round(WEIGHTS["frequency"], 4)


def test_corroboration_needs_two_sources():
    one = score(ContributorSignals("one", n_sources=1))
    two = score(ContributorSignals("two", n_sources=2))
    assert one.breakdown["corroboration"] == 0.0
    assert two.breakdown["corroboration"] == round(WEIGHTS["corroboration"], 4)


def test_rank_orders_best_first():
    sigs = [
        ContributorSignals("low", n_lab_works=1),
        ContributorSignals("high", n_lab_works=18, position_credit=2.5),
        ContributorSignals("mid", n_lab_works=8),
    ]
    assert [z.name for z in rank(sigs)] == ["high", "mid", "low"]


def test_role_separation_perfect_and_inverted():
    roles = {"a": "lead", "b": "lead", "c": "layer_below", "d": "layer_below"}
    perfect = {"a": 0.9, "b": 0.8, "c": 0.3, "d": 0.2}
    auc, n_lead, n_low = role_separation_auc(perfect, roles)
    assert auc == 1.0 and n_lead == 2 and n_low == 2

    inverted = {"a": 0.1, "b": 0.2, "c": 0.9, "d": 0.8}
    assert role_separation_auc(inverted, roles)[0] == 0.0


def test_role_separation_nan_when_a_class_is_absent():
    auc, n_lead, n_low = role_separation_auc({"a": 0.5}, {"a": "lead"})
    assert math.isnan(auc) and n_lead == 1 and n_low == 0


# --- transforms ------------------------------------------------------------


def test_all_transforms_stay_bounded_and_preserve_lead_over_junior():
    lead = ContributorSignals(
        "lead", n_lab_works=18, position_credit=2.5, n_reports=3, report_credit=2.5, n_sources=3
    )
    junior = ContributorSignals("junior", n_lab_works=2, position_credit=0.5, n_sources=1)
    for t in ("linear", "log", "percentile"):
        ranked = rank([lead, junior], transform=t)
        assert [z.name for z in ranked] == ["lead", "junior"]
        assert all(0.0 <= z.score <= 1.0 for z in ranked)


def test_log_compresses_the_tail_vs_linear():
    # below the cap, log gives a mid value MORE credit than linear (concave)
    sigs = [ContributorSignals("x", n_lab_works=5)]
    lin = rank(sigs, transform="linear")[0].breakdown["frequency"]
    log = rank(sigs, transform="log")[0].breakdown["frequency"]
    assert log > lin  # log1p(5)/log1p(20) > 5/20


def test_percentile_is_cohort_relative():
    # identical person scores differently depending on the cohort around them
    top = ContributorSignals("top", n_lab_works=10)
    peers_low = [top] + [ContributorSignals(f"p{i}", n_lab_works=1) for i in range(9)]
    peers_high = [top] + [ContributorSignals(f"p{i}", n_lab_works=100) for i in range(9)]
    s_low = next(z for z in rank(peers_low, transform="percentile") if z.name == "top").score
    s_high = next(z for z in rank(peers_high, transform="percentile") if z.name == "top").score
    assert s_low > s_high  # same person ranks higher among weaker peers


def test_report_size_weight_penalizes_mega_author_lists():
    from frontier_intel.registry.scoring import report_size_weight

    assert report_size_weight(1) == 1.0
    assert report_size_weight(2) == 1.0
    # strictly decreasing for growing lists; a focused report >> a mega-report
    assert report_size_weight(15) > report_size_weight(200) > report_size_weight(561)
    assert report_size_weight(561) < 0.15  # 1-of-561 is a weak per-person signal


def test_reports_signal_reads_report_credit_not_raw_count():
    from frontier_intel.registry.scoring import ContributorSignals, score

    # a flat count no longer moves the score; size-weighted credit does
    only_count = score(ContributorSignals("c", n_reports=99))
    weighted = score(ContributorSignals("w", report_credit=3.0))
    assert only_count.breakdown["reports"] == 0.0
    assert weighted.breakdown["reports"] > 0.0


def test_expected_position_credit_is_uniform_and_size_decaying():
    from frontier_intel.registry.scoring import expected_position_credit, position_weight

    # expected == mean of the position model over all positions (model-agnostic)
    n = 8
    assert expected_position_credit(n) == sum(position_weight(p, n) for p in range(n)) / n
    # nonzero (an alphabetical authorship is not worthless)…
    assert expected_position_credit(281) > 0.0
    # …but a random author of a mega-list has lower expected seniority than of a focused one
    assert expected_position_credit(10) > expected_position_credit(281)
    assert expected_position_credit(0) == 0.0
