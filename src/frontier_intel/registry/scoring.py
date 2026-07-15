"""[PURE] Contributor scoring — rank "who matters" from the materialized signals.

Deliberately a SMALL, explainable weighted sum over a few complementary signals,
not a kitchen-sink model (the brief flags an arbitrary many-term weighted sum as
a red flag). Every score carries its per-signal breakdown so a ranking is always
explainable, and each signal is saturated at a cap so no single prolific
dimension dominates.

Signals (all free, from contributor_signals):
  frequency      n_lab_works    — centrality to the lab's recent output
  last_author    last_author_n  — seniority / PI-ness (non-alphabetical reports only)
  first_author   first_author_n — did-the-work (non-alphabetical reports only)
  reports        n_reports      — presence on the lab's landmark work
  github         n_repos_owned  — ships code (reaches non-publishing engineers)
  corroboration  n_sources>=2   — found by more than one independent channel

Author position is ALREADY alphabetical-aware upstream: first/last counts exclude
alphabetically-ordered author lists (discover.build_contributor_signals), so a
name that is merely alphabetically first earns no seniority credit here.

Deferred (documented, not silently dropped):
  * recency — needs per-author affiliation years (an extra OpenAlex call/author).
  * celebrity-control — down-weighting fame needs a fame signal we only get from
    paid sources (PDL/X); until then the score measures lab importance, not
    visibility, which is the correct target for the register.
"""

from __future__ import annotations

import bisect
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

WEIGHTS: dict[str, float] = {
    "frequency": 0.30,
    "last_author": 0.25,
    "first_author": 0.15,
    "reports": 0.15,
    "github": 0.10,
    "corroboration": 0.05,
}

# Saturation caps: a signal at/above its cap contributes its full weight;
# beyond that it adds nothing (diminishing returns, dominance control).
CAP_WORKS = 20
CAP_LAST = 3
CAP_FIRST = 3
CAP_REPORTS = 3
CAP_REPOS = 10


@dataclass(frozen=True)
class ContributorSignals:
    name: str
    n_lab_works: int = 0
    n_reports: int = 0
    first_author_n: int = 0
    last_author_n: int = 0
    n_repos_owned: int = 0
    n_sources: int = 0  # number of independent channels that found this person


@dataclass(frozen=True)
class Scored:
    name: str
    score: float
    breakdown: dict[str, float]  # per-signal weighted contribution (sums to score)


# Which raw attribute + cap backs each weighted signal (corroboration is binary,
# handled separately). Used to build the per-signal value transforms.
_SIGNAL_CAPS: dict[str, tuple[str, int]] = {
    "frequency": ("n_lab_works", CAP_WORKS),
    "last_author": ("last_author_n", CAP_LAST),
    "first_author": ("first_author_n", CAP_FIRST),
    "reports": ("n_reports", CAP_REPORTS),
    "github": ("n_repos_owned", CAP_REPOS),
}

# Transform: how a raw count becomes a [0,1] signal before weighting.
#   linear     min(x,cap)/cap            — a linear ramp then hard clip (simple)
#   log        log1p(min(x,cap))/log1p(cap) — compresses the heavy tail (count data)
#   percentile fraction of the cohort <= x  — distribution-free, rank-native
# The signals are power-law-ish (Lotka's law), so linear over-rewards the tail;
# log and percentile are the distribution-aware alternatives. Which one wins is
# an empirical question — see scripts/scoring_experiment.py (role-separation AUC).
Transform = Literal["linear", "log", "percentile"]


def _linear(x: float, cap: int) -> float:
    return min(x, cap) / cap if cap else 0.0


def _log(x: float, cap: int) -> float:
    return math.log1p(min(x, cap)) / math.log1p(cap) if cap else 0.0


def _percentile_fn(values: list[int]) -> Callable[[float], float]:
    ordered = sorted(values)
    n = len(ordered)

    def pctl(x: float) -> float:
        return bisect.bisect_right(ordered, x) / n if n else 0.0

    return pctl


def _normalizers(
    signals: list[ContributorSignals], transform: Transform
) -> dict[str, tuple[str, Callable[[float], float]]]:
    """One (attr, fn) per weighted signal for the chosen transform. percentile is
    cohort-relative, so it's built from the whole `signals` population."""
    fns: dict[str, tuple[str, Callable[[float], float]]] = {}
    for key, (attr, cap) in _SIGNAL_CAPS.items():
        if transform == "percentile":
            fns[key] = (attr, _percentile_fn([getattr(s, attr) for s in signals]))
        elif transform == "log":
            fns[key] = (attr, lambda x, cap=cap: _log(x, cap))
        else:
            fns[key] = (attr, lambda x, cap=cap: _linear(x, cap))
    return fns


def _score_one(
    s: ContributorSignals, fns: dict[str, tuple[str, Callable[[float], float]]]
) -> Scored:
    parts = {k: fn(getattr(s, attr)) for k, (attr, fn) in fns.items()}
    parts["corroboration"] = 1.0 if s.n_sources >= 2 else 0.0
    breakdown = {k: round(WEIGHTS[k] * v, 4) for k, v in parts.items()}
    return Scored(name=s.name, score=round(sum(breakdown.values()), 4), breakdown=breakdown)


def score(s: ContributorSignals) -> Scored:
    """Single-record weighted, explainable score in [0, 1] (linear transform).

    For the cohort-relative percentile transform use rank(); a single record has
    no cohort. Kept for callers that score one person at a time."""
    return _score_one(s, _normalizers([s], "linear"))


def rank(signals: list[ContributorSignals], transform: Transform = "log") -> list[Scored]:
    """Score everyone and sort best-first (ties broken by name for determinism).

    Default transform is `log`: on the live register it gave the best gold
    role-separation AUC (0.74 vs 0.72 linear, 0.57 percentile — percentile flattens
    the heavy tail that identifies leads). See scripts/scoring_experiment.py."""
    fns = _normalizers(signals, transform)
    return sorted((_score_one(s, fns) for s in signals), key=lambda z: (-z.score, z.name))


def role_separation_auc(
    scores: dict[str, float], roles: dict[str, str]
) -> tuple[float, int, int]:
    """Validation metric: does the score rank leads above the layer-below?

    Pairwise/rank AUC over (lead, layer_below) pairs among people we actually
    scored — fraction of pairs where the lead outscores the lower (ties count
    half). 1.0 = perfect separation, 0.5 = no better than chance. Keys must be
    pre-normalized by the caller. Returns (auc, n_leads_scored, n_lower_scored);
    auc is NaN when either class is empty (report coverage alongside it).
    """
    leads = [scores[n] for n, r in roles.items() if r == "lead" and n in scores]
    lowers = [scores[n] for n, r in roles.items() if r == "layer_below" and n in scores]
    pairs = len(leads) * len(lowers)
    if not pairs:
        return float("nan"), len(leads), len(lowers)
    concordant = sum(
        (1.0 if hi > lo else 0.5 if hi == lo else 0.0) for hi in leads for lo in lowers
    )
    return concordant / pairs, len(leads), len(lowers)
