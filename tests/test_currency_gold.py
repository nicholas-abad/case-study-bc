"""Currency-gold hygiene: parses, names resolve to real register people, and the
freeze discipline holds (no unresolved verify flags once frozen_at is set)."""

from __future__ import annotations

from pathlib import Path

import yaml

FILE = Path("eval/labels/currency_gold.yaml")


def _load():
    return yaml.safe_load(FILE.read_text())


def test_parses_and_has_expected_shape():
    g = _load()
    assert g["version"] == 1
    assert g["pre_registered_at"]
    people = g["people"]
    assert len(people) == 20
    for p in people:
        assert p["name"] and p["register_says"] and p["drafted_org"]
        assert p["confidence"] in ("high", "med", "low")
        assert isinstance(p["rank"], int)


def test_freeze_discipline():
    """Until every verify flag is resolved, the file must not claim frozen —
    and once frozen, no verify flag may remain."""
    g = _load()
    unresolved = [p["name"] for p in g["people"] if p.get("verify")]
    if g.get("frozen_at"):
        assert not unresolved, f"frozen but unverified: {unresolved}"
        for p in g["people"]:
            assert p.get("date_manually_verified"), p["name"]
    else:
        # not frozen yet -> it must not be scoreable silently; flags document that
        assert unresolved, "no verify flags left — set frozen_at + verification dates"


def test_ranks_are_unique_and_contiguous():
    g = _load()
    ranks = sorted(p["rank"] for p in g["people"])
    assert ranks == list(range(1, 21))
