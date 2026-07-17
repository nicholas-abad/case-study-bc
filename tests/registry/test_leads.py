"""move_leads staging: dedup upsert, status preservation, register linking,
and the strip-fix for transcript CSS leakage."""

from __future__ import annotations

from frontier_intel.ingestion.podcast.extract import _strip_html
from frontier_intel.registry import accumulator
from frontier_intel.registry.leads import load_leads, record_lead, set_status
from frontier_intel.storage import connect

NOW = "2026-07-17T00:00:00Z"


def test_record_and_load(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    record_lead(conn, source="podcast", person="Jerry Tworek", to_org="Core Automation", now=NOW)
    rows = load_leads(conn)
    assert len(rows) == 1
    assert rows[0]["person"] == "jerry tworek" and rows[0]["status"] == "unverified"


def test_links_entity_when_in_register(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    eid = accumulator.get_or_create_entity(
        conn, kind="person", name="Jerry Tworek", origin="test", now=NOW
    )
    record_lead(conn, source="podcast", person="Jerry Tworek", to_org="Core Automation", now=NOW)
    assert load_leads(conn)[0]["entity_id"] == eid
    # unknown person -> lead still recorded, entity_id NULL (match-don't-create)
    record_lead(conn, source="podcast", person="Nobody Here", to_org="X", now=NOW)
    row = [r for r in load_leads(conn) if r["person"] == "nobody here"][0]
    assert row["entity_id"] is None


def test_dedup_and_status_preserved_on_conflict(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    record_lead(conn, source="conference", person="Baptiste Roziere", to_org="mistral", now=NOW)
    lead_id = load_leads(conn)[0]["id"]
    set_status(conn, lead_id, "confirmed")
    # a re-run of the same (source, person, to_org) must NOT reset the verdict
    record_lead(
        conn,
        source="conference",
        person="Baptiste Roziere",
        to_org="mistral",
        evidence_quote="fresh evidence",
        now="2026-08-01T00:00:00Z",
    )
    rows = load_leads(conn)
    assert len(rows) == 1  # deduped
    assert rows[0]["status"] == "confirmed"  # verdict preserved
    assert rows[0]["evidence_quote"] == "fresh evidence"  # evidence refreshed


def test_status_filter_and_validation(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    record_lead(conn, source="podcast", person="A B", to_org="X", now=NOW)
    record_lead(conn, source="podcast", person="C D", to_org="Y", now=NOW)
    set_status(conn, load_leads(conn, status="unverified")[0]["id"], "rejected")
    assert len(load_leads(conn, status="unverified")) == 1
    assert len(load_leads(conn, status="rejected")) == 1
    import pytest

    with pytest.raises(ValueError):
        set_status(conn, 1, "bogus")


def test_strip_html_drops_style_and_script_content():
    # smoke-found: CSS/JS leaked into windows as fake prose ("poppins sans serif")
    html = (
        "<head><style>.x{font-family:poppins sans serif}</style></head>"
        "<script>var a = 'tracking beacon'</script>"
        "<p>Dario Amodei on scaling and safety</p>"
    )
    out = _strip_html(html)
    assert "poppins" not in out and "tracking beacon" not in out
    assert "Dario Amodei on scaling" in out


def test_dedup_is_per_source_and_per_destination(tmp_path):
    # by design: source is in the key, so the SAME move seen by two lanes is two
    # leads (independent corroboration, consolidated at verification); and a
    # normalized re-mention within a lane collapses.
    conn = connect(tmp_path / "t.sqlite")
    record_lead(conn, source="conference", person="Baptiste Roziere", to_org="mistral", now=NOW)
    record_lead(conn, source="podcast", person="Baptiste Roziere", to_org="mistral", now=NOW)
    record_lead(conn, source="podcast", person="baptiste roziere", to_org="mistral", now=NOW)
    rows = load_leads(conn)
    # 2 rows: one conference + one podcast (the second podcast normalized-dedups)
    assert len(rows) == 2
    assert {r["source"] for r in rows} == {"conference", "podcast"}


def test_from_org_collapses_on_conflict_latest_wins(tmp_path):
    # documented tradeoff: from_org not in the key → a conflicting origin collapses
    # to one row, from_org refreshing to the LATEST non-null (like the evidence
    # fields); the disagreement isn't surfaced
    conn = connect(tmp_path / "t.sqlite")
    record_lead(conn, source="news", person="X Y", to_org="OpenAI", from_org="Meta", now=NOW)
    record_lead(conn, source="news", person="X Y", to_org="OpenAI", from_org="Google", now=NOW)
    rows = load_leads(conn)
    assert len(rows) == 1 and rows[0]["from_org"] == "Google"
