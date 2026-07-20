"""Adoption + momentum scoring from OpenRouter usage (impure: reads SQLite).

Two signals, both rank-based (the design principle: rank/percentile, not raw counts
— unit-free, skew-robust, and cross-source-combinable):

  * adoption_pct — a model's usage PERCENTILE, rank-aggregated across sources
    (OpenRouter inference traffic, covering open+closed models, + HuggingFace
    downloads for open models). Mean of whatever percentiles a model resolves on;
    the OR+HF pairing fires where the model_identity crosswalk resolves a model on
    both sources (the flagships), single-source elsewhere by design.
  * momentum — the CHANGE in that percentile over a trailing window (rising/falling).
    Computed CROSS-SECTIONALLY PER DATE, so it's invariant to the raw-metric scale
    seam in the reconstructed history (page snapshots ~daily tokens, API ~trailing-
    month) — only relative rank matters, and rank is preserved across the seam.

Pure ranking over DB reads; as-of-dated (no hidden now) so it's reproducible.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta

from frontier_intel.registry.model_identity import canonical_key
from frontier_intel.registry.resolution import normalize_person
from frontier_intel.registry.scoring import percentile_fn, report_size_weight

# When two views report the same (model, date), prefer the more stable window.
# page/month/day/... are time-disjoint eras in practice, so this rarely arbitrates.
_VIEW_PRIORITY = ("month", "page", "week", "day", "trending")
_RISING = 0.05  # |Δpercentile| above this reads as a real move, not noise


@dataclass(frozen=True)
class AdoptionScore:
    canonical_key: str
    lab_key: str | None
    adoption_pct: float
    momentum: float
    direction: str  # rising | falling | flat
    breakdown: dict[str, float] = field(default_factory=dict)


def _as_iso(d: date | str) -> str:
    return d.isoformat() if isinstance(d, date) else str(d)[:10]


def load_usage_series(conn: sqlite3.Connection) -> dict[str, list[tuple[str, int]]]:
    """canonical_key -> date-ordered [(observed_date, total_tokens)]. One point per
    date: variants sharing a canonical_key are summed within a view, then the
    highest-priority view available for that date wins."""
    agg: dict[tuple[str, str, str], int] = {}  # (key, date, view) -> tokens
    for r in conn.execute(
        "SELECT canonical_key, observed_date, view, prompt_tokens, completion_tokens "
        "FROM model_usage WHERE canonical_key IS NOT NULL"
    ):
        k = (r["canonical_key"], r["observed_date"], r["view"])
        agg[k] = agg.get(k, 0) + (r["prompt_tokens"] or 0) + (r["completion_tokens"] or 0)

    best: dict[tuple[str, str], tuple[int, int]] = {}  # (key, date) -> (view_rank, tokens)
    for (key, d, view), tok in agg.items():
        rank = _VIEW_PRIORITY.index(view) if view in _VIEW_PRIORITY else len(_VIEW_PRIORITY)
        cur = best.get((key, d))
        if cur is None or rank < cur[0]:
            best[(key, d)] = (rank, tok)

    series: dict[str, list[tuple[str, int]]] = {}
    for (key, d), (_, tok) in best.items():
        series.setdefault(key, []).append((d, tok))
    for key in series:
        series[key].sort()
    return series


def _latest_tokens(series: dict[str, list[tuple[str, int]]], as_of_iso: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for key, pts in series.items():
        prior = [t for d, t in pts if d <= as_of_iso]
        if prior:
            out[key] = prior[-1]
    return out


def _hf_downloads(conn: sqlite3.Connection) -> dict[str, int]:
    """canonical_key -> HF downloads (open models), keyed via the crosswalk."""
    hf: dict[str, int] = {}
    for r in conn.execute(
        "SELECT model, downloads FROM model_cards "
        "WHERE downloads IS NOT NULL AND model IS NOT NULL"
    ):
        ck = canonical_key(r["model"])
        if ck:
            hf[ck] = max(hf.get(ck, 0), r["downloads"])
    return hf


def _or_percentile(series: dict, as_of_iso: str) -> dict[str, float]:
    """canonical_key -> OpenRouter usage percentile at `as_of` — the properly
    DATED component (every observation carries its own date)."""
    or_tokens = _latest_tokens(series, as_of_iso)
    or_fn = percentile_fn(list(or_tokens.values()))
    return {k: or_fn(v) for k, v in or_tokens.items()}


def adoption_percentile(
    conn: sqlite3.Connection, as_of: date | str, *, series: dict | None = None
) -> dict[str, float]:
    """canonical_key -> adoption percentile at `as_of`, rank-aggregated (mean of the
    OpenRouter and HF percentiles the model resolves on).

    DATING CAVEAT: the OpenRouter component is dated per observation; the HF
    component is a CURRENT snapshot (model_cards.downloads has no history), so
    this blend is only fully honest for as_of ~ now. That's why momentum() below
    diffs the OR component alone — diffing a blend that embeds the same current
    HF value at both endpoints would halve real moves (and could even flip the
    sign for a model new to OR but long on HF)."""
    as_of_iso = _as_iso(as_of)
    series = series if series is not None else load_usage_series(conn)
    or_pct = _or_percentile(series, as_of_iso)

    hf = _hf_downloads(conn)
    hf_fn = percentile_fn(list(hf.values()))
    hf_pct = {k: hf_fn(v) for k, v in hf.items()}

    out: dict[str, float] = {}
    for k in set(or_pct) | set(hf_pct):
        parts = [p for p in (or_pct.get(k), hf_pct.get(k)) if p is not None]
        out[k] = round(sum(parts) / len(parts), 4)
    return out


def momentum(
    conn: sqlite3.Connection, as_of: date | str, *, window_days: int = 90
) -> dict[str, float]:
    """canonical_key -> Δ(OpenRouter usage percentile) vs the nearest snapshot
    on/before `as_of - window_days`. OR-ONLY by design: it's the dated series, so
    both endpoints are measured at their own times (no lookahead; see the dating
    caveat on adoption_percentile). In [-1, 1]; 0.0 when either endpoint is
    missing (can't measure change → neutral, not invented)."""
    as_of_d = as_of if isinstance(as_of, date) else date.fromisoformat(_as_iso(as_of))
    series = load_usage_series(conn)
    now_pct = _or_percentile(series, _as_iso(as_of_d))

    target = (as_of_d - timedelta(days=window_days)).isoformat()
    row = conn.execute(
        "SELECT MAX(observed_date) FROM model_usage WHERE observed_date <= ?", (target,)
    ).fetchone()
    t_lag = row[0] if row else None
    if not t_lag:
        return {k: 0.0 for k in now_pct}
    then_pct = _or_percentile(series, t_lag)
    return {
        k: round(now_pct[k] - then_pct[k], 4) if k in then_pct else 0.0 for k in now_pct
    }


def _direction(m: float) -> str:
    return "rising" if m > _RISING else "falling" if m < -_RISING else "flat"


def credit_contributors(
    conn: sqlite3.Connection,
    as_of: date | str,
    *,
    authors_by_arxiv=None,
) -> int:
    """Propagate model adoption to the PEOPLE who built the model — the join that
    makes 'who matters' include real-world impact, not just bibliometrics.

    Chain: model_cards.paper_arxiv_id (card->paper link) -> the paper's author list
    -> register entities -> contributor_signals.adoption_credit = the MAX of
    (adoption percentile x report_size_weight(n_authors)) over models this person
    authored (max, not sum: one blockbuster is the signal; variants shouldn't
    double-credit). The size weight is the house mega-list discipline: being
    1-of-200 on the R1 report is a much weaker individual signal than being one of
    a dozen authors of a widely-used model — an unweighted credit measurably
    compressed the gold lead/layer-below separation (same failure report_size_weight
    was built for).

    Author lists come from paper_authors where present; `authors_by_arxiv` (the
    same free arXiv fallback discovery uses) fills papers the day-stream lanes
    never saw. Unmatched authors are skipped, never minted — credit only flows to
    people the register already knows. Idempotent: stale credits reset each run.
    Returns the number of people credited."""
    pct = adoption_percentile(conn, as_of)
    credit: dict[int, float] = {}
    for card in conn.execute(
        "SELECT model, paper_arxiv_id FROM model_cards WHERE paper_arxiv_id IS NOT NULL"
    ).fetchall():
        ck = canonical_key(card["model"])
        p = pct.get(ck) if ck else None
        if not p:
            continue  # model has no measured adoption -> no credit to hand out
        names = [
            r["name"]
            for r in conn.execute(
                "SELECT name FROM paper_authors WHERE arxiv_id = ? ORDER BY position",
                (card["paper_arxiv_id"],),
            )
        ]
        if not names and authors_by_arxiv is not None:
            names = authors_by_arxiv(card["paper_arxiv_id"]) or []
        if not names:
            continue
        weighted = p * report_size_weight(len(names))  # mega-list discipline
        for name in names:
            row = conn.execute(
                """SELECT s.entity_id FROM entities e
                   JOIN contributor_signals s ON s.entity_id = e.id
                   WHERE e.kind = 'person' AND e.canonical_name = ?""",
                (normalize_person(name),),
            ).fetchone()
            if row:
                credit[row[0]] = max(credit.get(row[0], 0.0), weighted)

    conn.execute("UPDATE contributor_signals SET adoption_credit = 0.0")
    for eid, p in credit.items():
        conn.execute(
            "UPDATE contributor_signals SET adoption_credit = ? WHERE entity_id = ?",
            (round(p, 4), eid),
        )
    conn.commit()
    return len(credit)


def score_adoption(
    conn: sqlite3.Connection, as_of: date | str, *, window_days: int = 90
) -> list[AdoptionScore]:
    """All models with usage, scored by adoption + momentum, best-adoption first."""
    pct = adoption_percentile(conn, as_of)
    mom = momentum(conn, as_of, window_days=window_days)
    labs = {
        r["canonical_key"]: r["lab_key"]
        for r in conn.execute(
            "SELECT canonical_key, lab_key FROM model_usage "
            "WHERE canonical_key IS NOT NULL AND lab_key IS NOT NULL"
        )
    }
    scores = [
        AdoptionScore(
            canonical_key=k,
            lab_key=labs.get(k),
            adoption_pct=pct[k],
            momentum=mom.get(k, 0.0),
            direction=_direction(mom.get(k, 0.0)),
            breakdown={"adoption_pct": pct[k], "momentum": mom.get(k, 0.0)},
        )
        for k in pct
    ]
    return sorted(scores, key=lambda s: (-s.adoption_pct, s.canonical_key))
