"""Personal-site X-handle resolution (② strategy): fetch own site -> attach handle."""

from __future__ import annotations

from frontier_intel.registry import accumulator
from frontier_intel.registry.handle_resolver import people_with_sites, resolve_from_sites
from frontier_intel.storage import connect

NOW = "2026-07-18T00:00:00Z"


def _person(conn, name, *, website=None, x=None):
    eid = accumulator.get_or_create_entity(conn, kind="person", name=name, origin="seed", now=NOW)
    if website:
        accumulator.add_identity(conn, eid, namespace="website", value=website,
                                 tier="strong", evidence_url=None, now=NOW)
    if x:
        accumulator.add_identity(conn, eid, namespace="x", value=x,
                                 tier="strong", evidence_url=None, now=NOW)
    return eid


def test_only_missing_x_candidates(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _person(conn, "Has Site No X", website="https://a.example")
    _person(conn, "Has Both", website="https://b.example", x="already")
    _person(conn, "No Site", x="somebody")
    cands = people_with_sites(conn)
    assert [c["name"] for c in cands] == ["has site no x"]  # skips the one that already has X


def test_resolve_attaches_self_linked_handle(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    eid = _person(conn, "Jane Roe", website="https://janeroe.example")
    pages = {"https://janeroe.example": '<a href="https://x.com/janeroe">me on X</a>'}
    n = resolve_from_sites(conn, lambda url: pages.get(url), NOW)
    assert n == 1
    row = conn.execute(
        "SELECT value, tier, evidence_url FROM identities WHERE namespace='x' AND entity_id=?",
        (eid,),
    ).fetchone()
    assert row["value"] == "janeroe" and row["tier"] == "strong"
    assert row["evidence_url"] == "https://janeroe.example"  # provenance = their own site


def test_no_x_link_or_fetch_failure_is_skipped(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _person(conn, "No Link", website="https://nolink.example")
    _person(conn, "Dead Site", website="https://dead.example")
    pages = {"https://nolink.example": "<p>no socials here</p>", "https://dead.example": None}
    assert resolve_from_sites(conn, lambda url: pages.get(url), NOW) == 0
