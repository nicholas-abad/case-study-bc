"""Pure contributor-signal aggregation + alphabetical-list detection."""

from __future__ import annotations

import pytest

from frontier_intel.ingestion.openalex.client import DiscoveredAuthor
from frontier_intel.registry import discover, scoring
from frontier_intel.registry.discover import build_contributor_signals
from frontier_intel.registry.resolution import is_alphabetical
from frontier_intel.storage import connect


def test_is_alphabetical_flags_surname_sorted_big_lists():
    alpha = ["Xin Abe", "Y Boyd", "Z Chen", "A Davis", "B Evans", "C Ford", "D Gupta", "E Hill"]
    assert is_alphabetical(alpha) is True


def test_is_alphabetical_false_when_unordered():
    shuffled = ["Z Chen", "A Davis", "Xin Abe", "E Hill", "B Evans", "C Ford", "D Gupta", "Y Boyd"]
    assert is_alphabetical(shuffled) is False


def test_is_alphabetical_ignores_short_lists():
    # even a sorted 3-author list: position is still meaningful, don't flag
    assert is_alphabetical(["A Abe", "B Boyd", "C Chen"]) is False


def _author(name: str, lab_works: int) -> DiscoveredAuthor:
    return DiscoveredAuthor(openalex_id=f"A_{name}", name=name, lab_works=lab_works, total_works=0)


def test_build_signals_merges_channels_and_reads_position():
    discovered = {"openai": [_author("Ilya Sutskever", 5), _author("Jane Doe", 2)]}
    report_tuples = {
        "openai": [
            ("Ilya Sutskever", "2203.02155", 0, 3, False),  # first author
            ("Bob Smith", "2203.02155", 1, 3, False),  # middle
            ("Jane Doe", "2203.02155", 2, 3, False),  # last author
        ]
    }
    recs = build_contributor_signals(discovered, report_tuples)

    # position_credit tracks the default position model (asymmetric U) — assert
    # against scoring.position_weight so the test follows the chosen model.
    ilya = recs["ilya sutskever"]  # first of 3
    assert ilya.n_lab_works == 5 and ilya.n_reports == 1
    assert ilya.position_credit == pytest.approx(scoring.position_weight(0, 3))
    assert ilya.sources == {"openalex", "lab_report"}

    jane = recs["jane doe"]  # last of 3 — outweighs the first (senior-heavy U)
    assert jane.n_lab_works == 2
    assert jane.position_credit == pytest.approx(scoring.position_weight(2, 3))
    assert jane.position_credit > ilya.position_credit

    bob = recs["bob smith"]  # report-only, MIDDLE of 3 (the U's floor)
    assert bob.n_lab_works == 0 and bob.sources == {"lab_report"}
    assert bob.position_credit == pytest.approx(scoring.position_weight(1, 3))


def test_build_signals_uses_expected_position_credit_on_alphabetical_reports():
    from frontier_intel.registry.scoring import expected_position_credit

    report_tuples = {
        "meta_fair": [
            ("Aaa Author", "2307.09288", 0, 3, True),
            ("Bbb Author", "2307.09288", 1, 3, True),
            ("Ccc Author", "2307.09288", 2, 3, True),
        ]
    }
    recs = build_contributor_signals({}, report_tuples)
    first, mid = recs["aaa author"], recs["bbb author"]
    # alphabetical → position is uninformative, so credit the EXPECTED (mean)
    # value, NOT zero (which would lock alphabetical-lab authors out of the signal)
    # and NOT the U-shape (first != last != middle).
    assert first.n_reports == 1 and first.alphabetical_n == 1
    assert first.position_credit == expected_position_credit(3)
    # uniform: every author on the alphabetical list gets the SAME credit
    assert first.position_credit == mid.position_credit > 0.0


def test_report_authorships_persisted_and_idempotent(tmp_path):
    c = connect(tmp_path / "t.sqlite")
    tuples = [
        ("Ilya Sutskever", "2203.02155", 0, 3, False),
        ("Bob Smith", "2203.02155", 1, 3, False),
    ]
    discover.persist_report_people(c, "openai", tuples, "2026-07-15T00:00:00Z")
    rows = c.execute(
        "SELECT e.canonical_name AS name, a.position, a.n_authors, a.alphabetical "
        "FROM report_authorships a JOIN entities e ON e.id = a.entity_id ORDER BY a.position"
    ).fetchall()
    assert [(r["name"], r["position"], r["n_authors"], r["alphabetical"]) for r in rows] == [
        ("ilya sutskever", 0, 3, 0),
        ("bob smith", 1, 3, 0),
    ]
    # re-run: raw positions are retained, not duplicated
    discover.persist_report_people(c, "openai", tuples, "2026-07-15T00:00:00Z")
    assert c.execute("SELECT COUNT(*) n FROM report_authorships").fetchone()["n"] == 2
