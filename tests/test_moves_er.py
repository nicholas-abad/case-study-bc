"""Free move detection (pure) + namesake-safe identity clustering (DB)."""

from __future__ import annotations

from frontier_intel.ingestion.openalex.client import DiscoveredAuthor
from frontier_intel.registry import accumulator, discover
from frontier_intel.registry.moves import Move, detect_moves, merge_moves, move_actionability
from frontier_intel.storage import connect

LAB = {"I_openai": "openai", "I_anthropic": "anthropic", "I_dm": "google_deepmind"}


def _aff(inst: str, years: list[int]) -> dict:
    return {"institution_id": inst, "institution": inst, "years": years}


# --- pure move detection ---------------------------------------------------


def test_clean_transition_emits_one_move():
    affs = [_aff("I_openai", [2020, 2021, 2022]), _aff("I_anthropic", [2023, 2024])]
    mv = detect_moves("Jan Leike", affs, LAB)
    assert len(mv) == 1
    assert mv[0].to == "anthropic" and mv[0].detected_at == "2023-01-01"


def test_single_lab_no_move():
    assert detect_moves("X", [_aff("I_openai", [2021, 2022])], LAB) == []


def test_enduring_lab_spanning_a_visit_is_not_a_move():
    # OpenAlex 2018-2024 spans a DeepMind visit 2020-2021 → OpenAI is both the
    # earliest and the most-recent lab, so it's a stay, not a move.
    affs = [_aff("I_openai", [2018, 2024]), _aff("I_dm", [2020, 2021])]
    assert detect_moves("X", affs, LAB) == []


def test_concurrent_dual_affiliation_is_not_a_move():
    # both affiliations still current (equal latest year) → standing dual affiliation,
    # not a move — the destination must end STRICTLY later to count.
    affs = [_aff("I_openai", [2018, 2024]), _aff("I_dm", [2020, 2024])]
    assert detect_moves("X", affs, LAB) == []


def test_unknown_institutions_ignored():
    # only one KNOWN lab → not a detectable move (founder-exit ceiling in miniature)
    affs = [_aff("I_unknown_startup", [2024]), _aff("I_openai", [2021, 2022])]
    assert detect_moves("X", affs, LAB) == []


def test_move_actionability_maps_to_target_lab_tickers():
    labs = {"openai": {"key": "openai", "name": "OpenAI", "public_proxies": [{"ticker": "MSFT"}]}}
    tickers, note = move_actionability(Move("Ilya", "openai", "2024-01-01"), labs)
    assert tickers == ["MSFT"] and "Ilya" in note and "OpenAI" in note


# --- merge_moves (pure union across free + agent sources) ------------------


def test_merge_dedupes_same_person_same_destination():
    free = [Move("Chris Olah", "anthropic", "2021-01-01")]
    agent = [Move("Chris Olah", "Anthropic", "2021-03")]  # same move, different casing
    merged = merge_moves(free, agent)
    assert len(merged) == 1
    assert merged[0].detected_at == "2021-01-01"  # first source (free) wins


def test_merge_keeps_distinct_moves_for_one_person():
    # a two-hop career (xAI -> Math Inc) must NOT collapse to one row
    agent = [Move("Szegedy", "xai", "2023-05"), Move("Szegedy", "Math Inc", "2025-09")]
    assert len(merge_moves(agent)) == 2


def test_merge_unions_disjoint_sources():
    free = [Move("A", "anthropic", "2024-01-01")]
    agent = [Move("B", "SSI", "2024-06")]
    merged = merge_moves(free, agent)
    assert {m.person for m in merged} == {"A", "B"}


# --- namesake-safe identity clustering (DB) --------------------------------


