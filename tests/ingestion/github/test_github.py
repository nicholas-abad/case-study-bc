"""GitHub source: pure parse logic + pipeline persistence + cross-channel merge."""

from __future__ import annotations

from datetime import date

from frontier_intel.ingestion.github import pipeline
from frontier_intel.ingestion.github.parse import build_member_records, tally_repo_ownership
from frontier_intel.ingestion.openalex.client import DiscoveredAuthor
from frontier_intel.registry import discover
from frontier_intel.storage import connect

NOW = "2026-07-15T00:00:00Z"


# --- pure parse ------------------------------------------------------------


def test_tally_counts_each_repo_once_per_login():
    lists = [["a", "b"], ["a", "a", "c"], ["b"]]  # a appears twice in one repo
    assert tally_repo_ownership(lists) == {"a": 2, "b": 2, "c": 1}


def test_build_member_records_dedupes_and_maps_names():
    recs = build_member_records(
        logins=["colah", "ghost", "colah"],
        names={"colah": "Chris Olah"},
        ownership={"colah": 3},
        lab_key="anthropic",
    )
    assert [r.login for r in recs] == ["colah", "ghost"]  # deduped, order kept
    assert recs[0].name == "Chris Olah" and recs[0].n_repos_owned == 3
    assert recs[1].name is None and recs[1].n_repos_owned == 0


# --- pipeline (fake client, no HTTP) ---------------------------------------


class FakeGH:
    def __init__(self, members, repos, contributors, names, authenticated=True,
                 twitters=None, sites=None):
        self.members, self.repos = members, repos
        self.contributors, self.names = contributors, names
        self.authenticated = authenticated
        self.twitters = twitters or {}
        self.sites = sites or {}

    def org_member_logins(self, org):
        return self.members.get(org, [])

    def user_name(self, login):
        return self.names.get(login)

    def user_profile(self, login):
        return self.names.get(login), self.twitters.get(login), self.sites.get(login)

    def org_repo_names(self, org, limit):
        return self.repos.get(org, [])[:limit]

    def repo_contributor_logins(self, org, repo):
        return self.contributors.get(repo, [])

    def close(self):
        pass


def test_pipeline_persists_members_identities_and_signals(tmp_path):
    c = connect(tmp_path / "t.sqlite")
    gh = FakeGH(
        members={"openai": ["colah", "ghost"]},  # LAB_GITHUB_ORGS["openai"] == "openai"
        repos={"openai": ["r1", "r2"]},
        contributors={"r1": ["colah"], "r2": ["colah", "ghost"]},
        names={"colah": "Chris Olah", "ghost": None},
    )
    res = pipeline.ingest_day(c, date(2026, 7, 15), client=gh)
    assert res.items_seen == 2

    row = c.execute(
        "SELECT e.canonical_name, s.github_login, s.n_repos_owned, s.sources "
        "FROM contributor_signals s JOIN entities e ON e.id = s.entity_id "
        "WHERE s.github_login = 'colah'"
    ).fetchone()
    assert row["canonical_name"] == "chris olah"  # display name → normalized entity
    assert row["n_repos_owned"] == 2  # colah contributed to r1 and r2
    assert "github" in row["sources"].split(",")
    # confirmed github identity written
    ident = c.execute(
        "SELECT tier FROM identities WHERE namespace='github' AND value='colah'"
    ).fetchone()
    assert ident["tier"] == "confirmed"
    # name-less member falls back to login as the entity name
    ghost = c.execute(
        "SELECT e.canonical_name FROM contributor_signals s JOIN entities e ON e.id=s.entity_id "
        "WHERE s.github_login='ghost'"
    ).fetchone()
    assert ghost["canonical_name"] == "ghost"

    # idempotent: a second run adds no duplicate entities/identities
    n_ent = c.execute("SELECT COUNT(*) n FROM entities").fetchone()["n"]
    pipeline.ingest_day(c, date(2026, 7, 15), client=gh)
    assert c.execute("SELECT COUNT(*) n FROM entities").fetchone()["n"] == n_ent


