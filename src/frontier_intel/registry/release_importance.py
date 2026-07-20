"""Release importance — rank model/system-card releases by ADOPTION × RECENCY.

Fuses two objective, defensible signals (the brief wants validatable proxies, not
LLM vibes):
  * adoption — HuggingFace `downloads` (real-world uptake; the strongest "did this
    actually matter" proxy we have), pooled across the card and its linked paper;
  * recency — exponential half-life decay on the release date, so a last-month
    system card outranks a two-year-old model with the same adoption.

Closed-lab releases (OpenAI/Anthropic system cards) have NO downloads, so they'd
be unfairly buried by an adoption-only score — they instead lean on recency + a
source-authority floor (a flagship *system card* is important by its nature). The
scoring is pure + as-of-dated (no hidden datetime.now), so it's testable and
reproducible; link_cards_to_papers does the DB side.
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass, field
from datetime import date

from frontier_intel.ingestion.arxiv_ids import NEW_ID_HINTED, NEW_ID_URL
from frontier_intel.registry.adoption import adoption_percentile, momentum
from frontier_intel.registry.model_identity import canonical_key

HALF_LIFE_DAYS = 120.0  # ~one quarter; the brief's ~3-month window as a decay center
CAP_DOWNLOADS = 5_000_000  # HF-fallback adoption saturates here (a few M = "widely adopted")
# a closed-lab system card can't earn adoption; give it an authority floor so a
# fresh GPT-5 system card isn't ranked below a mid-tier open model.
SYSTEM_CARD_AUTHORITY = 0.35
# adoption + momentum are the rank-based usage axis (registry/adoption.py); authority
# keeps closed-lab system cards in contention. Combined, then scaled by release recency.
WEIGHTS = {"adoption": 0.45, "momentum": 0.25, "authority": 0.30}


@dataclass(frozen=True)
class Release:
    model: str
    lab_key: str
    kind: str  # model_card | system_card
    downloads: int | None
    published_at: str | None  # 'YYYY-MM-DD'
    paper_arxiv_id: str | None
    usage_pct: float | None = None  # OR+HF rank-aggregate adoption percentile (by canonical_key)
    momentum: float | None = None  # Δ percentile over the trailing window


@dataclass(frozen=True)
class ScoredRelease:
    model: str
    lab_key: str
    score: float
    recency: float
    breakdown: dict[str, float] = field(default_factory=dict)


def recency_weight(
    published_at: str | None, as_of: date, half_life_days: float = HALF_LIFE_DAYS
) -> float:
    """0.5^(age/half-life): 1.0 today, ~0.5 at one half-life, ~0 after years.
    Undated releases get a neutral-low 0.3 (present but not credited as fresh)."""
    if not published_at:
        return 0.3
    try:
        pub = date.fromisoformat(published_at[:10])
    except ValueError:
        return 0.3
    age = max(0, (as_of - pub).days)
    return 0.5 ** (age / half_life_days)


def _adoption(downloads: int | None) -> float:
    if not downloads:
        return 0.0
    return math.log1p(min(downloads, CAP_DOWNLOADS)) / math.log1p(CAP_DOWNLOADS)


def score_release(r: Release, as_of: date) -> ScoredRelease:
    """importance = (adoption + momentum + authority) x recency. Adoption is the
    rank-aggregate usage percentile (falls back to HF-downloads log-score when a
    release has no OpenRouter usage); momentum is its trailing-window change; a
    system-card authority floor keeps closed-lab releases in contention. Recency
    credits the RELEASE date, so a brand-new card with no usage yet still surfaces."""
    adoption = r.usage_pct if r.usage_pct is not None else _adoption(r.downloads)
    mom = r.momentum or 0.0
    authority = SYSTEM_CARD_AUTHORITY if r.kind == "system_card" else 0.0
    base = (
        WEIGHTS["adoption"] * adoption
        + WEIGHTS["momentum"] * mom
        + WEIGHTS["authority"] * authority
    )
    base = max(0.0, base)  # a fading model (negative momentum, no usage) floors at 0
    rec = recency_weight(r.published_at, as_of)
    return ScoredRelease(
        model=r.model,
        lab_key=r.lab_key,
        score=round(base * rec, 4),
        recency=round(rec, 3),
        breakdown={
            "adoption": round(WEIGHTS["adoption"] * adoption, 4),
            "momentum": round(WEIGHTS["momentum"] * mom, 4),
            "authority": round(WEIGHTS["authority"] * authority, 4),
            "recency_mult": round(rec, 3),
        },
    )


def link_cards_to_papers(conn: sqlite3.Connection) -> int:
    """Set model_cards.paper_arxiv_id from the first arXiv id found in the card
    text (skip the card's own id if it's a system card ON arXiv). Returns # linked."""
    linked = 0
    for row in conn.execute(
        "SELECT natural_key, url, text FROM model_cards WHERE text IS NOT NULL"
    ).fetchall():
        ids = NEW_ID_URL.findall(row["text"] or "") + NEW_ID_HINTED.findall(row["text"] or "")
        # a system card that IS an arXiv paper links to itself; keep that too
        ids += NEW_ID_URL.findall(row["url"]) if "arxiv.org" in (row["url"] or "") else []
        if not ids:
            continue
        conn.execute(
            "UPDATE model_cards SET paper_arxiv_id=? WHERE natural_key=?",
            (ids[0], row["natural_key"]),
        )
        linked += 1
    conn.commit()
    return linked


def load_releases(conn: sqlite3.Connection, as_of: date) -> list[Release]:
    """model_cards -> Release, attaching the OR+HF adoption percentile + momentum for
    each card's model (matched via the model_identity crosswalk)."""
    pct = adoption_percentile(conn, as_of)
    mom = momentum(conn, as_of)
    releases = []
    for r in conn.execute(
        "SELECT lab_key, kind, model, url, downloads, published_at, paper_arxiv_id "
        "FROM model_cards"
    ):
        model = r["model"] or r["url"].rstrip("/").split("/")[-1]
        ck = canonical_key(model)
        releases.append(
            Release(
                model=model,
                lab_key=r["lab_key"],
                kind=r["kind"],
                downloads=r["downloads"],
                published_at=r["published_at"],
                paper_arxiv_id=r["paper_arxiv_id"],
                usage_pct=pct.get(ck) if ck else None,
                momentum=mom.get(ck) if ck else None,
            )
        )
    return releases


def rank_releases(conn: sqlite3.Connection, as_of: date) -> list[ScoredRelease]:
    scored = [score_release(r, as_of) for r in load_releases(conn, as_of)]
    return sorted(scored, key=lambda s: s.score, reverse=True)
