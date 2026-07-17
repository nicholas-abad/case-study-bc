"""One-time migration: merge accent-split person entities left by the pre-fold era.

normalize_person now folds accents, but the persistent DB accumulated entity rows
under the OLD (accent-preserving) key — so the same person exists twice
("baptiste roziere" AND "baptiste rozière"), splitting their signals and halving
their score. This re-folds every person entity and merges each accent-split group
into one, re-pointing all 8 entity_id foreign keys.

Signal tables (contributor_signals) MERGE on collision — the two spellings sit on
DIFFERENT works, so counts are additive; latest_year takes max; sources union;
github_login coalesces. Link tables re-point with OR IGNORE (the target may
already hold the same (entity, item) edge), then orphaned loser rows are deleted.

Dry by default; --apply commits. Idempotent: a second run finds nothing to do.

  uv run python scripts/merge_accent_duplicates.py            # plan only
  uv run python scripts/merge_accent_duplicates.py --apply    # execute
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

# (entity, item) link tables: re-point loser -> target, OR IGNORE on the unique
# edge, then delete any loser rows the IGNORE left behind.
LINK_TABLES = (
    "identities",
    "entity_promotions",
    "report_authorships",
    "blog_post_authors",
    "talk_speakers",
    "episode_people",
    "move_leads",  # entity_id is a plain column here (dedup key is source+person+to_org)
)


def _merge_contributor_signals(conn, target: int, loser: int) -> None:
    """Combine loser's signal row into target's. entity_id is the PRIMARY KEY —
    exactly ONE row per entity, lab_key is a plain attribute — so this is a
    row-into-row merge, not a per-lab merge. If target has no row, re-point;
    else add counts, keep the lab_key with more works, union sources, coalesce
    github, take max year/repos, then delete the loser row."""
    lr = conn.execute("SELECT * FROM contributor_signals WHERE entity_id=?", (loser,)).fetchone()
    if lr is None:
        return
    row = dict(lr)
    tr = conn.execute("SELECT * FROM contributor_signals WHERE entity_id=?", (target,)).fetchone()
    if tr is None:
        conn.execute(
            "UPDATE contributor_signals SET entity_id=? WHERE entity_id=?", (target, loser)
        )
        return
    e = dict(tr)
    srcs = ",".join(sorted((set((e.get("sources") or "").split(",")) |
                            set((row.get("sources") or "").split(","))) - {""}))
    # the lab_key with the most works wins as the primary association
    lab = e["lab_key"] if (e["n_lab_works"] or 0) >= (row["n_lab_works"] or 0) else row["lab_key"]
    conn.execute(
        """UPDATE contributor_signals SET
             lab_key=?, n_lab_works=?, n_reports=?, position_credit=?, alphabetical_n=?,
             latest_year=?, github_login=COALESCE(github_login, ?),
             n_repos_owned=MAX(COALESCE(n_repos_owned,0), ?), sources=?
           WHERE entity_id=?""",
        (
            lab,
            (e["n_lab_works"] or 0) + (row["n_lab_works"] or 0),
            (e["n_reports"] or 0) + (row["n_reports"] or 0),
            (e["position_credit"] or 0) + (row["position_credit"] or 0),
            (e["alphabetical_n"] or 0) + (row["alphabetical_n"] or 0),
            max(e["latest_year"] or 0, row["latest_year"] or 0) or None,
            row["github_login"],
            row["n_repos_owned"] or 0,
            srcs,
            target,
        ),
    )
    conn.execute("DELETE FROM contributor_signals WHERE entity_id=?", (loser,))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    conn = connect()

    rows = conn.execute("SELECT id, canonical_name FROM entities WHERE kind='person'").fetchall()
    groups: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for r in rows:
        groups[normalize_person(r["canonical_name"])].append((r["id"], r["canonical_name"]))

    dupes = {k: v for k, v in groups.items() if len(v) > 1}
    stale_single = [
        (v[0][0], v[0][1], k) for k, v in groups.items()
        if len(v) == 1 and v[0][1] != k
    ]
    print(f"accent-split duplicate groups: {len(dupes)}")
    print(f"non-duplicate rows needing a re-fold: {len(stale_single)}")
    if not args.apply:
        for k, v in list(dupes.items())[:8]:
            print(f"  MERGE {k!r} <- {[c for _, c in v]}")
        print("\n(dry run — pass --apply to execute)")
        return

    merged = 0
    for k, members in dupes.items():
        # target: the entity already holding the folded key, else lowest id
        target = next((eid for eid, cn in members if cn == k), min(eid for eid, _ in members))
        conn.execute("UPDATE entities SET canonical_name=? WHERE id=?", (k, target))
        for loser, _ in members:
            if loser == target:
                continue
            _merge_contributor_signals(conn, target, loser)
            for t in LINK_TABLES:
                conn.execute(f"UPDATE OR IGNORE {t} SET entity_id=? WHERE entity_id=?",
                             (target, loser))
                conn.execute(f"DELETE FROM {t} WHERE entity_id=?", (loser,))
            conn.execute("DELETE FROM entities WHERE id=?", (loser,))
            merged += 1
    for eid, _old, k in stale_single:
        conn.execute("UPDATE entities SET canonical_name=? WHERE id=?", (k, eid))
    conn.commit()
    print(f"\nmerged {merged} loser entities into {len(dupes)} canonical rows; "
          f"re-folded {len(stale_single)} singletons. committed.")


if __name__ == "__main__":
    main()
