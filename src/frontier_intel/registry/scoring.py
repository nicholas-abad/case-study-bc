"""[PURE] Contribution scoring — rank "who matters" from the materialized signals.

This is the CONTRIBUTION axis: how central a person is to the lab's technical
output (a proxy from free authorship/code signals), NOT how famous they are.
Public reputation is a separate VISIBILITY axis; the two together are the talent
map (high contribution + low visibility = the under-the-radar layer-below).

Deliberately a SMALL, explainable weighted sum over a few complementary signals,
not a kitchen-sink model (the brief flags an arbitrary many-term weighted sum as
a red flag). Every score carries its per-signal breakdown so a ranking is always
explainable, and each signal is saturated at a cap so no single prolific
dimension dominates.

Signals (all free, from contributor_signals):
  frequency      n_lab_works     — centrality to the lab's recent output
  position       position_credit — U-shaped author-position credit: high at the
                                    FIRST author (did-the-work) AND the LAST author
                                    (senior/PI), hollow in the middle (see
                                    position_weight); accumulated over reports
  reports        n_reports       — presence on the lab's landmark work
  github         n_repos_owned   — ships code (reaches non-publishing engineers)
  adoption       adoption_credit — built a model the world actually USES: the max
                                    adoption percentile (OpenRouter+HF usage rank,
                                    registry/adoption.py) over models whose linked
                                    card/paper this person authored. Real-world
                                    impact, not bibliometrics. Sparse by design
                                    (flagships only) — 0 means unmeasured, so the
                                    weight stays modest.
  corroboration  n_sources>=2    — found by more than one independent channel

Author position is alphabetical-aware upstream: position_credit excludes
alphabetically-ordered author lists (discover.build_contributor_signals), so a
name that is merely alphabetically first earns no position credit here.

Deferred (documented, not silently dropped):
  * recency — needs per-author affiliation years (an extra OpenAlex call/author).
  * celebrity-control — down-weighting fame needs a fame signal we only get from
    paid sources (PDL/X); until then the score measures CONTRIBUTION to the lab's
    work, not visibility — the correct target for the register. (Visibility is a
    separate axis; contribution × visibility is the two-axis talent map.)
"""

from __future__ import annotations

import bisect
import functools
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

WEIGHTS: dict[str, float] = {
    "frequency": 0.28,
    "position": 0.37,  # U-shaped author position (first+last); was first 0.15 + last 0.25
    "reports": 0.13,
    "github": 0.09,
    "adoption": 0.08,  # built a widely-used model (sparse: flagship authors only)
    "corroboration": 0.05,
}

# Saturation caps: a signal at/above its cap contributes its full weight;
# beyond that it adds nothing (diminishing returns, dominance control).
CAP_WORKS = 20
CAP_POSITION = 3.0  # ~3 strong-position (first/last) reports saturates
CAP_REPORTS = 3  # scale of report_credit (~3 focused reports saturates)
CAP_REPOS = 10
CAP_ADOPTION = 1.0  # adoption_credit is already a percentile in [0,1]


def report_size_weight(n_authors: int) -> float:
    """Per-report breadth credit, DOWN-WEIGHTED by author-list size. Being one of
    a few authors on a focused report is a strong signal; being 1-of-hundreds on a
    flagship mega-report (GPT-4: 281, Llama 3: 561) is weak. Inverse-log decay:
    n<=2 -> 1.0, n=15 -> ~0.26, n=200 -> ~0.13, n=561 -> ~0.11.

    Why this exists: adding arXiv-recovered flagship teams to discovery (a coverage
    win) put many people on giant author lists, saturating a flat report COUNT and
    compressing lead/layer-below separation (role-AUC fell). Size-weighting restores
    it — the signal is now "focused co-authorship", not "appears on any big paper".
    Swappable + measurable via scripts/scoring_experiment.py, like the transforms."""
    if n_authors <= 2:
        return 1.0
    return 1.0 / math.log2(n_authors)


@dataclass(frozen=True)
class ContributorSignals:
    name: str
    n_lab_works: int = 0
    n_reports: int = 0  # raw count (provenance/display); scorer uses report_credit
    report_credit: float = 0.0  # size-weighted report breadth (feeds the scorer)
    position_credit: float = 0.0  # summed U-shaped author-position credit
    n_repos_owned: int = 0
    n_sources: int = 0  # number of independent channels that found this person
    adoption_credit: float = 0.0  # max adoption %ile of models they built (0 = unmeasured)


@dataclass(frozen=True)
class Scored:
    name: str
    score: float
    breakdown: dict[str, float]  # per-signal weighted contribution (sums to score)


def _guard(pos: int, n: int) -> bool:
    return n > 0 and 0 <= pos < n


def _pos_flat_ends(pos: int, n: int) -> float:
    """Binary bathtub: only first and last author, each 1.0 (the pre-U scheme)."""
    return 1.0 if _guard(pos, n) and (pos == 0 or pos == n - 1) else 0.0


def _pos_u_harmonic(pos: int, n: int) -> float:
    """Smooth U by absolute rank from BOTH ends: 1/(p+1) + 1/(n-p)."""
    return 1.0 / (pos + 1) + 1.0 / (n - pos) if _guard(pos, n) else 0.0


def _pos_u_sqrt(pos: int, n: int) -> float:
    """Gentler U (slower decay): 1/sqrt(p+1) + 1/sqrt(n-p)."""
    return 1.0 / math.sqrt(pos + 1) + 1.0 / math.sqrt(n - pos) if _guard(pos, n) else 0.0


