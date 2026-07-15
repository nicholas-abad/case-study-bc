"""Pure contributor-signal aggregation + alphabetical-list detection."""

from __future__ import annotations

from frontier_intel.ingestion.openalex.client import DiscoveredAuthor
from frontier_intel.registry.discover import build_contributor_signals
from frontier_intel.registry.resolution import is_alphabetical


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

    ilya = recs["ilya sutskever"]
    assert ilya.n_lab_works == 5 and ilya.n_reports == 1
    assert ilya.first_author_n == 1 and ilya.last_author_n == 0
    assert ilya.sources == {"openalex", "lab_report"}

    jane = recs["jane doe"]
    assert jane.n_lab_works == 2 and jane.last_author_n == 1 and jane.first_author_n == 0

    bob = recs["bob smith"]  # report-only, middle author
    assert bob.n_lab_works == 0 and bob.first_author_n == 0 and bob.sources == {"lab_report"}


def test_build_signals_voids_position_on_alphabetical_reports():
    report_tuples = {
        "meta_fair": [
            ("Aaa Author", "2307.09288", 0, 3, True),
            ("Bbb Author", "2307.09288", 1, 3, True),
            ("Ccc Author", "2307.09288", 2, 3, True),
        ]
    }
    recs = build_contributor_signals({}, report_tuples)
    first = recs["aaa author"]
    # alphabetical → counted as a report, but NO first/last-author credit
    assert first.n_reports == 1 and first.alphabetical_n == 1
    assert first.first_author_n == 0 and first.last_author_n == 0
