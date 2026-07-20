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
    # ingest also staged the transition as a conference move_lead
    from frontier_intel.registry.leads import load_leads

    leads = load_leads(conn, status="unverified")
    assert any(
        lead["source"] == "conference"
        and lead["person"] == "cara move"
        and lead["to_org"] == "meta_fair"
        for lead in leads
    )


def test_same_lab_across_years_is_not_a_transition(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    y2024 = {"results": [_paper("Old", [("Stay Put", "OpenAI")], vurl="/virtual/10")]}
    y2025 = {"results": [_paper("New", [("Stay Put", "OpenAI Inc")], vurl="/virtual/20")]}
    client = FakeClient({SRC_2024["url"]: y2024, SRC_2025["url"]: y2025})
    ingest(conn, client=client, sources=[SRC_2024, SRC_2025])
    assert affiliation_transitions(conn) == []


def test_missing_starttime_yields_null_date_not_the_string_none():
    p = _paper("X", [("A One", "OpenAI")])
    del p["starttime"]
    talks = shape_talks(
        {"results": [p]},
        conference="icml",
        year=2025,
        base_url="https://icml.cc",
        compiled_patterns=COMPILED,
    )
    assert talks[0].date is None  # str(None) must never be stored as "None"


def test_same_year_dual_affiliation_is_not_a_transition(tmp_path):
    # two labs stated in the SAME year = concurrent dual affiliation, not a move
    conn = connect(tmp_path / "t.sqlite")
    y2025 = {
        "results": [
            _paper("A", [("Dual Person", "Anthropic")], vurl="/virtual/10"),
            _paper("B", [("Dual Person", "Meta AI")], vurl="/virtual/20"),
        ]
    }
    ingest(conn, client=FakeClient({SRC_2025["url"]: y2025}), sources=[SRC_2025])
    assert affiliation_transitions(conn) == []


def test_non_dict_author_entries_are_skipped_not_fatal():
    p = _paper("X", [("A One", "OpenAI")])
    p["authors"].append("corrupt string entry")
    p["authors"].append(None)
    talks = shape_talks(
        {"results": [p]},
        conference="icml",
        year=2025,
        base_url="https://icml.cc",
        compiled_patterns=COMPILED,
    )
    assert [s.name for s in talks[0].speakers] == ["A One"]


def test_unknown_eventtype_collapses_to_other():
    assert session_type_of(None, "Expo Talk Panel") == "other"
    assert session_type_of(None, None) == "poster"


def test_transition_endpoint_is_chronological_within_a_year(tmp_path):
    # 2024 anthropic -> 2025: iclr(Apr) meta, neurips(Dec) openai. The TO endpoint
    # must be the calendar-latest (openai), never the lab-alphabetical one (meta).
    conn = connect(tmp_path / "t.sqlite")
    srcs = [
        dict(
            SRC_2024,
            conference="neurips",
            url="https://neurips.cc/2024.json",
            base_url="https://neurips.cc",
        ),
        dict(
            SRC_2025, conference="iclr", url="https://iclr.cc/2025.json", base_url="https://iclr.cc"
        ),
        dict(
            SRC_2025,
            conference="neurips",
            url="https://neurips.cc/2025.json",
            base_url="https://neurips.cc",
        ),
    ]
    client = FakeClient(
        {
            "https://neurips.cc/2024.json": {
                "results": [_paper("A", [("Cara Move", "Anthropic")], vurl="/v/1")]
            },
            "https://iclr.cc/2025.json": {
                "results": [_paper("B", [("Cara Move", "Meta AI")], vurl="/v/2")]
            },
            "https://neurips.cc/2025.json": {
                "results": [_paper("C", [("Cara Move", "OpenAI")], vurl="/v/3")]
            },
        }
    )
    ingest(conn, client=client, sources=srcs)
    trans = affiliation_transitions(conn)
    assert len(trans) == 1 and trans[0]["to_lab"] == "openai"
