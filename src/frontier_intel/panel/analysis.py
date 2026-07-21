"""[PURE] Panel analysis — the four honest, directional numbers.

From `panel_verdicts` + `panel_pairs` (+ `x_user_metrics` for the fame baseline):

  1. Inter-model agreement among the three jurors — the FIRST number. If judges
     don't agree, "importance" is ill-defined (a real finding), and everything
     downstream is weaker.
  2. Human <-> jury-majority agreement (on pairs a human also voted).
  3. Score <-> jury concordance: does the contributor score rank the jury-
     preferred person higher? Reported overall AND within the layer_below
     stratum (the mission), each with a Wilson CI, positive counts, and a
     permutation p-value vs a random-ranking null.
  4. Lift over a fame baseline: score-concordance minus follower-concordance on
     the follower-covered subset. If the score can't beat "rank by followers,"
     we say so.

Everything is directional (small n), reported with counts + CIs, never as a
validated AUC. Reads the DB only; imports no HTTP/LLM.
"""

from __future__ import annotations

import math
import random
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass

JURY_JUDGES = ("claude", "gemini", "openai")


@dataclass(frozen=True)
class Proportion:
    k: int  # successes
    n: int  # trials
    lo: float  # Wilson 95% CI
    hi: float

    @property
    def p(self) -> float:
        return self.k / self.n if self.n else float("nan")


def wilson(k: int, n: int, z: float = 1.96) -> Proportion:
    """Wilson score interval — honest for small n (never runs past [0,1])."""
    if n == 0:
        return Proportion(0, 0, float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return Proportion(k, n, max(0.0, center - half), min(1.0, center + half))


def _majority(choices: list[str]) -> str | None:
    """Majority canonical choice among jurors, or None if no strict majority
    (tie in the vote, or a two-way 'tie'-vs-decisive split)."""
    counts = Counter(choices)
    top, n = counts.most_common(1)[0]
    if n * 2 > len(choices):  # strict majority
        return top
    return None


def _verdicts_by_pair(conn: sqlite3.Connection) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = defaultdict(dict)
    for r in conn.execute("SELECT pair_id, judge, choice FROM panel_verdicts"):
        out[r["pair_id"]][r["judge"]] = r["choice"]
    return out


def inter_model_agreement(conn: sqlite3.Connection) -> Proportion:
    """Fraction of pairs (with >=2 jurors) where all present jurors agree."""
    by_pair = _verdicts_by_pair(conn)
    k = n = 0
    for judges in by_pair.values():
        votes = [judges[j] for j in JURY_JUDGES if j in judges]
        if len(votes) < 2:
            continue
        n += 1
        if len(set(votes)) == 1:
            k += 1
    return wilson(k, n)


def human_jury_agreement(conn: sqlite3.Connection) -> Proportion:
    """Fraction of human-voted pairs where the human matches the jury majority."""
    by_pair = _verdicts_by_pair(conn)
    k = n = 0
    for judges in by_pair.values():
        if "human" not in judges:
            continue
        maj = _majority([judges[j] for j in JURY_JUDGES if j in judges])
        if maj is None:
            continue
        n += 1
        if judges["human"] == maj:
            k += 1
    return wilson(k, n)


def _concordant(rank_a: int | None, rank_b: int | None, jury_choice: str) -> bool | None:
    """Does the score (lower rank = higher) agree with the jury's decisive pick?
    None when undecidable (a tie, or missing ranks)."""
    if jury_choice == "tie" or rank_a is None or rank_b is None or rank_a == rank_b:
        return None
    score_prefers = "A" if rank_a < rank_b else "B"
    return score_prefers == jury_choice


def score_jury_concordance(
    conn: sqlite3.Connection, *, stratum: str | None = None
) -> Proportion:
    """Score<->jury-majority concordance over decisive pairs (optionally within
    one stratum). The core validation number."""
    by_pair = _verdicts_by_pair(conn)
    q = "SELECT pair_id, rank_a, rank_b, stratum FROM panel_pairs"
    k = n = 0
    for r in conn.execute(q):
        if stratum and r["stratum"] != stratum:
            continue
        judges = by_pair.get(r["pair_id"], {})
        maj = _majority([judges[j] for j in JURY_JUDGES if j in judges])
        if maj is None:
            continue
        c = _concordant(r["rank_a"], r["rank_b"], maj)
        if c is None:
            continue
        n += 1
        k += int(c)
    return wilson(k, n)


def permutation_p(k: int, n: int, *, seed: int = 1, iters: int = 20000) -> float:
    """One-sided p-value that concordance k/n beats a coin (random ranking).
    Seeded + deterministic — this module stays replayable."""
    if n == 0:
        return float("nan")
    rng = random.Random(seed)
    obs = k
    hits = sum(
        1 for _ in range(iters) if sum(rng.random() < 0.5 for _ in range(n)) >= obs
    )
    return (hits + 1) / (iters + 1)


def fame_baseline_lift(conn: sqlite3.Connection) -> dict[str, Proportion | float]:
    """Score-concordance vs follower-concordance on the pairs where BOTH people
    have a follower count. Lift = score_p - fame_p (directional)."""
    by_pair = _verdicts_by_pair(conn)
    foll = {
        r["entity_id"]: r["followers"]
        for r in conn.execute(
            "SELECT entity_id, followers FROM x_user_metrics WHERE entity_id IS NOT NULL"
        )
    }
    sk = sn = fk = fn = 0
    for r in conn.execute("SELECT pair_id, entity_a, entity_b, rank_a, rank_b FROM panel_pairs"):
        fa, fb = foll.get(r["entity_a"]), foll.get(r["entity_b"])
        if fa is None or fb is None or fa == fb:
            continue
        judges = by_pair.get(r["pair_id"], {})
        maj = _majority([judges[j] for j in JURY_JUDGES if j in judges])
        if maj is None or maj == "tie":
            continue
        # score concordance on this covered subset
        cs = _concordant(r["rank_a"], r["rank_b"], maj)
        if cs is not None:
            sn += 1
            sk += int(cs)
        # fame concordance: more followers = "higher"
        fame_prefers = "A" if fa > fb else "B"
        fn += 1
        fk += int(fame_prefers == maj)
    score, fame = wilson(sk, sn), wilson(fk, fn)
    lift = (score.p - fame.p) if (sn and fn) else float("nan")
    return {"score": score, "fame": fame, "lift": lift}


def summarize(conn: sqlite3.Connection) -> dict[str, object]:
    """All four numbers in one dict — what the runner and Results page print."""
    overall = score_jury_concordance(conn)
    layer = score_jury_concordance(conn, stratum="layer_below")
    return {
        "inter_model_agreement": inter_model_agreement(conn),
        "human_jury_agreement": human_jury_agreement(conn),
        "score_jury_concordance": overall,
        "score_jury_concordance_p": permutation_p(overall.k, overall.n),
        "score_jury_concordance_layer_below": layer,
        "score_jury_concordance_layer_below_p": permutation_p(layer.k, layer.n),
        "fame_baseline": fame_baseline_lift(conn),
    }
