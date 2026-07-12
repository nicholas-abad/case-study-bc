"""[PURE] Cohort citation curves: empirical age-quantiles with honest n.

Data-in, data-out — no DB, no HTTP (zone contract). The harness feeds
weekly series; this module builds the quantile curves detectors compare
against.

Statistical posture (protocol.yaml: metrics.cohort_curves):
  * Quantiles target p90/p95 — never p99 at achievable n (the p99 of a few
    hundred heavy-tailed observations is whichever genuine bursters landed
    in the sample).
  * Curves are monotone-smoothed via running max (cumulative citations are
    monotone in age; sampling noise should not create dips).
  * Every curve carries its effective n; consumers must surface it.
  * NO POST-t INFORMATION: the harness must only pass papers from year-
    cohorts strictly PRIOR to the scored paper's year (leak fix from the
    methodology review) — this module trusts its caller on that.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


def weekly_counts(citing_v1_dates: list[date], paper_v1: date, max_weeks: int = 104) -> list[int]:
    """Citations per age-week (week 0 = the paper's first week of life)."""
    counts = [0] * max_weeks
    for d in citing_v1_dates:
        week = (d - paper_v1).days // 7
        if 0 <= week < max_weeks:
            counts[week] += 1
    return counts


def cumulative(series: list[int]) -> list[int]:
    out, total = [], 0
    for x in series:
        total += x
        out.append(total)
    return out


def trailing_window(series: list[int], window: int = 4) -> list[int]:
    """Sum of the trailing `window` weeks at each age (incl. current week)."""
    return [sum(series[max(0, i - window + 1) : i + 1]) for i in range(len(series))]


@dataclass(frozen=True)
class QuantileCurve:
    quantile: float
    values: list[float]  # per age-week
    n: int  # effective sample size behind every value

    def at(self, week: int) -> float:
        if not self.values:
            return float("inf")
        return self.values[min(week, len(self.values) - 1)]


def quantile_curve(
    series_by_paper: list[list[int]],
    quantile: float,
    max_weeks: int = 104,
    *,
    monotone: bool = True,
) -> QuantileCurve:
    """Empirical age-quantile curve over papers.

    series_by_paper are CUMULATIVE (monotone=True: running-max smoothing —
    sampling noise must not create dips in a monotone statistic) or
    TRAILING-WINDOW series (monotone=False: windowed quantiles legitimately
    peak early and decline; smoothing them measured the wrong statistic —
    PR #4 review, C4).

    Quantile rank uses the ceil convention ceil(q*n)-1: int(q*n)-1 sat one
    rank low whenever q*n was non-integer (anti-conservative — PR #4, S1).
    """
    import math

    n = len(series_by_paper)
    values: list[float] = []
    running = 0.0
    for week in range(max_weeks):
        at_week = sorted(s[week] if week < len(s) else s[-1] for s in series_by_paper)
        idx = min(n - 1, max(0, math.ceil(quantile * n) - 1)) if n else 0
        q = float(at_week[idx]) if n else float("inf")
        if monotone:
            running = max(running, q)
            values.append(running)
        else:
            values.append(q)
    return QuantileCurve(quantile=quantile, values=values, n=n)


def empirical_week_quantile(series_by_paper: list[list[int]], week: int, value: float) -> float:
    """Fraction of cohort papers with a WEEKLY count <= value at this age.

    The acceleration detector's rank statistic (no distributional
    assumptions — the methodology review's replacement for Poisson tails
    on overdispersed counts).
    """
    if not series_by_paper:
        return 1.0
    at_week = [s[week] if week < len(s) else 0 for s in series_by_paper]
    return sum(1 for x in at_week if x <= value) / len(at_week)
