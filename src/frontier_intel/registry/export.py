"""Registry export: the reviewable face of the accumulator.

Renders entities with their provenance — WHY each one is in the register —
because a registry without receipts is a guest list.
"""

from __future__ import annotations

import sqlite3

from frontier_intel.registry import discover, scoring


def render_markdown(conn: sqlite3.Connection, *, max_people: int = 60) -> str:
    lines: list[str] = ["# Registry export", ""]
    n_people = conn.execute("SELECT COUNT(*) c FROM entities WHERE kind='person'").fetchone()["c"]
    n_labs = conn.execute("SELECT COUNT(*) c FROM entities WHERE kind='lab'").fetchone()["c"]
    lines.append(
        f"{n_labs} labs · {n_people} people "
        f"(discovered from lab research output + GitHub; provenance below)."
    )
    lines.append("")

    lines.append("## Labs")
    lines.append("")
    lines.append("| lab | identities |")
    lines.append("|---|---|")
    for r in conn.execute(
        "SELECT id, canonical_name FROM entities WHERE kind='lab' ORDER BY canonical_name"
    ):
        idents = conn.execute(
            "SELECT namespace, value FROM identities WHERE entity_id = ?", (r["id"],)
        ).fetchall()
        lines.append(
            f"| {r['canonical_name']} | "
            + ", ".join(f"{i['namespace']}:{i['value']}" for i in idents)
            + " |"
        )
    lines.append("")

    # Rank by the contributor score when signals exist; else fall back to raw
    # promotion count (e.g. a seed-only DB with no discovery run yet).
    signals = discover.load_contributor_signals(conn)
    if signals:
        origin = {
            r["canonical_name"]: r["origin"]
            for r in conn.execute("SELECT canonical_name, origin FROM entities WHERE kind='person'")
        }
        lines.append(f"## People (top {max_people} by contributor score)")
        lines.append("")
        lines.append("| person | score | top signals | origin |")
        lines.append("|---|---|---|---|")
        for z in scoring.rank(signals)[:max_people]:
            top = ", ".join(
                f"{k}={v:.2f}"
                for k, v in sorted(z.breakdown.items(), key=lambda kv: -kv[1])
                if v > 0
            )
            lines.append(f"| {z.name} | {z.score:.3f} | {top} | {origin.get(z.name, '')} |")
    else:
        lines.append(f"## People (top {max_people} by promotion count)")
        lines.append("")
        lines.append("| person | origin | promotions | latest provenance |")
        lines.append("|---|---|---|---|")
        rows = conn.execute(
            """SELECT e.id, e.canonical_name, e.origin, COUNT(p.id) AS n,
                      MAX(p.detail) AS detail
               FROM entities e LEFT JOIN entity_promotions p ON p.entity_id = e.id
               WHERE e.kind = 'person'
               GROUP BY e.id ORDER BY n DESC, e.canonical_name LIMIT ?""",
            (max_people,),
        ).fetchall()
        for r in rows:
            lines.append(
                f"| {r['canonical_name']} | {r['origin']} | {r['n']} | {r['detail'] or ''} |"
            )
    lines.append("")
    lines.append(
        "_Identity resolution is exact-normalized-name only: same-name authors "
        "share an entity (documented limitation; cross-source ID linkage is the "
        "next step)._"
    )
    lines.append("")
    return "\n".join(lines)
