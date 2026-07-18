"""Web-search handle resolver (④): scripted caller — offline, no network/spend."""

from __future__ import annotations

from frontier_intel.llm.client import LLMCaller
from frontier_intel.registry import accumulator
from frontier_intel.registry.handle_agent import SUBMIT_TOOL_NAME, run_handle_resolution
from frontier_intel.storage import connect

from ..moves.conftest import Scripted, response, tool_call

MODEL = "anthropic/claude-opus-4-8"
NOW = "2026-07-18T00:00:00Z"


def _person(conn, name):
    return accumulator.get_or_create_entity(conn, kind="person", name=name, origin="seed", now=NOW)


def _run(conn, name, verdict, **kw):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, verdict)])])
    )
    eid = _person(conn, name)
    return run_handle_resolution(
        conn, caller, [{"entity_id": eid, "name": name}], model=MODEL, now=NOW, **kw
    ), eid


def test_confirmed_handle_attached_as_med_tier(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    out, eid = _run(
        conn,
        "Jane Roe",
        {
            "found": True,
            "handle": "janeroe",
            "profile_url": "https://x.com/janeroe",
            "confidence": "high",
            "note": "bio says AI researcher at the lab",
        },
    )
    assert out[0].status == "attached"
    row = conn.execute(
        "SELECT value, tier, evidence_url FROM identities WHERE namespace='x'"
    ).fetchone()
    assert row["value"] == "janeroe" and row["tier"] == "med"  # model-verified < self-asserted
    assert row["evidence_url"] == "https://x.com/janeroe"


def test_handle_url_mismatch_dropped(tmp_path):
    # submitted handle disagrees with the profile URL -> not trusted, not attached
    conn = connect(tmp_path / "t.sqlite")
    out, _ = _run(
        conn,
        "Jane Roe",
        {
            "found": True,
            "handle": "janeroe",
            "profile_url": "https://x.com/someoneelse",
            "confidence": "high",
        },
    )
    assert out[0].status == "uncited"
    assert (
        conn.execute("SELECT COUNT(*) n FROM identities WHERE namespace='x'").fetchone()["n"] == 0
    )


def test_not_found_attaches_nothing(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    out, _ = _run(conn, "Ghost Person", {"found": False})
    assert out[0].status == "no_match"
    assert (
        conn.execute("SELECT COUNT(*) n FROM identities WHERE namespace='x'").fetchone()["n"] == 0
    )


def test_found_without_url_dropped(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    out, _ = _run(conn, "Jane Roe", {"found": True, "handle": "janeroe", "profile_url": None})
    assert out[0].status == "uncited"
    assert (
        conn.execute("SELECT COUNT(*) n FROM identities WHERE namespace='x'").fetchone()["n"] == 0
    )


def test_apply_false_does_not_attach(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    out, _ = _run(
        conn,
        "Jane Roe",
        {"found": True, "handle": "janeroe", "profile_url": "https://x.com/janeroe"},
        apply=False,
    )
    assert out[0].status == "attached"  # verdict computed…
    assert (
        conn.execute("SELECT COUNT(*) n FROM identities WHERE namespace='x'").fetchone()["n"] == 0
    )
