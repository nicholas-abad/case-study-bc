"""Registry export: the reviewable face of the accumulator.

Renders entities with their provenance — WHY each one is in the register —
because a registry without receipts is a guest list.
"""

from __future__ import annotations

import sqlite3


def render_markdown(conn: sqlite3.Connection, *, max_people: int = 60) -> str:
    lines: list[str] = ["# Registry export", ""]
    n_people = conn.execute("SELECT COUNT(*) c FROM entities WHERE kind='person'").fetchone()["c"]
    n_labs = conn.execute("SELECT COUNT(*) c FROM entities WHERE kind='lab'").fetchone()["c"]
    lines.append(
        f"{n_labs} labs (seeded) · {n_people} people "
        f"(seeded + DISCOVERED by burst detection, provenance below)."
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
        lines.append(f"| {r['canonical_name']} | {r['origin']} | {r['n']} | {r['detail'] or ''} |")
    lines.append("")
    lines.append(
        "_v1 identity resolution is exact-normalized-name only: same-name "
        "authors share an entity (documented limitation; OpenAlex-based "
        "disambiguation is a later branch)._"
    )
    lines.append("")
    return "\n".join(lines)
