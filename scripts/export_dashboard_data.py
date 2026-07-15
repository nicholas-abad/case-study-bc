"""Export register-gold data as JSON for the dashboard (single source of truth
stays the YAML; the dashboard is a pure read-only view).

register_gold.yaml -> dashboard/public/data/gold.json

Re-run after editing the gold to refresh the dashboard snapshot.
Usage: uv run python scripts/export_dashboard_data.py
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import yaml

GOLD = Path("eval/labels/register_gold.yaml")
OUT = Path("dashboard/public/data/gold.json")


def main() -> None:
    g = yaml.safe_load(GOLD.read_text())
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pre_registered_at": g.get("pre_registered_at"),
        "labs": g.get("labs", []),
        "rosters": g.get("rosters", []),
        "held_out_people": [p for p in g.get("held_out_people", []) if p.get("name")],
        "er_pairs": g.get("er_pairs", []),
        "known_moves": [m for m in g.get("known_moves", []) if m.get("person")],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    counts = {k: len(v) for k, v in payload.items() if isinstance(v, list)}
    print(f"wrote {OUT}  {counts}")


if __name__ == "__main__":
    main()