def test_identity_clusters_keep_namesakes_split_and_link_unambiguous_handles(tmp_path):
    c = connect(tmp_path / "t.sqlite")
    now = "2026-07-16T00:00:00Z"
    discovered = {
        "lab": [
            DiscoveredAuthor("A_ww1", "Wei Wang", 3, 0),  # two distinct real people,
            DiscoveredAuthor("A_ww2", "Wei Wang", 2, 0),  # same name, different ids
            DiscoveredAuthor("A_ak", "Andrej Karpathy", 5, 0),
        ]
    }
    # a github handle on an UNAMBIGUOUS name (Karpathy) and one on an AMBIGUOUS name (Wei Wang)
    def _gh(name: str, handle: str) -> None:
        eid = accumulator.get_or_create_entity(c, kind="person", name=name, origin="x", now=now)
        accumulator.add_identity(
            c, eid, namespace="github", value=handle, tier="confirmed", evidence_url=None, now=now
        )

    _gh("Andrej Karpathy", "karpathy")
    _gh("Wei Wang", "weiwang")
    c.commit()

    _names, idents = discover.build_identity_clusters(discovered, c)
    oa = {i[1]: i[2] for i in idents if i[0] == "openalex"}
    gh = {i[1]: i[2] for i in idents if i[0] == "github"}

    assert oa["A_ww1"] != oa["A_ww2"]  # namesakes are NOT merged (precision)
    assert gh.get("karpathy") == oa["A_ak"]  # unambiguous handle → right cluster
    assert "weiwang" not in gh  # ambiguous name (2 ids) → handle left unattached, never an FP


def test_undiscovered_verified_identity_mints_entity_cluster(tmp_path):
    """A confirmed handle whose person is NOT in this run's discovery (departed
    alumni / OpenAlex-invisible lab) forms its own entity cluster: arxiv-name +
    handle land together, cross-source ER pairs become scoreable — while names
    NOT in the register stay absent and ambiguous names stay guarded."""
    c = connect(tmp_path / "t.sqlite")
    now = "2026-07-19T00:00:00Z"
    discovered = {"lab": [DiscoveredAuthor("A_other", "Some Discovered Person", 3, 0)]}
    eid = accumulator.get_or_create_entity(
        c, kind="person", name="Andrej Karpathy", origin="seed", now=now
    )
    accumulator.add_identity(
        c, eid, namespace="github", value="karpathy", tier="confirmed",
        evidence_url="https://karpathy.ai", now=now,
    )
    c.commit()

    names, idents = discover.build_identity_clusters(discovered, c)
    # entities store the NORMALIZED canonical name; ident_key normalizes the gold
    # side identically, so "Andrej Karpathy" and "andrej karpathy" meet as one key
    ax = {i[1]: i[2] for i in idents if i[0] == "arxiv"}
    gh = {i[1]: i[2] for i in idents if i[0] == "github"}
    assert gh["karpathy"] == ax["andrej karpathy"]  # same minted cluster => pair merges
    oa = {i[1]: i[2] for i in idents if i[0] == "openalex"}
    assert gh["karpathy"] not in oa.values()  # a FRESH cluster, not a discovered one
    # coverage metrics stay honest: minted identities never enter `names`
    assert "andrej karpathy" not in [n.lower() for n in names]


def test_namesakes_emit_synthetic_gold_convention_identities(tmp_path):
    """A >=2-id name emits '(author A/B)' + '(LabLabel)' synthetic arXiv identities,
    in SPLIT clusters — the gold namesake pairs become scoreable (correctly
    unmerged) instead of unscoreable."""
    c = connect(tmp_path / "t.sqlite")
    discovered = {
        "google_deepmind": [DiscoveredAuthor("A_yl1", "Yang Li", 3, 0)],
        "meta_fair": [
            DiscoveredAuthor("A_yl2", "Yang Li", 2, 0),
            DiscoveredAuthor("A_solo", "Unique Person", 1, 0),
        ],
    }
    _names, idents = discover.build_identity_clusters(discovered, c)
    ax = {i[1]: i[2] for i in idents if i[0] == "arxiv"}

    oa = {i[1]: i[2] for i in idents if i[0] == "openalex"}
    # letter convention: deterministic (sorted by openalex id), clusters split
    assert ax["yang li (author A)"] != ax["yang li (author B)"]
    assert ax["yang li (author A)"] == oa["A_yl1"]  # A = first sorted id
    # lab convention: one id per lab -> suffixed identity in that id's cluster
    assert ax["yang li (DeepMind)"] == oa["A_yl1"]
    assert ax["yang li (Meta)"] == oa["A_yl2"]
    # single-id names get NO synthetic identities (nothing to disambiguate)
    assert not any(k.startswith("unique person (") for k in ax)
