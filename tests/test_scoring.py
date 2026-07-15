"""Pure contributor scorer + the role-separation validation metric."""

from __future__ import annotations

import math

from frontier_intel.registry.scoring import (
    WEIGHTS,
    ContributorSignals,
    rank,
    role_separation_auc,
    score,
)


def test_breakdown_sums_to_score_and_is_bounded():
    s = score(ContributorSignals("x", n_lab_works=10, last_author_n=2, n_reports=1, n_sources=2))
    assert abs(sum(s.breakdown.values()) - s.score) < 1e-9
    assert 0.0 <= s.score <= 1.0


def test_a_senior_lead_outranks_a_junior():
    lead = ContributorSignals(
        "lead", n_lab_works=18, last_author_n=3, n_reports=3, n_repos_owned=5, n_sources=3
    )
    junior = ContributorSignals("junior", n_lab_works=2, first_author_n=1, n_sources=1)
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
        ContributorSignals("high", n_lab_works=18, last_author_n=3),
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
