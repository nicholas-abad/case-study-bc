"""Scheduled refresh: tier routing, paid gating, one-bad-lane survival."""

from __future__ import annotations

import pytest

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.refresh import LANES, TIERS, run_refresh
from frontier_intel.storage import connect


def test_lane_registry_shape():
    names = [lane.name for lane in LANES]
    assert len(names) == len(set(names))  # unique
    assert all(lane.tier in TIERS for lane in LANES)
    # paid lanes are exactly the X lanes — money can't sneak into a free tier
    assert {lane.name for lane in LANES if lane.paid} == {"x-org", "x-people"}


def test_tier_routing_and_paid_gating(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    ran: list[str] = []

    def fake_runner(conn_, name):
        ran.append(name)
        return IngestResult(source=name, items_seen=1, items_new=0, errors=0)

    out = run_refresh(conn, tier="daily", live_x=False, runner=fake_runner)
    daily = {lane.name for lane in LANES if lane.tier == "daily"}
    assert set(ran) == {n for n in daily if n != "x-org"}  # paid lane skipped
    skipped = [res for lane, res in out if lane.name == "x-org"]
    assert skipped and "paid" in skipped[0]

    ran.clear()
    run_refresh(conn, tier="daily", live_x=True, runner=fake_runner)
    assert "x-org" in ran  # explicit opt-in spends


def test_one_bad_lane_never_kills_the_sweep(tmp_path):
    conn = connect(tmp_path / "t.sqlite")

    def flaky(conn_, name):
        if name == "hn":
            raise RuntimeError("source exploded")
        return IngestResult(source=name, items_seen=1, items_new=0, errors=0)

    out = run_refresh(conn, tier="daily", runner=flaky)
    by_name = {lane.name: res for lane, res in out}
    assert str(by_name["hn"]).startswith("FAILED")
    # the rest still ran
    assert isinstance(by_name["google-news"], IngestResult)


def test_unknown_tier_rejected(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    with pytest.raises(ValueError):
        run_refresh(conn, tier="hourly")


def test_xai_supplementary_handle_present():
    from frontier_intel.ingestion.x.org_pipeline import org_handles

    orgs = {o.handle: o.lab_key for o in org_handles()}
    assert orgs.get("grok") == "xai"  # @xai is retweets-only; @grok carries the news
    assert orgs.get("xai") == "xai"  # original stays too


def test_probe_names_unions_resolved_x_people(tmp_path):
    from frontier_intel.ingestion.hn.chatter_pipeline import probe_names
    from frontier_intel.registry.accumulator import get_or_create_entity

    conn = connect(tmp_path / "t.sqlite")
    # one contribution-ranked person, one visibility-only person (resolved X id)
    for name, with_signals in (("Paper Person", True), ("Marquee Mover", False)):
        eid = get_or_create_entity(conn, kind="person", name=name, origin="t", now="now")
        if with_signals:
            conn.execute(
                "INSERT INTO contributor_signals (entity_id, n_lab_works, sources, "
                "updated_at) VALUES (?, 5, '', 'now')",
                (eid,),
            )
        else:
            conn.execute(
                "INSERT INTO x_user_metrics (handle, entity_id, user_id, retrieved_at) "
                "VALUES ('marquee', ?, '77', 'now')",
                (eid,),
            )
    conn.commit()
    names = probe_names(conn, 60)
    assert "paper person" in names and "marquee mover" in names  # both covered