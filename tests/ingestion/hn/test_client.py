"""HN client against httpx.MockTransport: retry taxonomy, cap flag, shape guards.

These behaviors are the adversarially-reviewed core of the adapter and were
previously untested (PR #2 review)."""

from __future__ import annotations

import json

import httpx
import pytest

from frontier_intel.ingestion.hn.client import HITS_PER_PAGE, HNClient


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("frontier_intel.ingestion.throttle.time.sleep", lambda _s: None)


def make_client(responses):
    """Client whose transport pops canned (status, body) responses in order."""
    calls = {"n": 0}

    def handler(request):
        idx = min(calls["n"], len(responses) - 1)
        calls["n"] += 1
        status, body = responses[idx]
        return httpx.Response(status, content=body)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    return HNClient(http=http), calls


def hits_body(n=2):
    return json.dumps({"hits": [{"objectID": str(i)} for i in range(n)]}).encode()


def test_success_returns_hits_not_truncated():
    client, calls = make_client([(200, hits_body(3))])
    day = client.fetch_day(0, 86400)
    assert day is not None and len(day.hits) == 3 and day.truncated is False
    assert calls["n"] == 1


def test_at_cap_flags_truncated():
    client, _ = make_client([(200, hits_body(HITS_PER_PAGE))])
    day = client.fetch_day(0, 86400)
    assert day is not None and day.truncated is True


def test_permanent_4xx_no_retry():
    client, calls = make_client([(400, b"bad request")])
    assert client.fetch_day(0, 86400) is None
    assert calls["n"] == 1  # no retry on permanent 4xx


def test_429_retries_with_backoff_then_succeeds():
    client, calls = make_client([(429, b""), (200, hits_body(1))])
    day = client.fetch_day(0, 86400)
    assert day is not None and len(day.hits) == 1
    assert calls["n"] == 2  # 429 fed the retry path, not the permanent path


def test_5xx_exhausts_retries():
    client, calls = make_client([(503, b"")])
    assert client.fetch_day(0, 86400) is None
    assert calls["n"] == 3


def test_non_dict_json_is_retried_not_crashed():
    client, calls = make_client([(200, b'["not", "a", "dict"]'), (200, hits_body(1))])
    day = client.fetch_day(0, 86400)
    assert day is not None and len(day.hits) == 1
    assert calls["n"] == 2