def test_github_upsert_preserves_discovery_columns(tmp_path):
    """The cross-channel contract: a person found by BOTH discovery and GitHub keeps
    their discovery signals (n_lab_works) AND gains the github columns; sources merge."""
    c = connect(tmp_path / "t.sqlite")
    # discovery writes Chris Olah first (7 lab works)
    recs = discover.build_contributor_signals(
        {"anthropic": [DiscoveredAuthor("A1", "Chris Olah", 7, 0)]}, {}
    )
    discover.persist_contributor_signals(c, recs, NOW)

    # then GitHub sees the same person (login colah, display name "Chris Olah")
    gh = FakeGH(
        members={"anthropics": ["colah"]},  # LAB_GITHUB_ORGS["anthropic"] == "anthropics"
        repos={"anthropics": ["r1"]},
        contributors={"r1": ["colah"]},
        names={"colah": "Chris Olah"},
    )
    pipeline.ingest_day(c, date(2026, 7, 15), client=gh)

    row = c.execute(
        "SELECT n_lab_works, github_login, n_repos_owned, sources FROM contributor_signals s "
        "JOIN entities e ON e.id=s.entity_id WHERE e.canonical_name='chris olah'"
    ).fetchone()
    assert row["n_lab_works"] == 7  # discovery column preserved through github upsert
    assert row["github_login"] == "colah" and row["n_repos_owned"] == 1
    assert set(row["sources"].split(",")) == {"openalex", "github"}


def test_discovery_rerun_after_github_keeps_corroboration(tmp_path):
    """Reverse ordering (GitHub then a discovery RE-RUN) must not drop the github
    marker: n_sources is derived from columns, so corroboration stays intact."""
    c = connect(tmp_path / "t.sqlite")
    disc = {"anthropic": [DiscoveredAuthor("A1", "Chris Olah", 7, 0)]}
    discover.persist_contributor_signals(c, discover.build_contributor_signals(disc, {}), NOW)
    gh = FakeGH(
        members={"anthropics": ["colah"]},
        repos={"anthropics": ["r1"]},
        contributors={"r1": ["colah"]},
        names={"colah": "Chris Olah"},
    )
    pipeline.ingest_day(c, date(2026, 7, 15), client=gh)
    # discovery runs AGAIN (the previously-failing order)
    discover.persist_contributor_signals(c, discover.build_contributor_signals(disc, {}), NOW)

    loaded = {s.name: s for s in discover.load_contributor_signals(c)}["chris olah"]
    assert loaded.n_lab_works == 7
    # openalex (n_lab_works>0) + github (github_login set) = 2 → corroboration holds
    assert loaded.n_sources == 2
    row = c.execute(
        "SELECT github_login, sources FROM contributor_signals s JOIN entities e "
        "ON e.id=s.entity_id WHERE e.canonical_name='chris olah'"
    ).fetchone()
    assert row["github_login"] == "colah"
    assert "github" in row["sources"].split(",")  # stored label kept honest too


def test_github_self_asserted_twitter_becomes_x_identity(tmp_path):
    from frontier_intel.ingestion.github.pipeline import ingest_day
    from frontier_intel.storage import connect

    conn = connect(tmp_path / "t.sqlite")
    gh = FakeGH(
        members={"google-deepmind": ["lukemarris"]},
        repos={"google-deepmind": ["repo1"]},
        contributors={"repo1": ["lukemarris"]},
        names={"lukemarris": "Luke Marris"},
        twitters={"lukemarris": "@LukeMarris"},  # self-asserted on their GH profile
    )
    ingest_day(conn, date(2026, 7, 18), client=gh)
    # the handle is stored as an x identity, folded (no '@'), high-confidence tier
    rows = conn.execute(
        "SELECT value, tier, evidence_url FROM identities WHERE namespace='x'"
    ).fetchall()
    assert len(rows) == 1
    assert rows[0]["value"] == "lukemarris" and rows[0]["tier"] == "strong"
    assert "github.com/lukemarris" in rows[0]["evidence_url"]  # provenance = their profile
