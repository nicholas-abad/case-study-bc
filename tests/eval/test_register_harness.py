"""register_harness: the ground-truth metrics, on synthetic registers with
known-answer inputs. The harness is pure, so every number here is exact."""

from __future__ import annotations

from pathlib import Path

import pytest
from eval.register_harness import DetectedMove, RegisterView, ident_key, name_key

from eval import register_harness as rh

GOLD_PATH = Path(__file__).resolve().parents[2] / "eval" / "labels" / "register_gold.yaml"


def _view(names=(), clusters=None, moves=()):
    return RegisterView(
        person_names=frozenset(name_key(n) for n in names),
        identity_clusters=clusters or {},
        detected_moves=tuple(moves),
    )


# --- coverage: roster + rediscovery ---
def test_roster_recall_counts_and_lists_missed():
    view = _view(names=["Ada Lovelace", "Alan Turing"])
    cov = rh.roster_recall(view.person_names, ["Ada Lovelace", "Alan Turing", "Grace Hopper"])
    assert cov.found == 2 and cov.total == 3
    assert cov.recall == pytest.approx(2 / 3)
    assert cov.missed == (name_key("Grace Hopper"),)


def test_recall_casefold_and_whitespace_normalized():
    view = _view(names=["Guillaume Lample"])
    assert rh.rediscovery_rate(view.person_names, ["guillaume  lample"]).recall == 1.0


def test_recall_folds_accents_so_same_person_matches():
    # normalize_person folds accents: the SAME person spelled two ways across
    # sources must match (the live failure — gold "Rozière" vs detected
    # "roziere" — that zeroed a real move). Namesake precision is author-ID
    # clustering's job, not accent spelling.
    view = _view(names=["Baptiste Rozière"])
    assert rh.rediscovery_rate(view.person_names, ["Baptiste Roziere"]).recall == 1.0
    assert rh.rediscovery_rate(view.person_names, ["Baptiste Rozière"]).recall == 1.0


# --- ER: precision (over-merge) vs recall (under-merge) ---
def _pair(sa, ia, sb, ib, same):
    return {"a": {"source": sa, "id": ia}, "b": {"source": sb, "id": ib}, "same": same}


def test_er_precision_recall_and_unscoreable():
    # clusters: X on arxiv+github merged (0); a different Wei Wang alone (1)
    clusters = {
        ident_key("arxiv", "Andrej Karpathy"): 0,
        ident_key("github", "karpathy"): 0,
        ident_key("arxiv", "Wei Wang A"): 1,
        ident_key("arxiv", "Wei Wang B"): 2,
    }
    pairs = [
        _pair("arxiv", "Andrej Karpathy", "github", "karpathy", True),  # TP (correct merge)
        _pair("arxiv", "Wei Wang A", "arxiv", "Wei Wang B", False),  # TN (correctly not merged)
        _pair("arxiv", "Ghost", "github", "nobody", True),  # unscoreable (not in register)
    ]
    er = rh.er_scores(pairs, clusters)
    assert er.tp == 1 and er.fp == 0 and er.fn == 0
    assert er.scored == 2 and er.unscoreable == 1
    assert er.precision == 1.0 and er.recall == 1.0 and er.f1 == 1.0


def test_er_catches_over_merge_as_precision_hit():
    clusters = {
        ident_key("arxiv", "Wei Wang A"): 0,
        ident_key("arxiv", "Wei Wang B"): 0,
    }  # WRONG merge
    er = rh.er_scores([_pair("arxiv", "Wei Wang A", "arxiv", "Wei Wang B", False)], clusters)
    assert er.fp == 1 and er.precision == 0.0  # merged two different people


def test_er_catches_under_merge_as_recall_hit():
    clusters = {ident_key("arxiv", "X"): 0, ident_key("github", "x"): 1}  # SHOULD be merged
    er = rh.er_scores([_pair("arxiv", "X", "github", "x", True)], clusters)
    assert er.fn == 1 and er.recall == 0.0


# --- affiliation precision (Wilson CI) ---
def test_affiliation_precision_wilson():
    ci = rh.affiliation_precision([True] * 9 + [False])
    assert ci.n == 10 and ci.correct == 9 and ci.p == pytest.approx(0.9)
    assert 0.0 < ci.lo < 0.9 < ci.hi <= 1.0  # interval brackets the estimate


def test_affiliation_precision_none_without_sample():
    assert rh.affiliation_precision([]) is None


