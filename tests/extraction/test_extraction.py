"""Insight extraction: the quote-grounding hallucination gate + persistence."""

from __future__ import annotations

from frontier_intel.extraction.agent import ContentItem, _grounded, extract_one, run_extraction
from frontier_intel.llm.client import LLMCaller
from frontier_intel.storage import connect

from ..moves.conftest import Scripted, response, tool_call

MODEL = "anthropic/claude-opus-4-8"
NOW = "2026-07-18T00:00:00Z"

SOURCE = (
    "DeepSeek-R1 is trained via large-scale reinforcement learning without SFT as a "
    "preliminary step. It achieves 79.8% pass@1 on AIME 2024, comparable to OpenAI-o1. "
    "The models are released under the MIT license."
)
ITEM = ContentItem(
    "deepseek", "model_card", "https://huggingface.co/deepseek-ai/DeepSeek-R1", SOURCE
)


def _batch(*insights):
    return {"insights": list(insights)}


def _caller(conn, payload, n=1):
    # n scripted responses (idempotency tests re-run extraction -> n calls)
    return LLMCaller(
        conn,
        Scripted(
            [response(tool_calls=[tool_call("c1", "submit_insights", payload)]) for _ in range(n)]
        ),
    )


def test_grounded_gate():
    src = "".join(c for c in SOURCE.lower())
    from frontier_intel.extraction.agent import _fold

    folded = _fold(SOURCE)
    assert _grounded("79.8% pass@1 on AIME 2024", folded)  # real span
    assert not _grounded("trained on 100 trillion tokens", folded)  # invented
    assert not _grounded("MIT", folded)  # too short (< 12 chars) — rejected
    assert src  # sanity


def test_extract_keeps_grounded_drops_hallucinated(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    caller = _caller(
        conn,
        _batch(
            {
                "summary": "RL-trained without an SFT preliminary step",
                "kind": "architecture",
                "quote": "trained via large-scale reinforcement learning without SFT",
                "confidence": "high",
            },
            {
                "summary": "79.8% on AIME 2024",
                "kind": "benchmark",
                "quote": "79.8% pass@1 on AIME 2024",
                "confidence": "high",
            },
            {
                "summary": "Trained on 100T tokens",
                "kind": "capability",  # HALLUCINATION
                "quote": "trained on 100 trillion tokens",
                "confidence": "high",
            },
        ),
    )
    out = extract_one(caller, ITEM, MODEL)
    assert out.status == "ok"
    assert len(out.kept) == 2 and out.dropped_unfaithful == 1  # invented claim dropped
    kinds = {k.kind for k in out.kept}
    assert kinds == {"architecture", "benchmark"}


def test_empty_batch_is_fine(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    out = extract_one(_caller(conn, _batch()), ITEM, MODEL)
    assert out.status == "ok" and out.kept == [] and out.dropped_unfaithful == 0


def test_run_extraction_persists_attributed_cited(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    caller = _caller(
        conn,
        _batch(
            {
                "summary": "79.8% on AIME 2024",
                "kind": "benchmark",
                "quote": "79.8% pass@1 on AIME 2024",
                "confidence": "high",
            },
        ),
        n=2,
    )  # two runs for the idempotency check below
    run_extraction(conn, caller, [ITEM], model=MODEL, now=NOW)
    row = conn.execute(
        "SELECT lab_key, source_type, source_url, kind, quote FROM insights"
    ).fetchone()
    assert row["lab_key"] == "deepseek"  # attribution from provenance, not the model
    assert row["source_url"].endswith("DeepSeek-R1")  # cited to the source
    assert row["kind"] == "benchmark" and "79.8" in row["quote"]
    # idempotent
    run_extraction(conn, caller, [ITEM], model=MODEL, now=NOW)
    assert conn.execute("SELECT COUNT(*) n FROM insights").fetchone()["n"] == 1
