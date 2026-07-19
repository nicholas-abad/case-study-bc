"""fi alerts: the epistemic gate — refuted leads never re-enter the feed."""

from __future__ import annotations

from typer.testing import CliRunner

from frontier_intel import cli
from frontier_intel.storage import connect


def test_alerts_never_resurface_rejected_leads(tmp_path, monkeypatch):
    conn = connect(tmp_path / "t.sqlite")

    def _lead(person, to_org, status, source="x_person", attention=None):
        conn.execute(
            "INSERT INTO move_leads (source, person, to_org, status, attention, "
            "first_seen, last_seen) VALUES (?,?,?,?,?, '2026-07-19T00:00:00Z', 'now')",
            (source, person, to_org, status, attention),
        )

    _lead("real mover", "anthropic", "confirmed")
    _lead("self announcer", "new_venture", "unverified")  # x_person -> alerts
    _lead("debunked person", "openai", "rejected", attention=999)  # REFUTED -> must not
    conn.commit()
    monkeypatch.setattr(cli, "connect", lambda: conn)

    result = CliRunner().invoke(cli.app, ["alerts", "--since", "2026-07-18"])
    assert result.exit_code == 0
    assert "real mover" in result.output  # confirmed alerts
    assert "self announcer" in result.output  # rumor tier alerts
    assert "debunked person" not in result.output  # verification-refuted stays dead