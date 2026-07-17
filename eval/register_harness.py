"""[PURE] Register-eval harness — the ground-truth metric tier (+ judge hooks).

A reproducible calculator: given the pre-registered gold set (register_gold.yaml)
and a RegisterView (a snapshot of what the register-under-test found), it computes
a PROFILE of metrics — never one combined score (the brief calls that a red flag).
Each metric targets one failure mode against obtainable ground truth.

Two tiers:
  * ground-truth (this file, PURE, reproducible): roster recall, rediscovery,
    ER precision/recall/F1, affiliation precision (Wilson CI), moves recall + latency;
  * judge (impure, added later): key-ness / faithfulness / significance / coverage-gap.
    RegisterEvalReport carries labelled None slots for these so the judge tier drops
    in without touching the pure metrics — and each ships with its human-agreement
    rate or is marked untrusted.

PURE: no network, no LLM. Roster author lists are fetched impurely elsewhere and
passed in. Reuses normalize_person + ident_key so names/identities are compared the
same way the register builds them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import yaml

from frontier_intel.registry.resolution import normalize_person


# --- identity + name keys (the register MUST build clusters with ident_key) -----
def name_key(name: str) -> str:
    """Coverage match key — casefolded normalized name."""
    return normalize_person(name)


def ident_key(source: str, ident: str) -> tuple[str, str]:
    """ER match key. arXiv ids are author names (normalized); handles are
    case-folded with a leading '@' stripped — gold writes "@ylecun" but the
    register stores the bare handle ("ylecun", "ibab_ml"), so without this an
    x-handle pair could NEVER match even with both endpoints present. Both the
    harness and discovery derive keys this way."""
    if source == "arxiv":
        return (source, normalize_person(ident))
    return (source, ident.strip().lstrip("@").casefold())


# --- the contract the discovery/ER layer will populate (synthetic in tests) -----
@dataclass(frozen=True)
class DetectedMove:
    person: str
    to: str
    detected_at: str  # ISO date the register flagged the move


@dataclass(frozen=True)
class RegisterView:
    person_names: frozenset[str]  # normalized (name_key) canonical names present
    identity_clusters: dict[tuple[str, str], int]  # ident_key -> ER cluster id
    detected_moves: tuple[DetectedMove, ...] = ()

    @classmethod
    def build(
        cls,
        *,
        names,
        identities=(),
        moves: tuple[DetectedMove, ...] = (),
    ) -> RegisterView:
        """Contract-safe constructor for the discovery layer: normalizes names
        via name_key and keys identities via ident_key, so a caller passing raw
        strings can't silently zero out coverage/ER. `identities` = iterable of
        (source, id, cluster_id). Prefer this over the raw fields."""
        return cls(
            person_names=frozenset(name_key(n) for n in names),
            identity_clusters={ident_key(s, i): c for s, i, c in identities},
            detected_moves=tuple(moves),
        )


# --- result types ---------------------------------------------------------------
@dataclass(frozen=True)
class Coverage:
    found: int
    total: int
    missed: tuple[str, ...] = ()

    @property
    def recall(self) -> float:
        return self.found / self.total if self.total else 0.0


@dataclass(frozen=True)
class ERScore:
    tp: int
    fp: int
    fn: int
    scored: int
    unscoreable: int  # pairs where an identity isn't in the register (coverage miss)

    @property
    def precision(self) -> float:
        d = self.tp + self.fp
        return self.tp / d if d else 0.0

    @property
    def recall(self) -> float:
        d = self.tp + self.fn
        return self.tp / d if d else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0


@dataclass(frozen=True)
class PrecisionCI:
    n: int
    correct: int
    p: float
    lo: float
    hi: float


@dataclass(frozen=True)
class MoveResult:
    total: int
    matched: tuple[tuple[str, int | None], ...]  # (person, latency_days | None)
    missed: tuple[str, ...]

    @property
    def recall(self) -> float:
        return len(self.matched) / self.total if self.total else 0.0


@dataclass(frozen=True)
class JudgeTier:
    """Impure judge slots — None until the (calibrated, cross-vendor) judge runs.
    Every value is trustworthy ONLY relative to calibration_agreement."""

    keyness_agreement: float | None = None  # kappa/Spearman vs human sample
    faithfulness_rate: float | None = None  # % affiliation claims evidence supports
    significance_agreement: float | None = None
    coverage_gap_leads: tuple[str, ...] = ()  # generative -> verify separately
    calibration_agreement: float | None = None  # the gate: judge-vs-human agreement


@dataclass
class RegisterEvalReport:
    roster: dict[str, Coverage] = field(default_factory=dict)
    roster_overall: Coverage | None = None
    rediscovery: Coverage | None = None
    er: ERScore | None = None
    affiliation: PrecisionCI | None = None
    moves: MoveResult | None = None
    judge: JudgeTier = field(default_factory=JudgeTier)

    def as_dict(self) -> dict:
        def cov(c: Coverage | None):
            return None if c is None else {"found": c.found, "total": c.total, "recall": c.recall}

        return {
            "ground_truth": {
                "roster_overall": cov(self.roster_overall),
                "roster_per": {k: cov(v) for k, v in self.roster.items()},
                "rediscovery": cov(self.rediscovery),
                "er": None
                if self.er is None
                else {
                    "precision": self.er.precision,
                    "recall": self.er.recall,
                    "f1": self.er.f1,
                    "scored": self.er.scored,
                    "unscoreable": self.er.unscoreable,
                },
                "affiliation_precision": None
                if self.affiliation is None
                else {
                    "p": self.affiliation.p,
                    "ci": [self.affiliation.lo, self.affiliation.hi],
                    "n": self.affiliation.n,
                },
                "moves": None
                if self.moves is None
                else {
                    "recall": self.moves.recall,
                    "matched": len(self.moves.matched),
                    "total": self.moves.total,
                },
            },
            "judge": {
                "calibration_agreement": self.judge.calibration_agreement,
                "keyness_agreement": self.judge.keyness_agreement,
                "faithfulness_rate": self.judge.faithfulness_rate,
                "significance_agreement": self.judge.significance_agreement,
                "coverage_gap_leads": list(self.judge.coverage_gap_leads),
            },
        }

    def summary(self) -> str:
        lines = ["REGISTER EVAL — profile (ground-truth tier)"]
        if self.roster_overall is not None:
            r = self.roster_overall
            lines.append(f"  roster recall     {r.recall:5.1%}  ({r.found}/{r.total} authors)")
        if self.rediscovery is not None:
            r = self.rediscovery
            lines.append(f"  rediscovery       {r.recall:5.1%}  ({r.found}/{r.total} held-out)")
        if self.er is not None:
            e = self.er
            lines.append(
                f"  ER  P={e.precision:4.0%} R={e.recall:4.0%} F1={e.f1:4.0%}"
                f"  (scored {e.scored}, unscoreable {e.unscoreable})"
            )
        if self.affiliation is not None:
            a = self.affiliation
            lines.append(f"  affil precision   {a.p:5.1%}  [{a.lo:.0%}, {a.hi:.0%}]  (n={a.n})")
        else:
            lines.append("  affil precision   — (needs human spot-check sample)")
        if self.moves is not None:
            m = self.moves
            lines.append(f"  moves recall      {m.recall:5.1%}  ({len(m.matched)}/{m.total})")
        cal = self.judge.calibration_agreement
        lines.append(
            "  judge tier        — (not run)"
            if cal is None
            else f"  judge tier        calibrated at {cal:.0%} agreement"
        )
        return "\n".join(lines)


# --- Wilson score interval (95%) -------------------------------------------------
def _wilson(correct: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = correct / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (p, max(0.0, center - half), min(1.0, center + half))


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    parts = s.split("-")
    try:
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        return None


# --- metrics (pure functions on passed-in data) ---------------------------------
def roster_recall(view_names: frozenset[str], roster_authors: list[str]) -> Coverage:
    """Coverage against a landmark report's FULL author list (immutable ground truth).

    Authors are de-duplicated by normalized name, so two genuinely different
    same-name people in one roster collapse to one slot (the documented v1
    resolution limit); roster_overall (in run()) sums found/total across
    rosters, so an author in two rosters counts twice in the aggregate."""
    wanted = {name_key(a) for a in roster_authors}
    missed = tuple(sorted(a for a in wanted if a not in view_names))
    return Coverage(found=len(wanted) - len(missed), total=len(wanted), missed=missed)


def rediscovery_rate(view_names: frozenset[str], held_out_names: list[str]) -> Coverage:
    """Of seed-hidden known people, fraction the register re-found (discovery vs lookup)."""
    wanted = {name_key(n) for n in held_out_names}
    missed = tuple(sorted(n for n in wanted if n not in view_names))
    return Coverage(found=len(wanted) - len(missed), total=len(wanted), missed=missed)


def er_scores(pairs: list[dict], clusters: dict[tuple[str, str], int]) -> ERScore:
    """Precision (over-merge guard) / recall (under-merge guard) on labeled pairs.
    Only pairs whose BOTH identities are known to the register are scored; the rest
    are unscoreable (a coverage miss, reported separately) — never counted as errors."""
    tp = fp = fn = scored = unscoreable = 0
    for pr in pairs:
        a = ident_key(pr["a"]["source"], str(pr["a"]["id"]))
        b = ident_key(pr["b"]["source"], str(pr["b"]["id"]))
        if a not in clusters or b not in clusters:
            unscoreable += 1
            continue
        scored += 1
        predicted_same = clusters[a] == clusters[b]
        gold_same = bool(pr["same"])
        if predicted_same and gold_same:
            tp += 1
        elif predicted_same and not gold_same:
            fp += 1
        elif not predicted_same and gold_same:
            fn += 1
    return ERScore(tp=tp, fp=fp, fn=fn, scored=scored, unscoreable=unscoreable)


def affiliation_precision(judgments: list[bool]) -> PrecisionCI | None:
    """Precision + Wilson 95% CI over a human-labeled sample. None => needs spot-check."""
    if not judgments:
        return None
    correct = sum(1 for j in judgments if j)
    p, lo, hi = _wilson(correct, len(judgments))
    return PrecisionCI(n=len(judgments), correct=correct, p=p, lo=lo, hi=hi)


def moves_recall(detected: tuple[DetectedMove, ...], gold_move_rows: list[dict]) -> MoveResult:
    """Did we catch known moves, and how fast (time-to-detect in days)?

    Matching is PERSON-granular: destination (`to`) is not required to match,
    because the register's recorded destination and the gold's are free-form and
    a mismatch there is a lead, not a miss. But a person can legitimately have
    MORE THAN ONE move (e.g. a founder-exit then a return), so detections are
    kept per-person as a list and each gold move consumes its nearest-by-date
    detection — a single detection can satisfy at most one gold move.

    Latency = detected_at − gold date, in days. Gold dates at month precision
    are treated as the 1st, which biases latency upward by up to ~a month;
    negative latency (detected before the official date) is kept as-is — it's
    meaningful signal, not an error."""
    from collections import defaultdict

    det_by_person: dict[str, list[DetectedMove]] = defaultdict(list)
    for d in detected:
        det_by_person[name_key(d.person)].append(d)

    matched: list[tuple[str, int | None]] = []
    missed: list[str] = []
    for gm in gold_move_rows:
        person = gm.get("person")
        if not person:
            continue
        cands = det_by_person.get(name_key(person), [])
        if not cands:
            missed.append(person)
            continue
        gd = _parse_date(gm.get("date"))
        # consume the detection nearest the gold date (undated -> first available)
        best = min(
            cands,
            key=lambda d: abs(
                ((_parse_date(d.detected_at) or gd or date.min) - (gd or date.min)).days
            ),
        )
        cands.remove(best)
        dd = _parse_date(best.detected_at)
        latency = (dd - gd).days if (gd and dd) else None
        matched.append((person, latency))
    total = sum(1 for gm in gold_move_rows if gm.get("person"))
    return MoveResult(total=total, matched=tuple(matched), missed=tuple(missed))


# --- gold loading + orchestration -----------------------------------------------
def load_gold(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def gold_held_out_names(gold: dict) -> list[str]:
    return [p["name"] for p in gold.get("held_out_people", []) if p.get("name")]


def gold_er_pairs(gold: dict) -> list[dict]:
    return list(gold.get("er_pairs", []))


def gold_moves(gold: dict) -> list[dict]:
    return [m for m in gold.get("known_moves", []) if m.get("person")]


def run(
    gold: dict,
    view: RegisterView,
    *,
    rosters: dict[str, list[str]] | None = None,
    affil_sample: list[bool] | None = None,
) -> RegisterEvalReport:
    """Assemble the ground-truth profile. `rosters` (roster_id -> author names) is
    fetched impurely and passed in; `affil_sample` is a human-labeled bool list.
    The judge tier is left as empty hooks — populated by a separate impure step."""
    report = RegisterEvalReport()

    rosters = rosters or {}
    if rosters:
        report.roster = {
            rid: roster_recall(view.person_names, authors) for rid, authors in rosters.items()
        }
        found = sum(c.found for c in report.roster.values())
        total = sum(c.total for c in report.roster.values())
        report.roster_overall = Coverage(found=found, total=total)

    report.rediscovery = rediscovery_rate(view.person_names, gold_held_out_names(gold))
    report.er = er_scores(gold_er_pairs(gold), view.identity_clusters)
    report.affiliation = affiliation_precision(affil_sample or [])
    report.moves = moves_recall(view.detected_moves, gold_moves(gold))
    return report
