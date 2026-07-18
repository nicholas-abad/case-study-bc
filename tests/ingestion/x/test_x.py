"""X API user-lookup parsing + client budget guard (mocked; no live calls)."""

from __future__ import annotations

import httpx
import pytest

from frontier_intel.ingestion.x.client import XBudgetError, XClient
from frontier_intel.ingestion.x.parse import not_found, parse_users

# A faithful slice of a GET /2/users/by response.
RESP = {
    "data": [
        {
            "id": "33836629",
            "username": "ibab_ml",
            "name": "Igor Babuschkin",
            "verified": True,
            "public_metrics": {
                "followers_count": 52000,
                "following_count": 300,
                "tweet_count": 1200,
                "listed_count": 480,
            },
        },
        {
            "id": "44196397",
            "username": "elonmusk",
            "name": "Elon Musk",
            "public_metrics": {"followers_count": 200000000, "following_count": 900,
                               "tweet_count": 60000, "listed_count": 150000},
        },
    ],
    "errors": [{"value": "deletedhandle", "detail": "Could not find user"}],
}


def test_parse_users_extracts_metrics_and_folds_handle():
    profiles = parse_users(RESP)
    assert [p.handle for p in profiles] == ["ibab_ml", "elonmusk"]
    ibab = profiles[0]
    assert ibab.followers == 52000 and ibab.listed == 480 and ibab.verified is True
    assert profiles[1].verified is False  # missing 'verified' -> False, not crash


def test_not_found_surfaced():
    assert not_found(RESP) == ["deletedhandle"]


def test_parse_handles_empty_and_missing_metrics():
    assert parse_users({}) == []
    p = parse_users({"data": [{"username": "x", "id": "1"}]})[0]
    assert p.followers is None  # no public_metrics -> None, no crash


def test_client_refuses_without_token(monkeypatch):
    # force a genuinely tokenless env: the CLI's load_dotenv() can leak a real
    # X_BEARER_TOKEN into the test process, so delete it explicitly here.
    monkeypatch.delenv("X_BEARER_TOKEN", raising=False)
    c = XClient(bearer_token=None)
    with pytest.raises(XBudgetError, match="X_BEARER_TOKEN"):
        c.lookup_users(["ibab_ml"])


def test_client_enforces_ceiling_before_calling():
    # ceiling below one lookup -> refuse, and never touch the network
    c = XClient(bearer_token="fake", ceiling_usd=0.0)
    with pytest.raises(XBudgetError, match="exceed ceiling"):
        c.lookup_users(["ibab_ml"])


def test_client_batches_and_counts_spend():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/2/users/by"
        assert "public_metrics" in req.url.params["user.fields"]
        assert req.headers["Authorization"] == "Bearer fake"
        return httpx.Response(200, json=RESP)

    c = XClient(bearer_token="fake", http=httpx.Client(transport=httpx.MockTransport(handler)))
    resp = c.lookup_users(["ibab_ml", "elonmusk"])
    assert len(parse_users(resp)) == 2
    assert c.spent_usd == pytest.approx(0.02)  # 2 x $0.010


def test_cost_estimate():
    assert XClient.estimate_cost(16) == pytest.approx(0.16)


# --- page extraction (reusable X-handle extractor) ---------------------------

def test_extract_x_handles_from_urls_only():
    from frontier_intel.ingestion.x.extract import extract_x_handles

    html = '''
      <a href="https://x.com/ylecun">Twitter</a>
      <a href="https://twitter.com/karpathy?lang=en">follow</a>
      <a href="https://x.com/intent/tweet?text=hi">Share on X</a>   <!-- reserved -->
      <a href="https://x.com/home">home</a>                          <!-- reserved -->
      email me at joe@example.com                                    <!-- not a handle -->
    '''
    assert extract_x_handles(html) == ["ylecun", "karpathy"]  # reserved + email excluded


def test_extract_dedupes_and_folds_case():
    from frontier_intel.ingestion.x.extract import extract_x_handles

    assert extract_x_handles("x.com/YLeCun and again twitter.com/ylecun") == ["ylecun"]


def test_extract_empty_and_none():
    from frontier_intel.ingestion.x.extract import extract_x_handles

    assert extract_x_handles("") == [] and extract_x_handles(None) == []
