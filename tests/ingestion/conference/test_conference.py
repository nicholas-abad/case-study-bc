"""conference: pure JSON shaping (relevance filter, session types, lab patterns)
+ pipeline persistence (match-don't-create linking, idempotency, transitions)."""

from __future__ import annotations

from frontier_intel.ingestion.conference.parse import (
    compile_lab_patterns,
    lab_of_institution,
    session_type_of,
    shape_talks,
)
from frontier_intel.ingestion.conference.pipeline import (
    LAB_INSTITUTION_PATTERNS,
    affiliation_transitions,
    ingest,
)
from frontier_intel.registry import accumulator
from frontier_intel.storage import connect

COMPILED = compile_lab_patterns(LAB_INSTITUTION_PATTERNS)


def _paper(name, authors, eventtype="Poster", decision="Accept (poster)", vurl="/virtual/1"):
    return {
        "name": name,
        "eventtype": eventtype,
        "decision": decision,
        "virtualsite_url": vurl,
        "paper_url": "https://openreview.net/forum?id=x",
        "topic": "T",
        "starttime": "2025-07-17T16:30:00",
        "authors": [{"fullname": n, "institution": i} for n, i in authors],
    }


# --- pure shaping -----------------------------------------------------------


def test_lab_patterns_are_word_bounded():
    assert lab_of_institution("Google DeepMind", COMPILED) == "google_deepmind"
    assert lab_of_institution("Meta AI (FAIR)", COMPILED) == "meta_fair"
    assert lab_of_institution("Metabolomics Institute", COMPILED) is None  # no bare-substring hit
    assert lab_of_institution("Alibaba Group", COMPILED) == "qwen"
    assert lab_of_institution(None, COMPILED) is None


def test_session_type_decision_outranks_eventtype():
    # spotlights hide in `decision` while eventtype stays Poster (smoke finding)
    assert session_type_of("Accept (spotlight poster)", "Poster") == "spotlight"
    assert session_type_of("Accept (oral)", "Poster") == "oral"
    assert session_type_of("Accept (poster)", "Poster") == "poster"
    assert session_type_of(None, "Oral") == "oral"


def test_relevance_filter_keeps_lab_papers_and_orals_only():
    payload = {
        "results": [
            _paper("Lab paper", [("A One", "Anthropic")], vurl="/virtual/1"),
            _paper("Academia poster", [("B Two", "MIT")], vurl="/virtual/2"),
            _paper(
                "Academia oral",
                [("C Three", "Stanford University")],
                decision="Accept (oral)",
                vurl="/virtual/3",
            ),
        ]
    }
    talks = shape_talks(
        payload,
        conference="icml",
        year=2025,
        base_url="https://icml.cc",
        compiled_patterns=COMPILED,
    )
    assert [t.title for t in talks] == ["Lab paper", "Academia oral"]
    assert talks[0].url == "https://icml.cc/virtual/1"  # absolute natural key
    assert talks[0].speakers[0].affiliation == "Anthropic"
    assert talks[0].date == "2025-07-17"


# --- pipeline ---------------------------------------------------------------


class FakeClient:
    def __init__(self, by_url: dict):
        self.by_url = by_url

    def fetch_json(self, url):
        return self.by_url.get(url)


SRC_2024 = {
    "conference": "icml",
    "year": 2024,
    "base_url": "https://icml.cc",
    "url": "https://icml.cc/static/virtual/data/icml-2024-orals-posters.json",
}
SRC_2025 = {
    "conference": "icml",
    "year": 2025,
    "base_url": "https://icml.cc",
    "url": "https://icml.cc/static/virtual/data/icml-2025-orals-posters.json",
}


def test_ingest_persists_and_links_only_existing_entities(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    # pre-register ONE of the two lab authors — the other must stay unlinked
    accumulator.get_or_create_entity(
        conn, kind="person", name="Ada Known", origin="test", now="2026-01-01T00:00:00Z"
    )
    payload = {"results": [_paper("P", [("Ada Known", "OpenAI"), ("Bob New", "OpenAI")])]}
    res = ingest(conn, client=FakeClient({SRC_2025["url"]: payload}), sources=[SRC_2025])
    assert res.items_seen == 1 and res.errors == 0

    rows = conn.execute("SELECT name, entity_id FROM talk_speakers ORDER BY position").fetchall()
    assert rows[0]["entity_id"] is not None  # matched
    assert rows[1]["entity_id"] is None  # NOT minted (match-don't-create)
    n_entities = conn.execute(
        "SELECT COUNT(*) c FROM entities WHERE canonical_name='bob new'"
    ).fetchone()["c"]
    assert n_entities == 0


def test_rerun_is_idempotent_and_zero_yield_errors(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    payload = {"results": [_paper("P", [("A One", "Anthropic")])]}
    client = FakeClient({SRC_2025["url"]: payload})
    ingest(conn, client=client, sources=[SRC_2025])
    res2 = ingest(conn, client=client, sources=[SRC_2025])
    assert res2.items_new == 0
    assert conn.execute("SELECT COUNT(*) c FROM talk_speakers").fetchone()["c"] == 1
    # a venue-year returning nothing counts as an error (yield floor)
    res3 = ingest(conn, client=FakeClient({}), sources=[SRC_2024])
    assert res3.errors == 1 and res3.items_seen == 0


def test_affiliation_transitions_across_years(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    y2024 = {"results": [_paper("Old", [("Cara Move", "Anthropic")], vurl="/virtual/10")]}
    y2025 = {"results": [_paper("New", [("Cara Move", "Meta AI")], vurl="/virtual/20")]}
    client = FakeClient({SRC_2024["url"]: y2024, SRC_2025["url"]: y2025})
    ingest(conn, client=client, sources=[SRC_2024, SRC_2025])

    trans = affiliation_transitions(conn)
    assert len(trans) == 1
    t = trans[0]
    assert t["person"] == "cara move"
    assert t["from_lab"] == "anthropic" and t["to_lab"] == "meta_fair"
    assert "2024" in t["from_stated"] and "2025" in t["to_stated"]


def test_same_lab_across_years_is_not_a_transition(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    y2024 = {"results": [_paper("Old", [("Stay Put", "OpenAI")], vurl="/virtual/10")]}
    y2025 = {"results": [_paper("New", [("Stay Put", "OpenAI Inc")], vurl="/virtual/20")]}
    client = FakeClient({SRC_2024["url"]: y2024, SRC_2025["url"]: y2025})
    ingest(conn, client=client, sources=[SRC_2024, SRC_2025])
    assert affiliation_transitions(conn) == []
