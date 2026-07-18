"""Visibility scoring — the SECOND axis: public reputation, kept out of contribution.

Same discipline as the contribution scorer (registry.scoring): a small, capped,
log-transformed weighted sum with a per-signal breakdown, so a visibility score is
always explainable. Signals (all per-register-person):

  x_reach       followers        — audience reach (the dominant visibility signal)
  podcast       # appearances    — public thought-leadership presence
  conf_prom     # oral/spotlight — peer-SELECTED conference prominence (poster excluded)
  x_authority   listed count     — how many curate you into lists (authority proxy)

Paired with contribution, each person lands in the talent map:
  high contribution + LOW visibility  -> the under-the-radar layer-below (the alpha)
  high + high                         -> marquee (already priced in)
  low  + high                         -> influencer noise

The scoring math is pure (unit-tested directly); load_visibility_signals reads the
DB. Most people have NO visibility signal -> score 0.0, which is correct (visibility
is sparse); the map's value is among HIGH-contribution people.
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass, field
from typing import Literal

WEIGHTS: dict[str, float] = {
    "x_reach": 0.45,  # follower audience — the dominant reach signal
    "podcast": 0.25,  # invited onto podcasts — public presence
    "conf_prom": 0.20,  # oral/spotlight selection — peer-chosen prominence
    "x_authority": 0.10,  # list membership — curation/authority
}
# Saturation caps: at/above the cap contributes the signal's full weight.
CAP_FOLLOWERS = 100_000  # a researcher at 100k+ is maximally "visible" for our purpose
CAP_LISTED = 1_000
CAP_PODCAST = 5
CAP_CONF_PROM = 8

_SIGNAL_CAPS: dict[str, tuple[str, float]] = {
    "x_reach": ("followers", CAP_FOLLOWERS),
    "podcast": ("podcasts", CAP_PODCAST),
    "conf_prom": ("conf_prominent", CAP_CONF_PROM),
    "x_authority": ("listed", CAP_LISTED),
}

Quadrant = Literal["hidden_gem", "marquee", "rising_or_noise", "under_radar", "unmeasured"]


@dataclass(frozen=True)
class VisibilitySignals:
    name: str
    followers: int = 0
    listed: int = 0
    podcasts: int = 0  # # podcast appearances
    conf_prominent: int = 0  # # oral/spotlight talks (poster excluded)


@dataclass(frozen=True)
class VisibilityScored:
    name: str
    score: float
    breakdown: dict[str, float] = field(default_factory=dict)


def _log(x: float, cap: float) -> float:
    return math.log1p(min(x, cap)) / math.log1p(cap) if cap else 0.0


def score(s: VisibilitySignals) -> VisibilityScored:
    """0–1 visibility score with per-signal weighted breakdown (log-transformed,
    capped) — same shape as a contribution score, so the two compare cleanly."""
    parts = {
        key: WEIGHTS[key] * _log(getattr(s, attr), cap)
        for key, (attr, cap) in _SIGNAL_CAPS.items()
    }
    return VisibilityScored(
        name=s.name,
        score=round(sum(parts.values()), 4),
        breakdown={k: round(v, 4) for k, v in parts.items() if v},
    )


def classify(
    contribution: float, visibility: float | None, *, c_hi: float, v_hi: float
) -> Quadrant:
    """Talent-map quadrant. Thresholds are passed in (tunable) so the label is a
    transparent function of the two scores, not a hidden rule.

    visibility=None means NO visibility signal exists for this person (no fetched X
    metrics, no podcast, no oral/spotlight talk) — that is UNMEASURED, NOT "low".
    Conflating the two would falsely brand every data-gap person a 'hidden gem';
    only a person we actually measured as low-visibility earns that label."""
    if visibility is None:
        return "unmeasured"  # we lack the data to place them — not a signal
    c, v = contribution >= c_hi, visibility >= v_hi
    if c and not v:
        return "hidden_gem"  # high contribution, MEASURED-low visibility — the alpha
    if c and v:
        return "marquee"  # high both — already priced in
    if v and not c:
        return "rising_or_noise"  # visible, low measured contribution — watch/filter
    return "under_radar"  # low both — early or peripheral


def load_visibility_signals(conn: sqlite3.Connection) -> list[VisibilitySignals]:
    """Per-register-person visibility signals from X metrics, podcast appearances,
    and oral/spotlight conference talks. One row per person with any signal."""
    agg: dict[int, dict] = {}

    def row(eid: int, name: str) -> dict:
        return agg.setdefault(eid, {"name": name, "followers": 0, "listed": 0,
                                    "podcasts": 0, "conf_prominent": 0})

    for r in conn.execute(
        """SELECT x.entity_id AS eid, e.canonical_name AS name, x.followers, x.listed
           FROM x_user_metrics x JOIN entities e ON e.id = x.entity_id
           WHERE x.entity_id IS NOT NULL"""
    ):
        d = row(r["eid"], r["name"])
        d["followers"] = max(d["followers"], r["followers"] or 0)
        d["listed"] = max(d["listed"], r["listed"] or 0)
    for r in conn.execute(
        """SELECT ep.entity_id AS eid, e.canonical_name AS name, COUNT(*) AS n
           FROM episode_people ep JOIN entities e ON e.id = ep.entity_id
           WHERE ep.entity_id IS NOT NULL GROUP BY ep.entity_id"""
    ):
        row(r["eid"], r["name"])["podcasts"] = r["n"]
    for r in conn.execute(
        """SELECT ts.entity_id AS eid, e.canonical_name AS name, COUNT(*) AS n
           FROM talk_speakers ts
           JOIN conference_talks t ON t.id = ts.talk_id
           JOIN entities e ON e.id = ts.entity_id
           WHERE ts.entity_id IS NOT NULL AND t.session_type IN ('oral', 'spotlight')
           GROUP BY ts.entity_id"""
    ):
        row(r["eid"], r["name"])["conf_prominent"] = r["n"]

    return [VisibilitySignals(**d) for d in agg.values()]
