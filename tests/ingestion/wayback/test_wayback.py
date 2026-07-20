"""Wayback team-page parsing + xAI roster persistence into the register."""

from __future__ import annotations

from frontier_intel.ingestion.wayback.parse import parse_team_members
from frontier_intel.ingestion.wayback.pipeline import ingest, xai_member_names
from frontier_intel.storage import connect

# Faithful slice of the 2023 x.ai/about markup: team-member anchors, name in
# <img alt>, X handle in the href.
ABOUT_HTML = """
<div class=team>
  <div class=col><a class=team-member href=https://x.com/elonmusk target=_blank>
    <img alt="Elon Musk" class=img src=https://x.ai/elon.webp> Elon Musk </a></div>
  <div class=col><a class=team-member href=https://x.com/ibab_ml target=_blank>
    <img alt="Igor Babuschkin" class=img src=https://x.ai/ibab.webp> Igor Babuschkin </a></div>
  <div class=col><a class="team-member" href=https://x.com/jimmybajimmyba target=_blank>
    <img alt="Jimmy Ba" class=img src=https://x.ai/ba.webp> Jimmy Ba </a></div>
</div>
"""


def test_parse_extracts_name_and_handle():
    members = parse_team_members(ABOUT_HTML)
    assert [m.name for m in members] == ["Elon Musk", "Igor Babuschkin", "Jimmy Ba"]
    assert members[1].x_handle == "ibab_ml"  # from the page's own link, not scraped


class _FakeClient:
    def cdx(self, url, *, from_ts=None, to_ts=None, limit=20):
        return [("20231106040127", "https://x.ai/about")]

    def snapshot(self, ts, url):
        return ABOUT_HTML

    def close(self):
        pass


def test_pipeline_populates_xai_register(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=_FakeClient())
    assert res.source == "wayback" and res.items_new == 3

    # xAI now has register members where it had none
    names = xai_member_names(conn)
    assert set(names) == {"elon musk", "igor babuschkin", "jimmy ba"}
    # they carry an xai contributor_signals row (ranking + rediscovery)
    labs = {
        r["lab_key"]
        for r in conn.execute("SELECT lab_key FROM contributor_signals")
    }
    assert labs == {"xai"}
    # the X handle from xAI's own page is stored as an identity
    handles = [
        r["value"]
        for r in conn.execute("SELECT value FROM identities WHERE namespace='x'")
    ]
    assert "ibab_ml" in handles
    # idempotent
    ingest(conn, client=_FakeClient())
    assert len(xai_member_names(conn)) == 3


def test_no_snapshot_is_an_error_not_a_crash(tmp_path):
    conn = connect(tmp_path / "t.sqlite")

    class Empty:
        def cdx(self, *a, **k):
            return []

        def close(self):
            pass

    res = ingest(conn, client=Empty())
    assert res.items_new == 0 and res.errors == 1
