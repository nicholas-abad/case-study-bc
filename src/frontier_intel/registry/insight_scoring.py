"""Insight scoring — the SIGNAL-VS-NOISE layer over extracted insights (impure: conn).

The extraction layer guarantees every insight is REAL (quote-grounded); this
layer decides which ones MATTER. Same house recipe as the contribution/
visibility/adoption scorers: a small, explainable weighted sum with caps and a
per-signal breakdown — never an opaque magic number.

Signals (weights sum to 1.0; the mix is judgment, stated not hidden):
  engagement    0.35  the source post's likes vs ITS OWN handle's median — the
                      validated crowd-materiality discriminator (real events run
                      20-35x an account's median; routine posts don't). Card-
                      sourced insights have no engagement -> neutral 0.5 (their
                      weight shifts to authority, where cards win).
  recency       0.30  half-life decay on the source EVENT date (post created_at /
                      card published_at) — the brief's ~3-month window.
  authority     0.20  source tier: lab-published cards (1.0) > org X post (0.6)
                      > an individual's post (0.4). Lab-official beats personal,
                      per the brief's "highest-value signal is published by the
                      lab" note.
  corroboration 0.15  the same development surfacing in MULTIPLE sources (the V4
                      launch appears in several posts) — log-capped cluster size.

The extractor's own `confidence` multiplies the total (high 1.0 / med 0.85 /
low 0.6): a weakly-supported insight can rank, but never above an equally-hot
well-supported one. Dedupe = same-lab summary token-Jaccard clustering; the
highest-(engagement, authority) member represents the cluster, the rest fold
into its corroboration count.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date

from frontier_intel.registry.release_importance import recency_weight
from frontier_intel.registry.scoring import _log, percentile_fn

WEIGHTS = {"engagement": 0.35, "recency": 0.30, "authority": 0.20, "corroboration": 0.15}
CAP_CORROBORATION = 3  # ~3 independent sources saturates the corroboration signal
_CONFIDENCE_MULT = {"high": 1.0, "med": 0.85, "low": 0.6}
# blog / paper_abstract (the v3 recent lanes): the lab's own publication — below
# the model-documentation cards (1.0), above an org's X post (0.6).
_AUTHORITY = {
    "system_card": 1.0,
    "model_card": 1.0,
    "blog": 0.8,
    "paper_abstract": 0.8,
    "x_org": 0.6,
    "x_person": 0.4,
}
_JACCARD_MERGE = 0.5  # summary token overlap at/above this (same lab) = same development


@dataclass(frozen=True)
class ScoredInsight:
    lab_key: str
    kind: str
    summary: str
    quote: str
    source_url: str
    source_tier: str  # system_card | model_card | x_org | x_person
    event_date: str | None
    score: float
    corroboration: int  # cluster size (1 = single-source)
    breakdown: dict[str, float] = field(default_factory=dict)


def handle_like_medians(conn: sqlite3.Connection) -> dict[str, float]:
    """handle -> median likes over ALL of that handle's posts (true median = mean
    of the middle one/two by count). The ONE definition of "handle median" —
    shared by the insight engagement score, the extraction gate, and the recent-
    window velocity preview, so the preview matches the gate it previews."""
    return {
        r["handle"]: float(r["med"] or 0.0)
        for r in conn.execute(
            """SELECT handle, AVG(likes) AS med FROM (
                   SELECT handle, likes, ROW_NUMBER() OVER
                       (PARTITION BY handle ORDER BY likes) AS rn,
                       COUNT(*) OVER (PARTITION BY handle) AS n
                   FROM x_posts WHERE likes IS NOT NULL)
               WHERE rn IN ((n+1)/2, (n+2)/2) GROUP BY handle"""
        )
    }


def _tokens(text: str) -> frozenset[str]:
    return frozenset(w for w in "".join(c.lower() if c.isalnum() else " " for c in text).split()
                     if len(w) > 2)


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _load_raw(conn: sqlite3.Connection) -> list[dict]:
    """insights joined to their sources: engagement (post likes + handle median),
    event date, and the authority tier (org vs person post via entity_id)."""
    rows = conn.execute(
        """SELECT i.lab_key, i.kind, i.summary, i.quote, i.source_url, i.source_type,
                  i.confidence,
                  p.likes AS likes, p.created_at AS post_date, p.handle AS handle,
                  p.entity_id AS post_entity,
                  c.published_at AS card_date,
                  b.published_iso AS blog_date,
                  pp.published_at AS paper_date
           FROM insights i
           LEFT JOIN x_posts p
             ON i.source_url = 'https://x.com/' || p.handle || '/status/' || p.post_id
           LEFT JOIN model_cards c ON i.source_url = c.url
                 OR (c.natural_key LIKE 'arxiv:%'
                     AND i.source_url = 'https://arxiv.org/abs/' || SUBSTR(c.natural_key, 7))
           LEFT JOIN blog_bodies b ON i.source_url = b.url
           LEFT JOIN papers pp
             ON i.source_url = 'https://arxiv.org/abs/' || pp.arxiv_id
           ORDER BY i.id"""
    ).fetchall()
    medians = handle_like_medians(conn)
    out = []
    for r in rows:
        if r["source_type"] in ("system_card", "model_card", "blog", "paper_abstract"):
            tier = r["source_type"]
        else:
            tier = "x_person" if r["post_entity"] is not None else "x_org"
        ratio = None
        if r["likes"] is not None and r["handle"]:
            ratio = float(r["likes"]) / max(medians.get(r["handle"], 1.0), 1.0)
        out.append({
            "lab_key": r["lab_key"], "kind": r["kind"], "summary": r["summary"],
            "quote": r["quote"], "source_url": r["source_url"], "tier": tier,
            "confidence": r["confidence"],
            "event_date": (
                r["post_date"] or r["card_date"] or r["blog_date"] or r["paper_date"] or ""
            )[:10]
            or None,
            "ratio": ratio,
        })
    return out


def _cluster(raw: list[dict]) -> list[list[dict]]:
    """Greedy same-lab clustering on summary token-Jaccard — the corroboration
    grouping (one development, many sources). Order-dependent by design: each
    cluster is anchored on its FIRST member's tokens (no centroid update), so a
    long chain of pairwise-similar summaries won't all merge — acceptable at
    this corpus size (~200), and anchoring beats chaining for precision."""
    clusters: list[tuple[str, frozenset[str], list[dict]]] = []
    for item in raw:
        toks = _tokens(item["summary"])
        for lab, ctoks, members in clusters:
            if lab == item["lab_key"] and _jaccard(toks, ctoks) >= _JACCARD_MERGE:
                members.append(item)
                break
        else:
            clusters.append((item["lab_key"], toks, [item]))
    return [members for _, _, members in clusters]


def load_scored_insights(conn: sqlite3.Connection, as_of: date) -> list[ScoredInsight]:
    """All stored insights, deduped and scored, best first."""
    raw = _load_raw(conn)
    # engagement percentile is cohort-relative over the posts that HAVE a ratio
    ratios = [i["ratio"] for i in raw if i["ratio"] is not None]
    pctl = percentile_fn(ratios)

    scored: list[ScoredInsight] = []
    for members in _cluster(raw):
        # representative: most-engaged, then most-authoritative
        rep = max(members, key=lambda i: (i["ratio"] or 0.0, _AUTHORITY[i["tier"]]))
        engagement = pctl(rep["ratio"]) if rep["ratio"] is not None else 0.5
        parts = {
            "engagement": WEIGHTS["engagement"] * engagement,
            "recency": WEIGHTS["recency"] * recency_weight(rep["event_date"], as_of),
            "authority": WEIGHTS["authority"] * _AUTHORITY[rep["tier"]],
            "corroboration": WEIGHTS["corroboration"]
            * _log(len(members), CAP_CORROBORATION),
        }
        mult = _CONFIDENCE_MULT.get(rep["confidence"], 0.85)
        breakdown = {k: round(v, 4) for k, v in parts.items()}
        breakdown["confidence_mult"] = mult
        scored.append(
            ScoredInsight(
                lab_key=rep["lab_key"],
                kind=rep["kind"],
                summary=rep["summary"],
                quote=rep["quote"],
                source_url=rep["source_url"],
                source_tier=rep["tier"],
                event_date=rep["event_date"],
                score=round(sum(parts.values()) * mult, 4),
                corroboration=len(members),
                breakdown=breakdown,
            )
        )
    return sorted(scored, key=lambda s: (-s.score, s.lab_key, s.summary))
