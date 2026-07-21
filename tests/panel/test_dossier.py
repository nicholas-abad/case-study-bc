"""Dossier builder: real titles, correct lead/position logic, alphabetical
suppression, and — critically — anonymity (no name / score / fame leaks)."""

from __future__ import annotations

from frontier_intel.panel.dossier import build_dossier, render


def test_lead_of_small_report_is_marked_lead(conn):
    d = build_dossier(conn, 1)
    assert not d.thin
    assert d.n_reports == 1
    assert d.papers[0].is_lead
    assert d.papers[0].title == "Mistral 7B"
    assert d.ships_code is True


def test_alphabetical_list_suppresses_position(conn):
    d = build_dossier(conn, 2)
    p = d.papers[0]
    assert p.alphabetical and not p.is_lead
    card = render(d, "A")
    # the surname-order position (201) must NOT appear as if it were seniority
    assert "201 of 281" not in card
    assert "alphabetical" in card
    assert "GPT-4 Technical Report" in card


def test_non_alphabetical_middle_is_a_contributor(conn):
    d = build_dossier(conn, 3)
    assert not d.papers[0].is_lead
    assert "6 of 18" in render(d, "B")  # position 5 -> 1-based 6


def test_render_is_anonymized(conn):
    card = render(build_dossier(conn, 1), "A")
    assert "alice" not in card.lower()  # no name
    assert "Researcher A" in card
    # no score/fame numbers leak in
    for token in ("score", "follower", "rank"):
        assert token not in card.lower()
