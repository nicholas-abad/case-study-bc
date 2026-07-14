"""Hand-built report fixtures for the pure renderer tests."""

from __future__ import annotations

import pytest

from frontier_intel.delivery.model import (
    Claim,
    Movement,
    PersonaTake,
    ReportBundle,
    ReportContext,
    TickerImplication,
)


def _take(persona: str, score: int, verdict: str) -> PersonaTake:
    return PersonaTake(persona=persona, score=score, verdict=verdict, rationale=f"{persona} why.")


@pytest.fixture
def bundle() -> ReportBundle:
    # A: multi-paper movement, material to investment (4), noise to ai_team (2).
    a = Movement(
        cluster_key="A",
        name="Efficient architectures",
        summary="Sub-quadratic models.",
        paper_ids=("2301.00001", "2301.00002"),
        titles={"2301.00001": "Mamba", "2301.00002": "RWKV"},
        claims=(
            Claim("result", "2x faster inference.", "we observe a 2x speedup", "2301.00001"),
            Claim("method", "Uses selective scan.", "a selective scan mechanism", "2301.00001"),
        ),
        implications=(
            TickerImplication(
                "efficient_architectures",
                "Efficient architectures",
                "inference-compute",
                "substitutes",
                ("NVDA", "AMD"),
                "Compresses the inference bill.",
            ),
        ),
        takes={
            "investment": _take("investment", 4, "thesis-relevant"),
            "ai_team": _take("ai_team", 2, "ignore"),
        },
    )
    # B: single-paper signal, material to ai_team (4), noise to investment (2).
    b = Movement(
        cluster_key="B",
        name="A lone preprint",
        summary="One paper.",
        paper_ids=("2302.00003",),
        titles={"2302.00003": "Solo"},
        claims=(Claim("contribution", "A new loss.", "we introduce a new loss", "2302.00003"),),
        implications=(),
        takes={
            "investment": _take("investment", 2, "watch"),
            "ai_team": _take("ai_team", 4, "adopt"),
        },
    )
    ctx = ReportContext(
        generated_at="2026-07-14T00:00:00Z",
        git_rev="abc1234",
        run_at="2026-07-13T05:55:18Z",
        channel="s2",
        materiality_version="v2",
        claims_version="v2",
        techniques_version="v1",
        total_movements=2,
    )
    return ReportBundle(context=ctx, movements=(a, b))
