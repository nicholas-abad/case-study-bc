"""dossier.tools: the read-only DB handlers return the pinned, grounded data."""

from __future__ import annotations

import json

from frontier_intel.dossier import tools

from .conftest import P1


def test_get_movement_uses_target_and_v2(ctx):
    out = json.loads(tools.get_movement(ctx))
    assert out["name"] == "Efficient architectures"
    assert {p["paper_id"] for p in out["papers"]} == {P1, "2301.00002"}
    assert out["materiality"]["investment"]["score"] == 4
    assert out["technique_families"] == ["efficient_architectures"]


def test_get_grounded_claims_excludes_ungrounded(ctx):
    out = json.loads(tools.get_grounded_claims(ctx, paper_id=P1))
    ids = {c["claim_id"] for c in out["claims"]}
    assert ids == {1, 2}  # the ungrounded id 3 is not returned


def test_get_value_chain_reading_known_and_unknown(ctx):
    ok = json.loads(tools.get_value_chain_reading(ctx, technique_key="efficient_architectures"))
    assert ok["direction"] == "substitutes" and ok["tickers"]
    bad = json.loads(tools.get_value_chain_reading(ctx, technique_key="nope"))
    assert "error" in bad and "known" in bad


def test_list_movements_flags_target(ctx):
    out = json.loads(tools.list_movements(ctx))
    target = [m for m in out["movements"] if m["is_target"]]
    assert len(target) == 1 and target[0]["cluster_key"] == "A"


def test_submit_tool_schema_is_sanitized(ctx):
    from frontier_intel.dossier.schemas import Dossier
    from frontier_intel.llm.sanitize import UNSUPPORTED_KEYS

    spec = tools.submit_tool_spec(Dossier)
    wire = json.dumps(spec)
    assert spec["function"]["name"] == "submit_dossier"
    for key in UNSUPPORTED_KEYS:
        assert f'"{key}"' not in wire
