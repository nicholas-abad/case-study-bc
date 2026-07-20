"""Adoption + momentum: cross-sectional percentile, rank-aggregate, momentum sign."""

from __future__ import annotations

from datetime import date

from frontier_intel.registry.adoption import (
    adoption_percentile,
    momentum,
    score_adoption,
)
from frontier_intel.registry.model_identity import canonical_key
from frontier_intel.storage import connect

AS_OF = date(2026, 6, 1)


def _usage(conn, slug, d, tokens, view="month"):
    conn.execute(
        "INSERT INTO model_usage (model_slug, canonical_key, lab_key, observed_date, view, "
        "prompt_tokens, completion_tokens, requests, source, observed_at) "
        "VALUES (?,?,?,?,?,?,0,0,'live','now')",
        (slug, canonical_key(slug), _lab(slug), d, view, tokens),
    )


def _lab(slug):
    from frontier_intel.registry.model_identity import lab_of

    return lab_of(slug)


def _seed_rising_falling(conn):
    # A rises (low->high), B falls (high->low), across a >90d gap.
    _usage(conn, "x/model-a", "2026-02-01", 100)
    _usage(conn, "x/model-b", "2026-02-01", 1000)
    _usage(conn, "x/model-a", "2026-06-01", 5000)
    _usage(conn, "x/model-b", "2026-06-01", 1000)
    conn.commit()


def test_adoption_percentile_ranks_by_usage(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_rising_falling(conn)
    pct = adoption_percentile(conn, AS_OF)
    # at as_of A(5000) > B(1000)
    assert pct[canonical_key("x/model-a")] > pct[canonical_key("x/model-b")]


def test_momentum_sign(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_rising_falling(conn)
    mom = momentum(conn, AS_OF, window_days=90)
    assert mom[canonical_key("x/model-a")] > 0  # rising
    assert mom[canonical_key("x/model-b")] < 0  # falling
    scores = {s.canonical_key: s for s in score_adoption(conn, AS_OF)}
    assert scores[canonical_key("x/model-a")].direction == "rising"
    assert scores[canonical_key("x/model-b")].direction == "falling"


def test_momentum_is_or_only_not_halved_by_static_hf(tmp_path):
    """Review C2: the HF leg is a CURRENT snapshot (undated), so momentum must diff
    the OpenRouter series alone — blending would embed the same HF percentile at
    both endpoints and halve (or even sign-flip) a real move."""
    conn = connect(tmp_path / "t.sqlite")
    _seed_rising_falling(conn)  # A rises across the 90d window, B falls
    # give model A an HF card too (both-source model — the distortion case)
    conn.execute(
        "INSERT INTO model_cards (natural_key, lab_key, kind, source, model, url, downloads, "
        "retrieved_at) VALUES ('hf:x/model-a','deepseek','model_card','huggingface',"
        "'x/model-a','https://hf/a',9000000,'now')"
    )
    conn.commit()
    from frontier_intel.registry.model_identity import canonical_key as ck

    mom_with_hf = momentum(conn, AS_OF, window_days=90)[ck("x/model-a")]
    conn.execute("DELETE FROM model_cards")
    conn.commit()
    mom_without_hf = momentum(conn, AS_OF, window_days=90)[ck("x/model-a")]
    assert mom_with_hf == mom_without_hf  # HF presence cannot halve the OR delta
    assert mom_with_hf > 0


def test_momentum_neutral_without_history(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _usage(conn, "x/model-a", "2026-06-01", 5000)  # only a recent point, no lag
    conn.commit()
    mom = momentum(conn, AS_OF, window_days=90)
    assert mom[canonical_key("x/model-a")] == 0.0  # can't measure change -> neutral


def test_credit_contributors_flows_card_to_paper_to_person(tmp_path):
    from frontier_intel.registry.accumulator import get_or_create_entity
    from frontier_intel.registry.adoption import credit_contributors

    conn = connect(tmp_path / "t.sqlite")
    # usage: R1 tops the field, another model at the bottom
    _usage(conn, "deepseek/deepseek-r1", "2026-06-01", 8_000_000_000)
    _usage(conn, "x/other", "2026-06-01", 10)
    # a linked card: R1 -> its paper
    conn.execute(
        "INSERT INTO model_cards (natural_key, lab_key, kind, source, model, url, "
        "paper_arxiv_id, retrieved_at) VALUES ('hf:deepseek-ai/DeepSeek-R1','deepseek',"
        "'model_card','huggingface','deepseek-ai/DeepSeek-R1','https://hf/x',"
        "'2501.12948','now')"
    )
    # two register people with signal rows; one authored the paper, one didn't
    for name in ("Daya Guo", "Uninvolved Person"):
        eid = get_or_create_entity(conn, kind="person", name=name, origin="test", now="now")
        conn.execute(
            "INSERT INTO contributor_signals (entity_id, sources, updated_at) "
            "VALUES (?, '', 'now')",
            (eid,),
        )
    conn.commit()

    # author list served by the fallback (paper_authors is empty) — includes an
    # author the register does NOT know (must be skipped, never minted)
    fake_authors = {"2501.12948": ["Daya Guo", "Unknown Stranger"]}
    n = credit_contributors(conn, AS_OF, authors_by_arxiv=fake_authors.get)
    assert n == 1  # only the known register person is credited
    rows = {
        r["name"]: r["adoption_credit"]
        for r in conn.execute(
            "SELECT e.canonical_name AS name, s.adoption_credit FROM contributor_signals s "
            "JOIN entities e ON e.id = s.entity_id"
        )
    }
    guo = next(v for k, v in rows.items() if "guo" in k)
    other = next(v for k, v in rows.items() if "uninvolved" in k)
    assert guo == 1.0  # R1 tops the usage field -> its author carries pct 1.0
    assert other == 0.0
    # idempotent: re-run doesn't stack credit
    assert credit_contributors(conn, AS_OF, authors_by_arxiv=fake_authors.get) == 1


def test_adoption_credit_lifts_contribution_rank():
    from frontier_intel.registry.scoring import ContributorSignals, rank

    base = dict(n_lab_works=5, n_reports=1, report_credit=1.0, position_credit=1.0)
    built = ContributorSignals(name="builder", adoption_credit=1.0, **base)
    peer = ContributorSignals(name="peer", adoption_credit=0.0, **base)
    ranked = rank([built, peer])
    assert ranked[0].name == "builder"  # equal on paper; built the used model -> outranks
    assert ranked[0].breakdown["adoption"] > 0


def test_rank_aggregate_of_openrouter_and_hf(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    # DeepSeek-R1 appears on BOTH: OpenRouter usage + an HF model_card with downloads.
    _usage(conn, "deepseek/deepseek-r1", "2026-06-01", 8_000_000)
    _usage(conn, "x/other", "2026-06-01", 10)  # a second model so the field isn't trivial
    conn.execute(
        "INSERT INTO model_cards (natural_key, lab_key, kind, source, model, url, downloads, "
        "retrieved_at) VALUES ('hf:deepseek-ai/DeepSeek-R1','deepseek','model_card',"
        "'huggingface','deepseek-ai/DeepSeek-R1','https://hf/x',9000000,'now')"
    )
    conn.commit()
    ck = canonical_key("deepseek/deepseek-r1")
    assert canonical_key("deepseek-ai/DeepSeek-R1") == ck  # crosswalk resolves both sides
    pct = adoption_percentile(conn, AS_OF)
    # R1 tops both the OR field and the HF field -> percentile 1.0 on each -> mean 1.0
    assert pct[ck] == 1.0
