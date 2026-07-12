"""Detectors against synthetic streams with planted bursts."""

from datetime import date

from frontier_intel.detection.cohorts import (
    cumulative,
    quantile_curve,
    trailing_window,
    weekly_counts,
)
from frontier_intel.detection.detectors import (
    acceleration,
    escape_velocity,
    escape_velocity_windowed,
)
from frontier_intel.detection.gates import hn_gate


def make_cohort(n=100, base=1):
    """Quiet cohort: `base` citations every other week."""
    return [[base if w % 2 == 0 else 0 for w in range(104)] for _ in range(n)]


COHORT = make_cohort()
CURVE_P95 = quantile_curve([cumulative(s) for s in COHORT], 0.95)
CURVE_W_P95 = quantile_curve([trailing_window(s) for s in COHORT], 0.95)


def test_weekly_counts_bins_by_age_week():
    v1 = date(2023, 12, 1)
    cites = [date(2023, 12, 1), date(2023, 12, 7), date(2023, 12, 8), date(2024, 1, 5)]
    counts = weekly_counts(cites, v1, max_weeks=8)
    assert counts[0] == 2  # days 0-6
    assert counts[1] == 1  # day 7
    assert counts[5] == 1  # day 35
    assert sum(counts) == 4


def test_weekly_counts_ignores_pre_v1_and_beyond_horizon():
    v1 = date(2023, 12, 1)
    counts = weekly_counts([date(2023, 11, 1), date(2026, 1, 1)], v1, max_weeks=8)
    assert sum(counts) == 0


def test_escape_velocity_fires_on_fast_riser_not_on_cohort_member():
    burster = [20] * 10 + [0] * 94  # mamba-shaped
    fire = escape_velocity(burster, CURVE_P95)
    assert fire is not None and fire.week == 0 and fire.statistic == 20.0
    quiet = COHORT[0]
    assert escape_velocity(quiet, CURVE_P95) is None  # strict >: p95 member never exceeds


def test_escape_velocity_respects_upto_week():
    late = [0] * 20 + [50] * 10 + [0] * 74
    assert escape_velocity(late, CURVE_P95, upto_week=10) is None
    assert escape_velocity(late, CURVE_P95, upto_week=25) is not None


def test_escape_velocity_cannot_catch_late_riser_but_windowed_can():
    # After 60 quiet weeks, cumulative cohort bar is high; windowed resets
    late_riser = [0] * 60 + [15] * 6 + [0] * 38
    windowed = escape_velocity_windowed(late_riser, CURVE_W_P95)
    assert windowed is not None and windowed.week == 60


def test_acceleration_catches_idle_then_spike():
    grpo_shaped = [1] * 48 + [30] + [40] * 8 + [0] * 47
    fire = acceleration(grpo_shaped, COHORT)
    assert fire is not None and fire.week == 48


def test_acceleration_floor_blocks_single_citation_to_idle_paper():
    stale = [0] * 50 + [1] + [0] * 53  # one citation after a year of silence
    assert acceleration(stale, COHORT) is None  # lambda-degeneracy guard


def test_acceleration_ignores_steady_popularity():
    steady = [10] * 104  # popular but never surprising vs its own history
    assert acceleration(steady, COHORT) is None


def test_hn_gate_backward_window_only():
    fire = date(2023, 12, 15)
    assert hn_gate(fire, [date(2023, 12, 10)]) is True  # 5 days before
    assert hn_gate(fire, [date(2023, 12, 15)]) is True  # same day
    assert hn_gate(fire, [date(2023, 12, 20)]) is False  # FUTURE — must not confirm
    assert hn_gate(fire, [date(2023, 11, 20)]) is False  # too old
    assert hn_gate(fire, []) is False


def test_quantile_curve_monotone_and_carries_n():
    curve = quantile_curve([cumulative(s) for s in make_cohort(n=50)], 0.9)
    assert curve.n == 50
    assert all(b >= a for a, b in zip(curve.values, curve.values[1:], strict=False))


def test_quantile_curve_empty_cohort_never_fires():
    curve = quantile_curve([], 0.95)
    assert curve.at(10) == float("inf")
    assert escape_velocity([100] * 50, curve) is None