# --- moves recall + latency ---
def test_moves_recall_and_latency():
    detected = (DetectedMove(person="Jan Leike", to="anthropic", detected_at="2024-05-15"),)
    gold = [
        {"person": "Jan Leike", "date": "2024-05"},  # matched; latency measured
        {"person": "Someone Else", "date": "2024-01"},  # missed
    ]
    res = rh.moves_recall(detected, gold)
    assert res.total == 2 and res.recall == 0.5
    assert res.matched[0][0] == "Jan Leike" and res.matched[0][1] == 14  # 2024-05-01 -> 05-15
    assert res.missed == ("Someone Else",)


def test_moves_multiple_per_person_are_not_collapsed():
    # A person with TWO real moves (e.g. founder-exit then return) must match TWO
    # detections, each consuming its nearest-by-date detection — not collapse to one.
    detected = (
        DetectedMove(person="Noam Shazeer", to="Character.AI", detected_at="2021-11-10"),
        DetectedMove(person="Noam Shazeer", to="google_deepmind", detected_at="2024-08-05"),
    )
    gold = [
        {"person": "Noam Shazeer", "date": "2021-11"},
        {"person": "Noam Shazeer", "date": "2024-08"},
    ]
    res = rh.moves_recall(detected, gold)
    assert res.recall == 1.0 and len(res.matched) == 2
    # each gold move consumed its nearest detection (small latencies, not cross-matched)
    assert all(0 <= lat <= 10 for _, lat in res.matched)


# --- orchestration + judge hooks + real gold parses ---
def test_run_profile_and_judge_hooks_empty():
    gold = {
        "held_out_people": [{"name": "Ada Lovelace"}, {"name": "Grace Hopper"}],
        "er_pairs": [],
        "known_moves": [],
    }
    view = _view(names=["Ada Lovelace"])
    report = rh.run(gold, view)
    assert report.rediscovery.recall == 0.5
    assert report.affiliation is None  # no sample
    assert report.judge.calibration_agreement is None  # hooks present, not run
    assert "judge tier" in report.summary()
    assert report.as_dict()["judge"]["faithfulness_rate"] is None


def test_registerview_build_normalizes_for_the_caller():
    # discovery can pass RAW names/ids; build() normalizes so coverage/ER can't
    # silently zero out from an unnormalized caller.
    view = RegisterView.build(
        names=["Andrej  KARPATHY"],
        identities=[("arxiv", "Andrej Karpathy", 0), ("github", "Karpathy", 0)],
    )
    assert name_key("Andrej Karpathy") in view.person_names
    assert view.identity_clusters[ident_key("github", "karpathy")] == 0


def test_real_gold_file_parses_and_extractors_work():
    gold = rh.load_gold(str(GOLD_PATH))
    assert "labs" not in gold  # labs + bit_capital moved to config/registry.yaml
    # extractors skip null placeholders
    assert all(rh.gold_held_out_names(gold))
    assert all(m.get("person") for m in rh.gold_moves(gold))


def test_registry_config_parses_with_labs_and_bit():
    import yaml

    reg = yaml.safe_load((GOLD_PATH.parents[2] / "config" / "registry.yaml").read_text())
    assert len(reg["labs"]) == 9  # 8 labs + Meta Superintelligence Labs (meta)
    assert reg["bit_capital"]["holdings"]


def test_held_out_lab_keys_resolve_to_registry():
    """Every held_out_people.lab is a rediscovery ANCHOR — it must be a real registry
    lab key. A person who has LEFT their lab is anchored to their ORIGIN lab (the
    departure lives in known_moves, flagged `departed: true` here), never to an
    off-world org — otherwise the rediscovery test is meaningless and this silently
    breaks. Guards the whole MathInc/unknown class of bug."""
    import yaml

    gold = rh.load_gold(str(GOLD_PATH))
    reg = yaml.safe_load((GOLD_PATH.parents[2] / "config" / "registry.yaml").read_text())
    valid = {lab["key"] for lab in reg["labs"]}
    bad = [(p["name"], p["lab"]) for p in gold["held_out_people"] if p.get("lab") not in valid]
    assert not bad, f"held_out_people anchored to non-registry lab keys: {bad}"


def test_ident_key_strips_leading_at_for_handles():
    # gold writes "@ylecun"; the register stores the bare handle "ylecun".
    # Without stripping '@', an x-handle pair could never match.
    assert rh.ident_key("x", "@ylecun") == rh.ident_key("x", "ylecun") == ("x", "ylecun")
    assert rh.ident_key("github", "@Karpathy") == ("github", "karpathy")
    # arxiv keys are unaffected (names, not handles)
    assert rh.ident_key("arxiv", "Yann LeCun") == ("arxiv", "yann lecun")
