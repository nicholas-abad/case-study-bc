"""Wikidata employment parsing -> dated lab moves + pipeline write."""

from __future__ import annotations

from frontier_intel.ingestion.wikidata.parse import (
    Employment,
    detect_moves,
    employments_from_entity,
)
from frontier_intel.ingestion.wikidata.pipeline import ingest
from frontier_intel.registry.leads import load_leads
from frontier_intel.storage import connect


def _p108(emp_qid, start=None, end=None):
    claim = {"mainsnak": {"datavalue": {"value": {"id": emp_qid}}}}
    q = {}
    if start:
        q["P580"] = [{"datavalue": {"value": {"time": f"+{start}-01T00:00:00Z"}}}]
    if end:
        q["P582"] = [{"datavalue": {"value": {"time": f"+{end}-01T00:00:00Z"}}}]
    if q:
        claim["qualifiers"] = q
    return claim


def _entity(qid, claims):
    return {"entities": {qid: {"claims": {"P108": claims}}}}


def test_employments_map_known_labs_and_drop_untracked():
    ent = _entity(
        "Q1",
        [
            _p108("Q21708200", "2019-03", "2024-05"),  # OpenAI
            _p108("Q116758847", "2024-06"),  # Anthropic
            _p108("Q999999", "2010-01", "2015-01"),  # untracked org -> dropped
        ],
    )
    emps = employments_from_entity(ent, "Q1")
    assert [e.lab_key for e in emps] == ["openai", "anthropic"]
    assert emps[0].start == "2019-03" and emps[0].end == "2024-05"


def test_detect_dated_lab_to_lab_move():
    emps = [
        Employment("openai", "2019-03", "2024-05"),
        Employment("anthropic", "2024-06", None),
    ]
    moves = detect_moves(emps)
    assert len(moves) == 1
    assert (moves[0].from_lab, moves[0].to_lab, moves[0].date) == ("openai", "anthropic", "2024-06")


def test_concurrent_affiliations_are_not_a_move():
    # overlapping spans (advisor at B while still at A) -> not a transition
    emps = [Employment("openai", "2020-01", "2025-01"), Employment("anthropic", "2022-01", None)]
    assert detect_moves(emps) == []


def test_undated_spans_skipped_no_invented_sequence():
    emps = [Employment("openai", None, None), Employment("anthropic", None, None)]
    assert detect_moves(emps) == []


def test_pipeline_writes_dated_lead(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    conn.execute(
        "INSERT INTO entities (kind, canonical_name, origin, first_seen) "
        "VALUES ('person','jan leike','seed','2026-01-01')"
    )
    conn.commit()

    class FakeClient:
        def qid_for(self, name):
            return "Q1"

        def entity(self, qid):
            return _entity("Q1", [_p108("Q21708200", "2021-01", "2024-05"),
                                  _p108("Q116758847", "2024-05")])

        def close(self):
            pass

    res = ingest(conn, client=FakeClient(), names=["Jan Leike"])
    assert res.items_new == 1 and res.source == "wikidata"
    lead = load_leads(conn, status="unverified")[0]
    assert lead["person"] == "jan leike" and lead["to_org"] == "anthropic"
    assert lead["from_org"] == "openai" and lead["when_hint"] == "2024-05"
    assert lead["status"] == "unverified"
