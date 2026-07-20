"""Export dashboard snapshots as JSON (the dashboard is a pure read-only view).

  register_gold.yaml + config/registry.yaml -> dashboard/public/data/gold.json   (curation view)
  contributor_signals + gold roles           -> dashboard/public/data/ranked.json (scoring view)

The ranked snapshot is derived from the live register DB (populate it via
scripts/register_eval_live.py). Local + free — no OpenAlex/PDL/LLM calls here.
Re-run after refreshing the gold or the register.

Usage: uv run python scripts/export_dashboard_data.py
"""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime
from pathlib import Path

import yaml

from frontier_intel.registry import discover, scoring
from frontier_intel.registry.resolution import normalize_person
from frontier_intel.storage import connect

GOLD = Path("eval/labels/register_gold.yaml")
REGISTRY = Path("config/registry.yaml")
OUT_DIR = Path("dashboard/public/data")
TOP_N = 60


def _with_verified(row: dict) -> dict:
    """Surface the gold's human-verified marker under the field the dashboard reads.
    Curation entries record `date_manually_verified: <ISO>`; the UI's Verified
    badge/KPI reads `manually_verified` (Verified = bool | date-string), so mirror
    the date across when present without mutating the source row."""
    d = row.get("date_manually_verified")
    if d and not row.get("manually_verified"):
        return {**row, "manually_verified": d}
    return row


def export_gold(g: dict, reg: dict) -> None:
    # labs + bit_capital now live in the registry config; answer-keys in the gold
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pre_registered_at": g.get("pre_registered_at"),
        "labs": reg.get("labs", []),
        "bit_capital": reg.get("bit_capital"),
        "rosters": g.get("rosters", []),
        "held_out_people": [
            _with_verified(p) for p in g.get("held_out_people", []) if p.get("name")
        ],
        "er_pairs": [_with_verified(p) for p in g.get("er_pairs", [])],
        "known_moves": [_with_verified(m) for m in g.get("known_moves", []) if m.get("person")],
    }
    out = OUT_DIR / "gold.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    counts = {k: len(v) for k, v in payload.items() if isinstance(v, list)}
    print(f"wrote {out}  {counts}")


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def _auc(sigs, roles, **rank_kwargs) -> float:
    ranked = scoring.rank(sigs, **rank_kwargs)
    auc, _lead, _low = scoring.role_separation_auc({z.name: z.score for z in ranked}, roles)
    return round(auc, 3)


def export_ranked(g: dict) -> None:
    conn = connect()
    sigs = discover.load_contributor_signals(conn)
    if not sigs:
        print("no contributor_signals — skipping ranked.json (run register_eval_live.py first)")
        return

    meta = {
        r["name"]: (r["lab_key"], r["sources"])
        for r in conn.execute(
            "SELECT e.canonical_name AS name, s.lab_key, s.sources "
            "FROM contributor_signals s JOIN entities e ON e.id = s.entity_id"
        )
    }
    ranked = scoring.rank(sigs)  # default transform (log) + position model (u_last_heavy)
    people = [
        {
            "rank": i + 1,
            "name": z.name,
            "lab": meta.get(z.name, (None, ""))[0],
            "score": z.score,
            "sources": [s for s in (meta.get(z.name, (None, ""))[1] or "").split(",") if s],
            "breakdown": z.breakdown,
        }
        for i, z in enumerate(ranked[:TOP_N])
    ]

    roles = {
        normalize_person(p["name"]): p["role"]
        for p in g.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }
    headline_auc, n_lead, n_low = scoring.role_separation_auc(
        {z.name: z.score for z in ranked}, roles
    )

    transform_sweep = [
        {"name": t, "auc": _auc(sigs, roles, transform=t)} for t in ("linear", "log", "percentile")
    ]

    authorships = discover.load_report_authorships(conn)
    position_sweep = []
    for mname, fn in scoring.POSITION_MODELS.items():
        rescored = [
            dataclasses.replace(
                s,
                position_credit=sum(
                    fn(pos, n) for (pos, n, alpha) in authorships.get(s.name, []) if not alpha
                ),
            )
            for s in sigs
        ]
        position_sweep.append({"name": mname, "auc": _auc(rescored, roles, transform="log")})

    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_people": len(sigs),
        "headline_auc": round(headline_auc, 3),
        "n_lead": n_lead,
        "n_low": n_low,
        "default_transform": scoring.DEFAULT_TRANSFORM,
        "default_position_model": scoring.DEFAULT_POSITION_MODEL,
        "weights": scoring.WEIGHTS,
        "people": people,
        "transform_sweep": transform_sweep,
        "position_sweep": position_sweep,
    }
    out = OUT_DIR / "ranked.json"
    # allow_nan=False: an all-empty gold would make AUC NaN, which json.dumps would
    # otherwise emit as the invalid token `NaN` and break the dashboard import —
    # fail loudly at export time instead.
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print(
        f"wrote {out}  people={len(people)} auc={payload['headline_auc']} "
        f"transforms={len(transform_sweep)} position_models={len(position_sweep)}"
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    g = _load(GOLD)
    reg = _load(REGISTRY)
    export_gold(g, reg)
    export_ranked(g)


if __name__ == "__main__":
    main()
