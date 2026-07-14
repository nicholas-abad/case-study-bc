"""End-to-end pipeline against the REAL LLMCaller with a fake API.

Verifies the B2 ordering (split before naming/materiality), replay-based
idempotency (C2/C4: second run makes zero API calls; crash windows self-heal
from output_json), grounding decomposition, and split failure semantics
(nothing persisted, successes replay free on retry).
"""

from __future__ import annotations

import pytest

from frontier_intel.extraction import tasks
from frontier_intel.extraction.schemas import (
    AiTeamMateriality,
    ClaimExtraction,
    ClusterName,
    ClusterSplit,
    ExtractedClaim,
    InvestmentMateriality,
    SplitGroup,
    TechniqueClassification,
)
from frontier_intel.llm.client import LLMCaller
from frontier_intel.storage import connect

from ..llm.conftest import FakeCompletion, fake_response, schema_name

BIG = [f"2401.{i:05d}" for i in range(12)]  # one dense cluster (> threshold)
SMALL = ["2402.00001", "2402.00002"]
PARENT = "2026-07-12T00:00:00Z"
ABSTRACT = "We achieve a 2.8x wall-clock speedup on A100 GPUs without quality loss."


def seed_cluster(c, run_at, members):
    key = min(members)
    for pid in members:
        c.execute(
            "INSERT OR IGNORE INTO burst_clusters (run_at, cluster_key, paper_id) VALUES (?, ?, ?)",
            (run_at, key, pid),
        )


def seed_papers(c, ids):
    for pid in ids:
        c.execute(
            "INSERT OR IGNORE INTO papers (arxiv_id, title, abstract, primary_category,"
            " categories, published_at, retrieved_at)"
            " VALUES (?, ?, ?, 'cs.LG', 'cs.LG', 't', 't')",
            (pid, f"Paper {pid}", ABSTRACT),
        )
        c.execute(
            "INSERT OR IGNORE INTO bursts (paper_id, detector, channel, fire_week,"
            " fire_date, run_at) VALUES (?, 'accel', 's2', 10, 'd', 'r')",
            (pid,),
        )


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks, "CANONICAL_DIR", tmp_path / "canonical")
    monkeypatch.setattr(tasks, "EPRINT_DIR", tmp_path / "eprints")  # empty -> abstract_only
    c = connect(tmp_path / "test.sqlite")
    seed_papers(c, BIG + SMALL)
    seed_cluster(c, PARENT, BIG)
    seed_cluster(c, PARENT, SMALL)
    c.commit()
    return c


def handler(**kw):
    name = schema_name(kw)
    if name == "ClaimExtraction":
        return fake_response(
            ClaimExtraction(
                claims=[
                    ExtractedClaim(
                        claim_type="result",
                        claim_text="Big speedup.",
                        span_text="a 2.8x wall-clock speedup on A100 GPUs",
                    ),
                    ExtractedClaim(
                        claim_type="result",
                        claim_text="Fabricated.",
                        span_text="we cure all diseases with this one trick",
                    ),
                ]
            )
        )
    if name == "TechniqueClassification":
        return fake_response(
            TechniqueClassification(
                technique="test_time_compute", confidence="high", rationale="says so"
            )
        )
    if name == "ClusterSplit":
        user_text = kw["messages"][1]["content"]  # [0] is the system prompt
        ids = [
            line.split("id=")[1].split(" |")[0] for line in user_text.splitlines() if "id=" in line
        ]
        half = len(ids) // 2
        return fake_response(
            ClusterSplit(
                groups=[
                    SplitGroup(theme="fast inference", member_ids=ids[:half]),
                    SplitGroup(theme="cheap training", member_ids=ids[half:]),
                ]
            )
        )
    if name == "ClusterName":
        return fake_response(ClusterName(name="Test movement", summary="One. Two."))
    if name == "InvestmentMateriality":
        return fake_response(
            InvestmentMateriality(score=4, verdict="thesis-relevant", rationale="A. B.")
        )
    if name == "AiTeamMateriality":
        return fake_response(AiTeamMateriality(score=3, verdict="investigate", rationale="A. B."))
    raise AssertionError(f"unexpected schema {name}")


def test_full_pipeline_order_idempotency_and_grounding(conn):
    api = FakeCompletion(handler)
    result = tasks.run_pipeline(conn, LLMCaller(conn, api))

    # canonical docs degraded to abstract_only (no e-prints in tmp dir)
    assert result["canonical"]["abstract_only"] == 14
    # grounding decomposition: one grounded + one hallucinated per paper
    assert result["claims"]["grounded"] == 14 and result["claims"]["rejected"] == 14
    reasons = {
        r["reject_reason"]
        for r in conn.execute("SELECT reject_reason FROM claims WHERE grounded=0")
    }
    assert reasons == {"hallucinated"}
    # grounded offsets slice the ORIGINAL canonical text (C1)
    row = conn.execute(
        "SELECT c.paper_id, c.span_start, c.span_end, d.payload_path FROM claims c"
        " JOIN canonical_docs d ON d.paper_id = c.paper_id WHERE c.grounded=1 LIMIT 1"
    ).fetchone()
    from pathlib import Path

    original = Path(row["payload_path"]).read_text()
    assert original[row["span_start"] : row["span_end"]] == (
        "a 2.8x wall-clock speedup on A100 GPUs"
    )

    # B2 ordering: the split produced a NEW run; names/materiality attach to it
    split_run = result["split_run"]
    parent_row = conn.execute(
        "SELECT parent_run_at, method FROM cluster_runs WHERE run_at=?", (split_run,)
    ).fetchone()
    assert parent_row["method"] == "llm-split"
    clusters = {
        r["cluster_key"]
        for r in conn.execute(
            "SELECT DISTINCT cluster_key FROM burst_clusters WHERE run_at=?", (split_run,)
        )
    }
    assert len(clusters) == 3  # 12-blob split in two + small cluster copied through
    named = {
        r["cluster_key"]
        for r in conn.execute("SELECT cluster_key FROM cluster_names WHERE run_at=?", (split_run,))
    }
    assert named == clusters
    scored = conn.execute(
        "SELECT COUNT(*) c FROM cluster_materiality WHERE run_at=?", (split_run,)
    ).fetchone()["c"]
    assert scored == len(clusters) * 2  # two personas

    # C2/C4 idempotency: a second full run REPLAYS — zero new API calls
    n_calls = len(api.calls)
    result2 = tasks.run_pipeline(conn, LLMCaller(conn, api))
    assert len(api.calls) == n_calls
    assert result2["split_run"] == split_run
    assert result2["claims"]["replayed"] == 14 and result2["claims"]["papers"] == 0


