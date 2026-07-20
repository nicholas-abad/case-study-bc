"""Registry: resolution normalization, accumulator promotion, seeding."""

from frontier_intel.registry.accumulator import (
    get_or_create_entity,
    promote_burst_authors,
    registry_summary,
    seed_from_config,
)
from frontier_intel.registry.resolution import display_person, normalize_person
from frontier_intel.storage import connect

NOW = "2026-07-12T12:00:00Z"


def make_conn(tmp_path):
    return connect(tmp_path / "test.sqlite")


def test_normalize_person_collapses_noise_and_folds_accents():
    assert normalize_person("Tri  Dao") == normalize_person("tri dao")
    assert normalize_person("J.Smith") == normalize_person("J. Smith")
    # accents ARE folded: the SAME person spelled two ways across sources must
    # match (the live failure: gold "Baptiste Rozière" vs detected "roziere"
    # zeroed a real move). Namesake precision is author-ID clustering's job, not
    # accent spelling.
    assert normalize_person("Baptiste Rozière") == normalize_person("Baptiste Roziere")
    assert normalize_person("François Chollet") == normalize_person("Francois Chollet")
    assert normalize_person("Timothée Lacroix") == normalize_person("Timothee Lacroix")
    # display form KEEPS accents (folding is a match-only concern)
    assert display_person("Baptiste Rozière") == "Baptiste Rozière"
    assert display_person("Tri  Dao") == "Tri Dao"


def test_normalize_person_swaps_surname_first():
    # report author lists print "Last, First"; must converge with "First Last"
    assert normalize_person("Trout, Coty Austin") == normalize_person("Coty Austin Trout")
    assert normalize_person("Bai, Yuntao") == normalize_person("Yuntao Bai")
    assert display_person("Trout, Coty Austin") == "Coty Austin Trout"
    # multi-comma / ambiguous strings are left alone (no false swap)
    assert normalize_person("Smith, Jones, Lee") == "smith, jones, lee"
    # a normal name is untouched
    assert normalize_person("Coty Austin Trout") == "coty austin trout"


def test_entity_dedup_by_normalized_name(tmp_path):
    conn = make_conn(tmp_path)
    a = get_or_create_entity(conn, kind="person", name="Tri Dao", origin="burst", now=NOW)
    b = get_or_create_entity(conn, kind="person", name="tri  dao", origin="seed", now=NOW)
    assert a == b
    assert registry_summary(conn)["person"] == 1


def test_burst_promotion_with_local_authors(tmp_path):
    conn = make_conn(tmp_path)
    conn.execute(
        "INSERT INTO papers (arxiv_id, title, primary_category, categories,"
        " published_at, retrieved_at) VALUES ('2312.00752','Mamba','cs.LG','cs.LG',?,?)",
        (NOW, NOW),
    )
    for i, name in enumerate(["Albert Gu", "Tri Dao"]):
        conn.execute(
            "INSERT INTO paper_authors (arxiv_id, position, name) VALUES ('2312.00752', ?, ?)",
            (i, name),
        )
    conn.execute(
        "INSERT INTO bursts (paper_id, detector, channel, fire_week, fire_date, run_at)"
        " VALUES ('2312.00752','accel-q0.95-s3.0','s2',6,'2024-01-19',?)",
        (NOW,),
    )
    burst_id = conn.execute("SELECT id FROM bursts").fetchone()["id"]
    touched = promote_burst_authors(conn, burst_id, NOW)
    assert touched == 2
    summary = registry_summary(conn)
    assert summary["person"] == 2 and summary["by_origin"] == {"burst": 2}
    detail = conn.execute(
        "SELECT detail FROM entity_promotions WHERE reason='burst_author' LIMIT 1"
    ).fetchone()["detail"]
    assert "2312.00752" in detail and "2024-01-19" in detail  # provenance is legible
    # idempotent re-run
    assert promote_burst_authors(conn, burst_id, NOW) == 2
    assert registry_summary(conn)["promotions"] == 2


def test_burst_without_local_authors_is_a_visible_gap(tmp_path):
    conn = make_conn(tmp_path)
    conn.execute(
        "INSERT INTO bursts (paper_id, detector, channel, fire_week, fire_date, run_at)"
        " VALUES ('2402.03300','accel-q0.95-s3.0','s2',35,'2024-10-14',?)",
        (NOW,),
    )
    burst_id = conn.execute("SELECT id FROM bursts").fetchone()["id"]
    assert promote_burst_authors(conn, burst_id, NOW) == 0
    promote_burst_authors(conn, burst_id, NOW)  # idempotent despite NULL entity_id
    rows = conn.execute(
        "SELECT COUNT(*) c FROM entity_promotions WHERE reason='burst_no_local_authors'"
    ).fetchone()["c"]
    assert rows == 1


def test_seed_from_config(tmp_path):
    conn = make_conn(tmp_path)
    seed = {
        "labs": [
            {
                "name": "DeepSeek",
                "domain": "deepseek.com",
                "github_org": "deepseek-ai",
                "evidence": "https://github.com/deepseek-ai",
            }
        ],
        "people": [
            {"name": "Tri Dao", "github": "tridao", "evidence": "https://arxiv.org/abs/2312.00752"}
        ],
    }
    counts = seed_from_config(conn, seed, NOW)
    assert counts == {"labs": 1, "people": 1}
    tiers = {
        r["namespace"]: r["tier"] for r in conn.execute("SELECT namespace, tier FROM identities")
    }
    assert tiers["domain"] == "confirmed"
    assert tiers["github"] == "weak"  # unverified cross-link stays weak
    # idempotent
    seed_from_config(conn, seed, NOW)
    assert registry_summary(conn)["person"] == 1
