"""Individuals' X posts: self-move detection, person attribution, rumor staging."""

from __future__ import annotations

import pytest

from frontier_intel.ingestion.x.extract import detect_self_move
from frontier_intel.ingestion.x.person_pipeline import ingest_person_posts, tracked_people
from frontier_intel.storage import connect


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Excited to join @AnthropicAI to work on interpretability!", ("join", "@AnthropicAI")),
        ("I founded Parallel Compute with two colleagues", ("found", "Parallel Compute")),
        ("After 4 years at Meta, I'm starting a new company.", ("found", None)),  # unnamed
        ("Great paper from the DeepMind team!", None),  # not a move
        ("We're hiring! Join us", None),  # 'join us' is not a JOIN cue — precision-first
    ],
)
def test_detect_self_move(text, expected):
    assert detect_self_move(text) == expected


def _seed_person(conn, name="Jane Chen", handle="janechen", uid="9001", lab="anthropic"):
    from frontier_intel.registry.accumulator import get_or_create_entity

    eid = get_or_create_entity(conn, kind="person", name=name, origin="test", now="now")
    conn.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, sources, updated_at) "
        "VALUES (?, ?, '', 'now')",
        (eid, lab),
    )
    conn.execute(
        "INSERT INTO x_user_metrics (handle, entity_id, user_id, retrieved_at) "
        "VALUES (?, ?, ?, 'now')",
        (handle, eid, uid),
    )
    conn.commit()
    return eid


def test_tracked_people_requires_resolved_identity(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_person(conn)
    # an org row (no entity_id) must NOT appear as a person
    conn.execute(
        "INSERT INTO x_user_metrics (handle, user_id, retrieved_at) "
        "VALUES ('openai', '4398', 'now')"
    )
    conn.commit()
    people = tracked_people(conn)
    assert len(people) == 1 and people[0].handle == "janechen"
    assert people[0].lab_key == "anthropic"


class _FakeX:
    spent_usd = 0.1

    def user_tweets(self, user_id, *, max_results=10, since_id=None):
        return {
            "data": [
                {"id": "555", "text": "Excited to join @xai to build the future",
                 "created_at": "2026-07-10T00:00:00.000Z",
                 "public_metrics": {"like_count": 900, "retweet_count": 100}},
                {"id": "556", "text": "New paper out today!",
                 "created_at": "2026-07-11T00:00:00.000Z",
                 "public_metrics": {"like_count": 10, "retweet_count": 1}},
            ]
        }

    def close(self):
        pass


def test_ingest_person_posts_attributes_and_stages_lead(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_person(conn)
    res = ingest_person_posts(conn, client=_FakeX(), live=True)
    assert res.items_seen == 2 and res.errors == 0

    # posts carry the PERSON (entity_id) and the lab
    row = conn.execute(
        "SELECT entity_id, lab_key FROM x_posts WHERE post_id='555'"
    ).fetchone()
    assert row["entity_id"] is not None and row["lab_key"] == "anthropic"

    # the join announcement staged a rumor-tier lead mapped to the xai lab
    lead = conn.execute(
        "SELECT to_org, status, evidence_url FROM move_leads WHERE source='x_person'"
    ).fetchone()
    assert lead["to_org"] == "xai"  # @xai -> org handle -> lab_key
    assert lead["status"] == "unverified"
    assert lead["evidence_url"].endswith("/status/555")


def test_dry_run_spends_nothing(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_person(conn)

    class Boom:
        def __getattr__(self, name):
            raise AssertionError("dry run must not touch the client")

    res = ingest_person_posts(conn, client=Boom(), live=False)
    assert res.items_seen == 0
