"""Org X posts lane: parse, handle config, dry-run costs nothing, live persists."""

from __future__ import annotations

import pytest

from frontier_intel.ingestion.x.client import COST_PER_POST, XBudgetError, XClient
from frontier_intel.ingestion.x.org_pipeline import estimate, ingest_org_posts, org_handles
from frontier_intel.ingestion.x.parse import parse_posts
from frontier_intel.storage import connect


def test_parse_posts_reads_content_and_metrics():
    resp = {
        "data": [
            {"id": "190001", "text": "Introducing DeepSeek-V4",
             "created_at": "2026-07-01T09:00:00.000Z",
             "public_metrics": {"like_count": 5000, "retweet_count": 1200}},
            {"id": "190002", "text": ""},  # empty text -> skipped
            "garbage",  # non-dict -> skipped
        ]
    }
    posts = parse_posts(resp)
    assert len(posts) == 1
    p = posts[0]
    assert p.post_id == "190001" and "DeepSeek-V4" in p.text
    assert p.likes == 5000 and p.reposts == 1200


def test_org_handles_dedupe_shared_account():
    orgs = org_handles()  # real config/registry.yaml
    handles = [o.handle for o in orgs]
    assert len(handles) == len(set(handles))  # meta/meta_fair share AIatMeta -> one entry
    assert "openai" in handles and "deepseek_ai" in handles
    # DeepSeek's blog is null — X is its only official channel; this lane must cover it
    assert any(o.lab_key == "deepseek" for o in orgs)


def test_dry_run_calls_nothing_and_estimates(tmp_path):
    conn = connect(tmp_path / "t.sqlite")

    class Boom:  # any call = the dry-run leaked a network call
        def __getattr__(self, name):
            raise AssertionError("dry run must not touch the client")

    res = ingest_org_posts(conn, client=Boom(), live=False)
    assert res.items_seen == 0 and res.errors == 0
    est = estimate(conn, org_handles(), 20)
    assert 0.5 < est < 2.0  # ~8 ids + 8x20 posts ~= $0.88 — sane, inside the ceiling


class _FakeX:
    """Scripted client: one id-lookup batch, then a timeline per org."""

    spent_usd = 0.19

    def lookup_users(self, handles):
        return {
            "data": [
                {"id": f"id-{h}", "username": h, "public_metrics": {"followers_count": 1}}
                for h in handles
            ]
        }

    def user_tweets(self, user_id, *, max_results=20, since_id=None):
        return {
            "data": [
                {"id": "42", "text": f"announcement from {user_id}",
                 "created_at": "2026-07-01T00:00:00.000Z",
                 "public_metrics": {"like_count": 1, "retweet_count": 0}}
            ]
        }

    def close(self):
        pass


def test_live_persists_and_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "test-token")
    conn = connect(tmp_path / "t.sqlite")
    res = ingest_org_posts(conn, client=_FakeX(), live=True)
    n_orgs = len(org_handles())
    assert res.errors == 0 and res.items_seen == n_orgs  # one post per org
    # ids cached for the next run; posts attributed to labs
    ids = conn.execute(
        "SELECT COUNT(*) FROM x_user_metrics WHERE user_id IS NOT NULL"
    ).fetchone()[0]
    assert ids == n_orgs
    row = conn.execute("SELECT lab_key, handle, text FROM x_posts LIMIT 1").fetchone()
    assert row["lab_key"] and row["handle"]
    # same post ids -> INSERT OR IGNORE -> nothing new
    res2 = ingest_org_posts(conn, client=_FakeX(), live=True)
    assert res2.items_new == 0


def test_user_tweets_budget_fail_closed(monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "test-token")
    c = XClient(ceiling_usd=0.05)  # 20 posts worst-case = $0.10 > ceiling
    with pytest.raises(XBudgetError):
        c.user_tweets("123", max_results=20)
    assert c.spent_usd == 0.0  # nothing charged on the refused call
    assert COST_PER_POST == 0.005  # the sizing the plan/estimates are built on