def test_crash_between_ok_commit_and_output_commit_self_heals(conn):
    """C2: simulate a crash that landed after the ledger ok-commit but before
    the claims commit — the re-run must rebuild claims from output_json with
    ZERO new API calls."""
    api = FakeCompletion(handler)
    caller = LLMCaller(conn, api)
    tasks.build_canonical_docs(conn)
    tasks.extract_claims(conn, caller)
    n_calls = len(api.calls)
    conn.execute("DELETE FROM claims")  # the lost output-table write
    conn.commit()

    stats = tasks.extract_claims(conn, caller)
    assert len(api.calls) == n_calls  # replayed, not re-bought
    assert stats["replayed"] == 14
    n_claims = conn.execute("SELECT COUNT(*) c FROM claims").fetchone()["c"]
    assert n_claims == 28  # fully re-materialized


def test_invalid_partition_persists_nothing_and_is_retryable(conn):
    """C4: a failed split writes NO run marker and NO memberships; the raised
    error names the cluster. A later run with a healthy model completes."""

    def bad_handler(**kw):
        if schema_name(kw) == "ClusterSplit":
            return fake_response(
                ClusterSplit(groups=[SplitGroup(theme="wrong", member_ids=["9999.00000"])])
            )
        return handler(**kw)

    api = FakeCompletion(bad_handler)
    caller = LLMCaller(conn, api)
    tasks.build_canonical_docs(conn)
    tasks.extract_claims(conn, caller)
    tasks.classify_techniques(conn, caller)
    with pytest.raises(RuntimeError, match="invalid partition"):
        tasks.split_dense_clusters(conn, caller)

    assert conn.execute("SELECT COUNT(*) c FROM cluster_runs").fetchone()["c"] == 0
    runs = {r["run_at"] for r in conn.execute("SELECT DISTINCT run_at FROM burst_clusters")}
    assert runs == {PARENT}  # nothing persisted beyond the parent run
    rejected = conn.execute(
        "SELECT COUNT(*) c FROM llm_runs WHERE status='rejected' AND error_kind='invalid_partition'"
    ).fetchone()["c"]
    assert rejected == 1

    # retry with a healthy model: completes; the rejected call is re-paid
    good = FakeCompletion(handler)
    split_run = tasks.split_dense_clusters(conn, LLMCaller(conn, good))
    assert len(good.calls) == 1  # exactly the one failed cluster re-bought
    assert (
        conn.execute(
            "SELECT COUNT(DISTINCT cluster_key) c FROM burst_clusters WHERE run_at=?",
            (split_run,),
        ).fetchone()["c"]
        == 3
    )


def test_split_mid_abort_replays_successes_on_retry(conn):
    """C4: two oversize clusters; the first splits fine, then the process
    dies. Retry pays only for the unfinished cluster."""
    big2 = [f"2403.{i:05d}" for i in range(11)]
    seed_papers(conn, big2)
    seed_cluster(conn, PARENT, big2)
    conn.commit()

    calls = {"split": 0}

    def dying_handler(**kw):
        if schema_name(kw) == "ClusterSplit":
            calls["split"] += 1
            if calls["split"] == 2:
                raise KeyboardInterrupt  # crash mid-stage
        return handler(**kw)

    api = FakeCompletion(dying_handler)
    caller = LLMCaller(conn, api)
    tasks.build_canonical_docs(conn)
    tasks.extract_claims(conn, caller)
    tasks.classify_techniques(conn, caller)
    with pytest.raises(KeyboardInterrupt):
        tasks.split_dense_clusters(conn, caller)
    assert conn.execute("SELECT COUNT(*) c FROM cluster_runs").fetchone()["c"] == 0

    good = FakeCompletion(handler)
    split_run = tasks.split_dense_clusters(conn, LLMCaller(conn, good))
    # one replayed from the ledger, one re-bought -> exactly 1 new call
    assert sum(1 for kw in good.calls if schema_name(kw) == "ClusterSplit") == 1
    n_keys = conn.execute(
        "SELECT COUNT(DISTINCT cluster_key) c FROM burst_clusters WHERE run_at=?",
        (split_run,),
    ).fetchone()["c"]
    assert n_keys == 5  # two blobs split in two each + small cluster
