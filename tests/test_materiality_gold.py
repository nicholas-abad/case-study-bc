"""Recent-materiality gold hygiene: parses, labels well-formed, freeze
discipline (no unresolved verify flags once frozen_at is set)."""

from __future__ import annotations

from pathlib import Path

import yaml

FILE = Path("eval/labels/recent_materiality_gold.yaml")


def _load():
    return yaml.safe_load(FILE.read_text())


def test_parses_and_labels_well_formed():
    g = _load()
    assert g["version"] == 1 and g["pre_registered_at"]
    items = g["items"]
    assert len(items) >= 25
    lanes = set()
    for i in items:
        assert i["lane"] in ("x_post", "paper_abstract", "blog")
        assert i["url"].startswith("http")
        assert isinstance(i["investment"], bool) and isinstance(i["ai_team"], bool)
        assert i["confidence"] in ("high", "med", "low")
        lanes.add(i["lane"])
    assert lanes == {"x_post", "paper_abstract", "blog"}  # all three lanes sampled
    assert len({i["url"] for i in items}) == len(items)  # no duplicate items


def test_freeze_discipline():
    g = _load()
    unresolved = [i["url"] for i in g["items"] if i.get("verify")]
    if g.get("frozen_at"):
        assert not unresolved, f"frozen but unverified: {unresolved[:3]}"
        for i in g["items"]:
            assert i.get("date_manually_verified"), i["url"]
    else:
        assert unresolved, "no verify flags left — set frozen_at + verification dates"
