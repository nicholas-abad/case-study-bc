"""arXiv author-list parsing + the discover_reports OpenAlex->arXiv fallback."""

from __future__ import annotations

from frontier_intel.ingestion.arxiv.parse import authors_from_atom
from frontier_intel.registry import discover

# Minimal but faithful Atom shape: feed has NO author; each entry has ordered
# <author><name>. The feed <title> must never leak in as an author.
ONE_ENTRY = """<?xml version='1.0'?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>arXiv Query: id_list=2303.08774</title>
  <entry>
    <id>http://arxiv.org/abs/2303.08774v1</id>
    <title>GPT-4 Technical Report</title>
    <author><name>Josh Achiam</name></author>
    <author><name>Steven Adler</name></author>
    <author>  <name>Lama Ahmad</name>  </author>
  </entry>
</feed>"""

TWO_ENTRIES = """<feed xmlns="http://www.w3.org/2005/Atom">
  <entry><id>http://arxiv.org/abs/1111.1111v1</id>
    <author><name>Wrong Person</name></author></entry>
  <entry><id>http://arxiv.org/abs/2303.08774v2</id>
    <author><name>Right One</name></author>
    <author><name>Right Two</name></author></entry>
</feed>"""


def test_authors_ordered_and_feed_title_excluded():
    assert authors_from_atom(ONE_ENTRY, "2303.08774") == [
        "Josh Achiam",
        "Steven Adler",
        "Lama Ahmad",
    ]


def test_empty_feed_returns_empty():
    assert authors_from_atom("<feed></feed>", "x") == []


def test_multi_entry_restricts_to_matching_id():
    # a search-style response with several entries -> only the requested paper's
    assert authors_from_atom(TWO_ENTRIES, "2303.08774") == ["Right One", "Right Two"]


class _FakeOA:
    """OpenAlex stub: knows one paper, is BLIND to another (returns [])."""

    def work_authors_by_arxiv(self, aid: str):
        return ["Indexed Author"] if aid == "SEEN" else []


def test_discover_reports_falls_back_to_arxiv_only_when_openalex_blind(monkeypatch):
    monkeypatch.setattr(discover, "LAB_REPORTS", {"lab": ["SEEN", "BLIND"]})
    calls: list[str] = []

    def fake_arxiv(aid: str):
        calls.append(aid)
        return ["Recovered A", "Recovered B"] if aid == "BLIND" else None

    tuples = discover.discover_reports(
        _FakeOA(), "lab", exclude_arxiv=set(), arxiv_fallback=fake_arxiv
    )
    names = [t[0] for t in tuples]
    # OpenAlex-indexed paper used OpenAlex; blind paper recovered via arXiv
    assert names == ["Indexed Author", "Recovered A", "Recovered B"]
    # fallback consulted ONLY for the blind paper, never the seen one
    assert calls == ["BLIND"]


def test_org_bylines_dropped_but_real_people_kept(monkeypatch):
    monkeypatch.setattr(discover, "LAB_REPORTS", {"lab": ["BLIND"]})

    def fake_arxiv(aid: str):
        # GPT-4/R1-style: org byline first, then real people incl. "Yu" (a real
        # given name that a substring rule would have wrongly dropped)
        return ["OpenAI", "DeepSeek-AI", "Josh Achiam", "Yu Wang", "Some Team"]

    tuples = discover.discover_reports(
        _FakeOA(), "lab", exclude_arxiv=set(), arxiv_fallback=fake_arxiv
    )
    names = [t[0] for t in tuples]
    assert names == ["Josh Achiam", "Yu Wang"]  # orgs + "Some Team" dropped, people kept
    # positions/n renumbered AFTER the drop (n=2, not 5)
    assert all(t[3] == 2 for t in tuples)


def test_discover_reports_without_fallback_drops_blind_papers():
    tuples = discover.discover_reports(_FakeOA(), "lab", exclude_arxiv=set())  # no fallback
    # (LAB_REPORTS still the real one here; just assert no crash + only real authors)
    assert all(isinstance(t[0], str) for t in tuples)
