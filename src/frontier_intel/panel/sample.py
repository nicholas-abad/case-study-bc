"""Eligible pool + stratified pair sampler for the scoring-validation panel.

Pool = clean-dossier entities only: those with >=1 report_authorships row
(entity-linked, collision-free). A github/x handle is a BONUS (feeds the
score-vs-fame stratum), not a gate — requiring it collapsed the pool to ~8.
Pairs are sampled across strata that TEST the score's ordering — especially the
layer-below (the stated goal) — comparable within lab where possible. Seeded
and deterministic. Impure only via `discover.load_contributor_signals`
(register read); no network at call time.
"""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

from frontier_intel.registry import discover, scoring
from frontier_intel.registry.resolution import normalize_person

GOLD = Path("eval/labels/register_gold.yaml")


@dataclass(frozen=True)
class PoolEntity:
    entity_id: int
    name: str  # bookkeeping only — never shown to a judge
    score: float
    rank: int  # 1-based, over the eligible pool
    role: str  # lead | layer_below | unknown
    lab: str | None
    followers: int | None
    n_reports: int


@dataclass(frozen=True)
class Pair:
    pair_id: str
    a: PoolEntity
    b: PoolEntity
    stratum: str  # layer_below | adjacent | score_vs_fame | anchor


def _gold_roles() -> dict[str, str]:
    if not GOLD.exists():
        return {}
    g = yaml.safe_load(GOLD.read_text())
    return {
        normalize_person(p["name"]): p["role"]
        for p in g.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }


def eligible_pool(conn: sqlite3.Connection) -> list[PoolEntity]:
    """Clean-dossier entities, contributor-score-ranked, with roles + followers."""
    roles = _gold_roles()
    # entity_id -> canonical_name (persons only)
    names = {
        r["id"]: r["canonical_name"]
        for r in conn.execute("SELECT id, canonical_name FROM entities WHERE kind = 'person'")
    }
    lab_of = {
        r["entity_id"]: r["lab_key"]
        for r in conn.execute("SELECT entity_id, lab_key FROM contributor_signals")
    }
    # eligible = has a landmark report AND a github/x handle
    have_report = {
        r["entity_id"]: r["n"]
        for r in conn.execute(
            "SELECT entity_id, COUNT(*) AS n FROM report_authorships GROUP BY entity_id"
        )
    }
    have_handle = {
        r["entity_id"]
        for r in conn.execute(
            "SELECT DISTINCT entity_id FROM identities WHERE namespace IN ('github', 'x')"
        )
    }
    followers = {
        r["entity_id"]: r["followers"]
        for r in conn.execute(
            "SELECT entity_id, followers FROM x_user_metrics WHERE entity_id IS NOT NULL"
        )
    }
    # contributor score, by name (entities are unique per person-name)
    ranked = scoring.rank(discover.load_contributor_signals(conn))
    score_of = {z.name: z.score for z in ranked}

    # Eligibility = an entity-linked landmark report (collision-free). A github/x
    # handle is a BONUS (feeds the score-vs-fame stratum + "ships code"), not a gate
    # — requiring it collapsed the pool to ~8. report_authorships is the clean guard.
    pool: list[PoolEntity] = []
    for eid, n_rep in have_report.items():
        if eid not in names:
            continue
        _ = have_handle  # (retained: handle presence informs strata, not eligibility)
        name = names[eid]
        if name not in score_of:
            continue
        pool.append(
            PoolEntity(
                entity_id=eid,
                name=name,
                score=score_of[name],
                rank=0,  # filled after sort
                role=roles.get(normalize_person(name), "unknown"),
                lab=lab_of.get(eid),
                followers=followers.get(eid),
                n_reports=n_rep,
            )
        )
    pool.sort(key=lambda p: p.score, reverse=True)
    return [
        PoolEntity(p.entity_id, p.name, p.score, i + 1, p.role, p.lab, p.followers, p.n_reports)
        for i, p in enumerate(pool)
    ]


