"""Registry accumulator: entities enter by DETECTION, with provenance.

The register is an accumulator, not a guest list (architecture doc): when a
paper bursts, its authors are promoted into the registry with a provenance
row naming the burst. Seeds (labs + hand-verified people) enter via
seed_registry.yaml with origin='seed'.

Reads author names from whichever table knows the paper: papers
(live-ingested) first, else the citing/cited graph gives nothing — burst
papers outside the live slice get their authors resolved lazily when the
arXiv metadata is fetched (deferred; recorded as a promotion with no
identities yet).
"""

from __future__ import annotations

import sqlite3

from frontier_intel.registry.resolution import normalize_person


def get_or_create_entity(
    conn: sqlite3.Connection, *, kind: str, name: str, origin: str, now: str
) -> int:
    canonical = normalize_person(name) if kind == "person" else name.strip()
    row = conn.execute(
        "SELECT id FROM entities WHERE kind = ? AND canonical_name = ?", (kind, canonical)
    ).fetchone()
    if row:
        return row["id"]
    cur = conn.execute(
        "INSERT INTO entities (kind, canonical_name, origin, first_seen) VALUES (?, ?, ?, ?)",
        (kind, canonical, origin, now),
    )
    return cur.lastrowid


def add_identity(
    conn: sqlite3.Connection,
    entity_id: int,
    *,
    namespace: str,
    value: str,
    tier: str,
    evidence_url: str | None,
    now: str,
) -> None:
    conn.execute(
        """INSERT OR IGNORE INTO identities
           (entity_id, namespace, value, evidence_url, tier, observed_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (entity_id, namespace, value, evidence_url, tier, now),
    )


def promote_burst_authors(conn: sqlite3.Connection, burst_id: int, now: str) -> int:
    """Promote every author of a bursting paper. Returns entities touched.

    Author names come from paper_authors when the paper is in our live slice;
    bursting papers outside it are recorded as a paper-level promotion so the
    gap is visible, not silent.
    """
    burst = conn.execute("SELECT * FROM bursts WHERE id = ?", (burst_id,)).fetchone()
    if burst is None:
        return 0
    paper_id = burst["paper_id"]
    authors = conn.execute(
        "SELECT name FROM paper_authors WHERE arxiv_id = ? ORDER BY position", (paper_id,)
    ).fetchall()
    detail = f"author of {paper_id}, burst {burst['detector']} fired {burst['fire_date']}"
    touched = 0
    for row in authors:
        entity_id = get_or_create_entity(
            conn, kind="person", name=row["name"], origin="burst", now=now
        )
        add_identity(
            conn,
            entity_id,
            namespace="arxiv_author",
            value=normalize_person(row["name"]),
            tier="strong",  # authorship is first-party metadata
            evidence_url=f"https://arxiv.org/abs/{paper_id}",
            now=now,
        )
        conn.execute(
            """INSERT OR IGNORE INTO entity_promotions
               (entity_id, reason, paper_id, burst_id, detail, observed_at)
               VALUES (?, 'burst_author', ?, ?, ?, ?)""",
            (entity_id, paper_id, burst_id, detail, now),
        )
        touched += 1
    if not authors:
        # visible gap: burst on a paper whose authors we don't have locally.
        # NULL entity_id escapes the UNIQUE constraint (SQLite NULLs are
        # distinct), so guard idempotency explicitly.
        exists = conn.execute(
            "SELECT 1 FROM entity_promotions WHERE reason='burst_no_local_authors'"
            " AND burst_id = ?",
            (burst_id,),
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO entity_promotions
                   (entity_id, reason, paper_id, burst_id, detail, observed_at)
                   VALUES (NULL, 'burst_no_local_authors', ?, ?, ?, ?)""",
                (paper_id, burst_id, f"burst on {paper_id}: no local author metadata", now),
            )
    return touched


def seed_from_config(conn: sqlite3.Connection, seed: dict, now: str) -> dict[str, int]:
    """Load seed_registry.yaml content: labs + hand-verified people."""
    counts = {"labs": 0, "people": 0}
    for lab in seed.get("labs", []):
        entity_id = get_or_create_entity(conn, kind="lab", name=lab["name"], origin="seed", now=now)
        for ns, key in (("domain", "domain"), ("github", "github_org"), ("hf_org", "hf_org")):
            if lab.get(key):
                add_identity(
                    conn,
                    entity_id,
                    namespace=ns,
                    value=lab[key],
                    tier="confirmed",
                    evidence_url=lab.get("evidence"),
                    now=now,
                )
        conn.execute(
            """INSERT OR IGNORE INTO entity_promotions
               (entity_id, reason, paper_id, detail, observed_at)
               VALUES (?, 'seed', NULL, ?, ?)""",
            (entity_id, lab.get("why", "seed lab"), now),
        )
        counts["labs"] += 1
    for person in seed.get("people", []):
        entity_id = get_or_create_entity(
            conn, kind="person", name=person["name"], origin="seed", now=now
        )
        add_identity(
            conn,
            entity_id,
            namespace="arxiv_author",
            value=normalize_person(person["name"]),
            tier="strong",
            evidence_url=person.get("evidence"),
            now=now,
        )
        if person.get("github"):
            add_identity(
                conn,
                entity_id,
                namespace="github",
                value=person["github"],
                tier=person.get("github_tier", "weak"),
                evidence_url=person.get("evidence"),
                now=now,
            )
        if person.get("x"):  # X handle, stored bare (no '@'); ident_key strips '@'
            add_identity(
                conn,
                entity_id,
                namespace="x",
                value=person["x"].lstrip("@").casefold(),
                tier=person.get("x_tier", "strong"),
                evidence_url=person.get("evidence"),
                now=now,
            )
        conn.execute(
            """INSERT OR IGNORE INTO entity_promotions
               (entity_id, reason, paper_id, detail, observed_at)
               VALUES (?, 'seed', NULL, ?, ?)""",
            (entity_id, person.get("why", "seed person"), now),
        )
        counts["people"] += 1
    conn.commit()
    return counts


def registry_summary(conn: sqlite3.Connection) -> dict:
    out = {}
    for kind in ("person", "lab"):
        out[kind] = conn.execute(
            "SELECT COUNT(*) c FROM entities WHERE kind = ?", (kind,)
        ).fetchone()["c"]
    out["by_origin"] = {
        r["origin"]: r["c"]
        for r in conn.execute("SELECT origin, COUNT(*) c FROM entities GROUP BY origin")
    }
    out["promotions"] = conn.execute("SELECT COUNT(*) c FROM entity_promotions").fetchone()["c"]
    return out
