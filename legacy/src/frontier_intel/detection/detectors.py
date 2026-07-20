"""[PURE] Burst detectors: escape velocity + acceleration.

Deliberately small and classical — this file is meant to be read in five
minutes and defended in an interview. All comparisons are STRICTLY GREATER
THAN the threshold (protocol.yaml: scoring.tie_rule — integer counts make
>= vs > materially different, so the rule is frozen).

Both detectors return the FIRST age-week they fire (or None): the harness
replays week by week, so "first fire" is the only event that matters.
"""

from __future__ import annotations

from dataclasses import dataclass

from frontier_intel.detection.cohorts import (
    QuantileCurve,
    cumulative,
    empirical_week_quantile,
    trailing_window,
)

# The acceleration detector's floor: below this weekly count, no fire —
# without it, an idle paper's lambda ~ 0 makes any single citation an
# arbitrarily extreme event (methodology review, finding 4a).
ACCEL_COUNT_FLOOR = 3


@dataclass(frozen=True)
class Fire:
    week: int  # age-week of first fire
    statistic: float  # the value that crossed
    threshold: float  # what it crossed


def escape_velocity(
    weekly: list[int],
    curve: QuantileCurve,
    *,
    upto_week: int | None = None,
) -> Fire | None:
    """Cumulative citations at age a STRICTLY ABOVE the cohort curve at a.

    Catches fast risers (Mamba-shaped). Structurally cannot catch late
    risers — that's the acceleration detector's job.
    """
    cum = cumulative(weekly)
    end = len(cum) if upto_week is None else min(upto_week + 1, len(cum))
    for week in range(end):
        bar = curve.at(week)
        if cum[week] > bar:
            return Fire(week=week, statistic=float(cum[week]), threshold=bar)
    return None


def escape_velocity_windowed(
    weekly: list[int],
    windowed_curve: QuantileCurve,
    *,
    window: int = 4,
    upto_week: int | None = None,
) -> Fire | None:
    """Trailing-window variant: less autocorrelated than cumulative, covers
    late risers in the same detector family (methodology review, finding 3)."""
    tw = trailing_window(weekly, window)
    end = len(tw) if upto_week is None else min(upto_week + 1, len(tw))
    for week in range(end):
        bar = windowed_curve.at(week)
        if tw[week] > bar:
            return Fire(week=week, statistic=float(tw[week]), threshold=bar)
    return None


def acceleration_rank_tests(
    weekly: list[int],
    *,
    surge_multiple: float = 4.0,
    trailing: int = 8,
    upto_week: int | None = None,
) -> int:
    """Count of week-cells reaching the rank check (floor + surge passed).

    The denominator for expected-null-fires reporting (protocol.yaml:
    metrics.expected_null_fires): under the null, each such cell fires with
    probability ~(1 - rank_quantile)."""
    tests = 0
    end = len(weekly) if upto_week is None else min(upto_week + 1, len(weekly))
    for week in range(1, end):
        count = weekly[week]
        if count <= ACCEL_COUNT_FLOOR:
            continue
        start = max(0, week - trailing)
        trail_mean = sum(weekly[start:week]) / max(1, week - start)
        if count <= surge_multiple * max(trail_mean, ACCEL_COUNT_FLOOR / trailing):
            continue
        tests += 1
    return tests


def acceleration(
    weekly: list[int],
    cohort_weekly: list[list[int]],
    *,
    rank_quantile: float = 0.99,
    surge_multiple: float = 4.0,
    trailing: int = 8,
    upto_week: int | None = None,
) -> Fire | None:
    """Idle-then-spike detector, empirical-rank formulation.

    Fires at the first week where ALL of:
      1. weekly count > ACCEL_COUNT_FLOOR                (degenerate-lambda guard)
      2. weekly count > surge_multiple x trailing mean   (own-history surprise)
      3. cohort empirical rank of the count > rank_quantile
         (cross-sectional surprise, no distributional assumptions)

    DESIGN CASE DISCLOSURE: this detector was designed with GRPO's
    idle-11-months-then-spike timeline in mind; GRPO is excluded from its
    recall claims (protocol.yaml: scoring.grpo_design_case).
    """
    end = len(weekly) if upto_week is None else min(upto_week + 1, len(weekly))
    for week in range(1, end):
        count = weekly[week]
        if count <= ACCEL_COUNT_FLOOR:
            continue
        start = max(0, week - trailing)
        trail_mean = sum(weekly[start:week]) / max(1, week - start)
        if count <= surge_multiple * max(trail_mean, ACCEL_COUNT_FLOOR / trailing):
            continue
        rank = empirical_week_quantile(cohort_weekly, week, count - 1)
        if rank > rank_quantile:
            return Fire(week=week, statistic=float(count), threshold=surge_multiple * trail_mean)
    return None
