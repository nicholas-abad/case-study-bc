"""Fixtures for the scoring-validation panel tests — a small seeded DB and a
scripted Verdict completion, so the tests exercise the REAL modules with zero
network. Landmark titles come from the committed config/landmark_reports.yaml."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from frontier_intel.storage import connect

# Real ids from config/landmark_reports.yaml (committed): Mistral 7B is a small,
# contribution-ordered list (alpha=0); GPT-4 is a large alphabetical list (alpha=1).
MISTRAL = "2310.06825"
GPT4 = "2303.08774"


def _entity(conn, eid: int, name: str, lab: str, *, reports: int, pos_credit: float,
            repos: int, login: str | None) -> None:
    conn.execute(
        """INSERT INTO entities (id, kind, canonical_name, origin, first_seen)
           VALUES (?, 'person', ?, 'seed', 't')""",
        (eid, name),
    )
    conn.execute(
        """INSERT INTO contributor_signals
           (entity_id, lab_key, n_lab_works, n_reports, report_credit,
            position_credit, n_repos_owned, github_login, adoption_credit, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,'t')""",
        (eid, lab, reports, reports, float(reports), pos_credit, repos, login, 0.0),
    )


def _authorship(conn, eid: int, arxiv_id: str, pos: int, n_auth: int, alpha: int) -> None:
    conn.execute(
        """INSERT INTO report_authorships
           (entity_id, arxiv_id, position, n_authors, alphabetical)
           VALUES (?,?,?,?,?)""",
        (eid, arxiv_id, pos, n_auth, alpha),
    )


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "panel_test.sqlite")
    # 1: lead author of a small report + ships code  -> should rank high
    _entity(c, 1, "alice lead", "openai", reports=1, pos_credit=1.0, repos=3, login="alice")
    _authorship(c, 1, MISTRAL, pos=0, n_auth=18, alpha=0)
    c.execute("INSERT INTO identities (entity_id, namespace, value, tier, observed_at)"
              " VALUES (1,'github','alice','confirmed','t')")
    # 2: deep contributor on a huge alphabetical report -> weak individual signal
    _entity(c, 2, "bob contributor", "openai", reports=1, pos_credit=0.05, repos=0, login=None)
    _authorship(c, 2, GPT4, pos=200, n_auth=281, alpha=1)
    # 3: mid, non-alphabetical middle position
    _entity(c, 3, "carol mid", "meta_fair", reports=1, pos_credit=0.3, repos=1, login="carol")
    _authorship(c, 3, MISTRAL, pos=5, n_auth=18, alpha=0)
    c.execute("INSERT INTO identities (entity_id, namespace, value, tier, observed_at)"
              " VALUES (3,'github','carol','confirmed','t')")
    c.commit()
    return c


def verdict_completion(choice: str, reason: str = "the work is stronger"):
    """A litellm.completion stand-in that always returns the given Verdict."""

    def _fn(**kwargs):
        return SimpleNamespace(
            id="resp",
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(
                        content=json.dumps({"choice": choice, "reason": reason})
                    ),
                )
            ],
            usage=SimpleNamespace(
                prompt_tokens=900,
                completion_tokens=40,
                cache_creation_input_tokens=0,
                cache_read_input_tokens=0,
                prompt_tokens_details=None,
            ),
        )

    return _fn