def _pos_front_only(pos: int, n: int) -> float:
    """Front decay only — did-the-work, no senior/PI bump at the end."""
    return 1.0 / (pos + 1) if _guard(pos, n) else 0.0


def _pos_u_last_heavy(pos: int, n: int) -> float:
    """Asymmetric U: front gradient (did-work) + a HEAVIER senior/PI end
    (last-authorship weighted 2x), matching the convention that the last author
    outranks the first while still crediting 2nd > 3rd > 4th up front."""
    return 1.0 / (pos + 1) + 2.0 / (n - pos) if _guard(pos, n) else 0.0


# Candidate author-position models, swept in scripts/position_sweep.py.
POSITION_MODELS: dict[str, Callable[[int, int], float]] = {
    "flat_ends": _pos_flat_ends,
    "u_harmonic": _pos_u_harmonic,
    "u_sqrt": _pos_u_sqrt,
    "u_last_heavy": _pos_u_last_heavy,
    "front_only": _pos_front_only,
}

# Default model, chosen by the sweep (gold role-separation AUC): the asymmetric U
# won (0.80 vs 0.68 symmetric, 0.66 flat first/last, 0.30 front-only).
DEFAULT_POSITION_MODEL = "u_last_heavy"


@functools.lru_cache(maxsize=4096)
def expected_position_credit(n_authors: int) -> float:
    """Position credit for an authorship whose POSITION is uninformative — an
    ALPHABETICAL list, where first/last carry no seniority. The expected value of
    position_weight over an unknown position (mean over all positions), so an
    alphabetical authorship is treated as "an AVERAGE authorship", not "no
    authorship" (the prior void-to-zero locked alphabetical-lab authors out of the
    0.40-weight position signal entirely).

    Naturally small for a giant list (a random author of a 281-name paper has low
    expected seniority) and larger for a focused one — so it composes with the
    size intuition. It carries NO within-list discrimination: seniority genuinely
    isn't recoverable from an alphabetical list; that needs other signals. Model-
    agnostic (averages whatever POSITION model is active), so it survives a sweep."""
    if n_authors <= 0:
        return 0.0
    return sum(position_weight(pos, n_authors) for pos in range(n_authors)) / n_authors


def position_weight(pos: int, n_authors: int) -> float:
    """Author-position credit for one authorship, under the default model.

    The default is an ASYMMETRIC U (``u_last_heavy``): a front gradient by absolute
    rank (1st > 2nd > 3rd …, so did-the-work is graded, not binary) PLUS a heavier
    senior/PI bump at the last author (weighted 2x). So position dips through the
    middle and rises highest at the end — a U tilted toward seniority, which the
    gold role-separation sweep preferred. Absolute rank (not pos/n) keeps the
    front gradient meaningful while collapsing the middle of a 200-author list.
    See scripts/position_sweep.py for the model comparison."""
    return POSITION_MODELS[DEFAULT_POSITION_MODEL](pos, n_authors)


# Which raw attribute + cap backs each weighted signal (corroboration is binary,
# handled separately). Used to build the per-signal value transforms.
_SIGNAL_CAPS: dict[str, tuple[str, float]] = {
    "frequency": ("n_lab_works", CAP_WORKS),
    "position": ("position_credit", CAP_POSITION),
    "reports": ("report_credit", CAP_REPORTS),
    "github": ("n_repos_owned", CAP_REPOS),
    "adoption": ("adoption_credit", CAP_ADOPTION),
}

# Transform: how a raw count becomes a [0,1] signal before weighting.
#   linear     min(x,cap)/cap            — a linear ramp then hard clip (simple)
#   log        log1p(min(x,cap))/log1p(cap) — compresses the heavy tail (count data)
#   percentile fraction of the cohort <= x  — distribution-free, rank-native
# The signals are power-law-ish (Lotka's law), so linear over-rewards the tail;
# log and percentile are the distribution-aware alternatives. Which one wins is
# an empirical question — see scripts/scoring_experiment.py (role-separation AUC).
Transform = Literal["linear", "log", "percentile"]

# Default transform, chosen by the sweep (see scripts/scoring_experiment.py).
DEFAULT_TRANSFORM: Transform = "log"


def _linear(x: float, cap: float) -> float:
    return min(x, cap) / cap if cap else 0.0


def _log(x: float, cap: float) -> float:
    return math.log1p(min(x, cap)) / math.log1p(cap) if cap else 0.0


def percentile_fn(values: list[float]) -> Callable[[float], float]:
    """A cohort-relative percentile: pctl(x) = fraction of `values` <= x. Distribution-
    free and rank-native — reused by the adoption scorer for cross-source ranking."""
    ordered = sorted(values)
    n = len(ordered)

    def pctl(x: float) -> float:
        return bisect.bisect_right(ordered, x) / n if n else 0.0

    return pctl


_percentile_fn = percentile_fn  # internal alias (pre-existing callers)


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
    """Single-record convenience wrapper — scores one person under the register's
    default transform (delegates to rank), so a lone score can't diverge from a
    ranked score. (percentile is cohort-relative and degenerate for one record;
    the default is log, which is per-record.)"""
    return rank([s])[0]


def rank(
    signals: list[ContributorSignals], transform: Transform = DEFAULT_TRANSFORM
) -> list[Scored]:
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
