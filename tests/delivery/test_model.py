"""delivery.model: the movement-vs-signal distinction and take lookup."""

from __future__ import annotations

from frontier_intel.delivery.model import Movement, PersonaTake


def _movement(paper_ids: tuple[str, ...]) -> Movement:
    return Movement(
        cluster_key="k",
        name="n",
        summary="s",
        paper_ids=paper_ids,
        titles={},
        claims=(),
        implications=(),
        takes={"investment": PersonaTake("investment", 3, "thesis-relevant", "r")},
    )


def test_kind_movement_vs_signal():
    assert _movement(("a", "b")).kind == "movement"
    assert _movement(("a",)).kind == "signal"


def test_take_lookup():
    m = _movement(("a",))
    assert m.take("investment").score == 3
    assert m.take("ai_team") is None
