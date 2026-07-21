"""Recent-materiality gold hygiene: parses, tiered lanes well-formed, and the
freeze discipline (no unresolved verify flags once frozen_at is set)."""

from __future__ import annotations

from pathlib import Path

import yaml

FILE = Path("eval/labels/recent_materiality_gold.yaml")


def _load():
    return yaml.safe_load(FILE.read_text())


def _all_items(g):
    return list(g["primary_lanes"]) + list(g["secondary_lanes"])


def test_parses_and_tiered_lanes_well_formed():
    g = _load()
    assert g["version"] == 1 and g["pre_registered_at"]
    # primary = the scored standalone-insight lanes; secondary = papers (corroboration)
    prim_lanes = {i["lane"] for i in g["primary_lanes"]}
    sec_lanes = {i["lane"] for i in g["secondary_lanes"]}
    assert prim_lanes == {"x_post", "blog"}, prim_lanes
    assert sec_lanes == {"paper_abstract"}, sec_lanes

    items = _all_items(g)
    assert len(items) >= 25
    for i in items:
        assert i["url"].startswith("http")
        assert isinstance(i["investment"], bool) and isinstance(i["ai_team"], bool)
        assert i["confidence"] in ("high", "med", "low")
    assert len({i["url"] for i in items}) == len(items)  # no duplicate items


def test_freeze_discipline():
    g = _load()
    items = _all_items(g)
    unresolved = [i["url"] for i in items if i.get("verify")]
    if g.get("frozen_at"):
        assert not unresolved, f"frozen but unverified: {unresolved[:3]}"
        for i in items:
            assert i.get("date_verified"), i["url"]
    else:
        assert unresolved, "no verify flags left — set frozen_at + verification dates"
