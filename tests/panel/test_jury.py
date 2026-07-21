"""Jury: three jurors persist one verdict each, A/B presentation order is
decoded back to a CANONICAL choice (A = entity_a), and re-runs are idempotent."""

from __future__ import annotations

from frontier_intel.llm.client import LLMCaller
from frontier_intel.panel import jury
from frontier_intel.panel.sample import persist_pairs, sample_pairs

from .conftest import verdict_completion


def _seed_one_pair(conn):
    pairs = [p for p in sample_pairs(conn, n=10, seed=1)
             if {p.a.entity_id, p.b.entity_id} == {1, 2}]
    persist_pairs(conn, pairs, seed=1)
    return pairs[0]


def test_three_jurors_persist_canonical_choices(conn):
    _seed_one_pair(conn)
    # every juror says "A" = whichever researcher was shown FIRST matters more
    caller = LLMCaller(conn, verdict_completion("A"))
    tally = jury.judge_pairs(conn, caller)
    assert tally["verdicts"] == 3  # claude, gemini, openai

    rows = conn.execute(
        "SELECT judge, choice, presented_a FROM panel_verdicts WHERE judge != 'human'"
    ).fetchall()
    assert {r["judge"] for r in rows} == {"claude", "gemini", "openai"}
    # decoding invariant: juror picked the shown-first entity, so the canonical
    # choice is 'A' exactly when the shown-first entity IS entity_a (id 1).
    for r in rows:
        assert (r["choice"] == "A") == (r["presented_a"] == 1)


def test_tie_passes_through(conn):
    _seed_one_pair(conn)
    caller = LLMCaller(conn, verdict_completion("tie"))
    jury.judge_pairs(conn, caller)
    choices = {r["choice"] for r in conn.execute("SELECT choice FROM panel_verdicts")}
    assert choices == {"tie"}


def test_rerun_is_idempotent(conn):
    _seed_one_pair(conn)
    caller = LLMCaller(conn, verdict_completion("A"))
    jury.judge_pairs(conn, caller)
    second = jury.judge_pairs(conn, caller)
    assert second["verdicts"] == 0 and second["skipped"] == 3
