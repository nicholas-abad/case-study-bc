"""The shared confusion math (registry/materiality_gold.confusion) — the single
source of truth for the headline precision/recall validation numbers, used by
both the CLI scorer and the dashboard export. A table-driven pin so a refactor
can't silently change the numbers."""

from __future__ import annotations

import math

from frontier_intel.registry.materiality_gold import confusion


def _item(url: str, investment: bool, ai_team: bool) -> dict:
    return {"url": url, "investment": investment, "ai_team": ai_team}


def test_confusion_counts_and_rates():
    items = [
        _item("a", True, False),   # material, surfaced   -> tp
        _item("b", False, True),   # material, surfaced   -> tp
        _item("c", True, True),    # material, NOT surfaced -> fn
        _item("d", False, False),  # noise, surfaced      -> fp
        _item("e", False, False),  # noise, NOT surfaced  -> tn
        _item("f", False, False),  # noise, NOT surfaced  -> tn
    ]
    kept = {"a", "b", "d"}
    c = confusion(items, kept)
    assert (c["tp"], c["fp"], c["fn"], c["tn"]) == (2, 1, 1, 2)
    assert c["n"] == 6
    assert c["precision"] == 2 / 3  # tp/(tp+fp)
    assert c["recall"] == 2 / 3  # tp/(tp+fn)
    assert c["noise_rejection"] == 2 / 3  # tn/(tn+fp)


def test_confusion_material_is_or_of_personas():
    # a row material to EITHER persona counts as material
    c = confusion([_item("x", False, True)], {"x"})
    assert c["tp"] == 1 and c["fp"] == 0


def test_confusion_nan_when_denominator_zero():
    # no surfaced items -> precision undefined (NaN, which the export maps to null)
    c = confusion([_item("x", True, False)], set())
    assert math.isnan(c["precision"])  # tp+fp == 0
    assert c["recall"] == 0.0  # tp/(tp+fn) = 0/1
    assert c["fn"] == 1
