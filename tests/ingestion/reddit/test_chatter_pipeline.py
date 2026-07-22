"""reddit_chatter pipeline: a fake client feeds the REAL Daya Guo thread title;
the departure detector must stage an unverified lead (destination unknown,
from_org from the register). Proves detection independent of live Reddit access
(which 403s datacenter IPs — the lane uses the OAuth API in production)."""

from __future__ import annotations

from frontier_intel.ingestion.reddit.chatter_pipeline import ingest_reddit_chatter
from frontier_intel.registry.leads import load_leads
from frontier_intel.storage import connect

# a faithful Reddit search hit for the real r/LocalLLaMA thread
DAYA_HIT = {
    "title": "DeepSeek Core Researcher Daya Guo Rumored to Have Left",
    "permalink": "/r/LocalLLaMA/comments/1rzu7rc/deepseek_daya_guo_rumored_to_have_left/",
    "score": 640,
    "num_comments": 210,
    "created_utc": 1_784_000_000,
}


class FakeRedditClient:
    def __init__(self, hits):
        self._hits = hits

    def search(self, query, *, subreddit="LocalLLaMA", limit=15):
        return self._hits  # register-gated in the detector, so return regardless

    def close(self):
        pass


def _seed(tmp_path):
    conn = connect(tmp_path / "r.sqlite")
    conn.execute(
        "INSERT INTO entities (id, kind, canonical_name, origin, first_seen) "
        "VALUES (1,'person','daya guo','seed','2026-01-01')"
    )
    conn.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, updated_at) VALUES (1,'deepseek','t')"
    )
    conn.commit()
    return conn


def test_detects_daya_guo_departure_rumor(tmp_path):
    conn = _seed(tmp_path)
    res = ingest_reddit_chatter(
        conn, client=FakeRedditClient([DAYA_HIT]), names=["daya guo"]
    )
    assert res.source == "reddit_chatter" and res.items_new == 1
    leads = load_leads(conn, status="unverified")
    assert len(leads) == 1
    lead = leads[0]
    assert lead["person"] == "daya guo"
    assert lead["to_org"] == "departed"      # destination unknown (a flight signal)
    assert lead["from_org"] == "deepseek"    # origin from the register
    assert lead["status"] == "unverified"    # a RUMOR, never asserted as fact
    assert "1rzu7rc" in lead["evidence_url"]  # cited to the thread


def test_client_none_records_error_not_crash(tmp_path):
    conn = _seed(tmp_path)

    class Dead:
        def search(self, *a, **k):
            return None  # no creds / 403 -> graceful

        def close(self):
            pass

    res = ingest_reddit_chatter(conn, client=Dead(), names=["daya guo"])
    assert res.errors == 1 and res.items_new == 0