def _pid(seed: int, a: PoolEntity, b: PoolEntity) -> str:
    lo, hi = sorted((a.entity_id, b.entity_id))
    return f"s{seed}-{lo}-{hi}"


def _is_layer(p: PoolEntity) -> bool:
    """Non-obvious contributor: labelled layer_below, or unknown (proxy) — NOT a gold lead."""
    return p.role in ("layer_below", "unknown")


def sample_pairs(conn: sqlite3.Connection, *, n: int = 80, seed: int = 1) -> list[Pair]:
    """Stratified, seeded, deduped. Prefers same-lab (comparable) pairs. Adapts
    down when the clean pool is small (returns as many as it can)."""
    rng = random.Random(seed)
    pool = eligible_pool(conn)
    seen: set[tuple[int, int]] = set()
    pairs: list[Pair] = []

    def add(a: PoolEntity, b: PoolEntity, stratum: str) -> bool:
        key = tuple(sorted((a.entity_id, b.entity_id)))
        if key in seen or a.entity_id == b.entity_id:
            return False
        seen.add(key)
        pairs.append(Pair(_pid(seed, a, b), a, b, stratum))
        return True

    def draw(cands: list[tuple[PoolEntity, PoolEntity]], stratum: str, k: int) -> None:
        rng.shuffle(cands)
        # prefer comparable (same-lab) pairs first
        cands.sort(key=lambda ab: 0 if ab[0].lab and ab[0].lab == ab[1].lab else 1)
        for a, b in cands:
            if len([p for p in pairs if p.stratum == stratum]) >= k:
                break
            add(a, b, stratum)

    layer = [p for p in pool if _is_layer(p)]
    leads = [p for p in pool if p.role == "lead"]
    withfoll = [p for p in pool if p.followers is not None]

    # budget per stratum (scaled to n)
    k_layer, k_adj, k_fame, k_anchor = (
        max(1, int(n * 0.5)),
        max(1, int(n * 0.25)),
        max(1, int(n * 0.15)),
        max(1, int(n * 0.10)),
    )

    # 1. layer-below vs layer-below (the mission) — adjacent-in-rank within the layer set
    lay_sorted = sorted(layer, key=lambda p: p.rank)
    draw([(lay_sorted[i], lay_sorted[j])
          for i in range(len(lay_sorted)) for j in range(i + 1, min(i + 4, len(lay_sorted)))],
         "layer_below", k_layer)

    # 2. adjacent-in-rank across the whole pool (fine-ordering test)
    draw([(pool[i], pool[i + 1]) for i in range(len(pool) - 1)], "adjacent", k_adj)

    # 3. score-contradicts-fame: score rank and follower rank disagree
    if len(withfoll) >= 2:
        by_foll = sorted(withfoll, key=lambda p: (p.followers or 0), reverse=True)
        foll_rank = {p.entity_id: i for i, p in enumerate(by_foll)}
        cands = [
            (x, y)
            for i, x in enumerate(withfoll)
            for y in withfoll[i + 1 :]
            # score says one way, followers say the other
            if (x.score > y.score) != (foll_rank[x.entity_id] < foll_rank[y.entity_id])
        ]
        draw(cands, "score_vs_fame", k_fame)

    # 4. anchors: a gold lead vs a layer-below (validates the judges)
    draw([(a, b) for a in leads for b in layer], "anchor", k_anchor)

    return pairs


def persist_pairs(conn: sqlite3.Connection, pairs: list[Pair], *, seed: int) -> None:
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for p in pairs:
        conn.execute(
            """INSERT OR IGNORE INTO panel_pairs
               (pair_id, entity_a, entity_b, stratum, rank_a, rank_b,
                role_a, role_b, seed, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (p.pair_id, p.a.entity_id, p.b.entity_id, p.stratum,
             p.a.rank, p.b.rank, p.a.role, p.b.role, seed, now),
        )
    conn.commit()
