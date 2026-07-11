"""HF client against httpx.MockTransport: pagination, error taxonomy, guards.

These behaviors are the adversarially-reviewed core of the adapter and were
previously untested (PR #2 review)."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from frontier_intel.ingestion.huggingface import client as client_mod
from frontier_intel.ingestion.huggingface.client import HFPapersClient

DAY = date(2026, 1, 5)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr("frontier_intel.ingestion.throttle.time.sleep", lambda _s: None)


def make_client(tmp_path, pages_by_p=None, responses=None):
    """Either page-keyed 200 bodies (pages_by_p) or an ordered response list."""
    calls = {"n": 0, "params": []}

    def handler(request):
        calls["n"] += 1
        calls["params"].append(dict(request.url.params))
        if responses is not None:
            idx = min(calls["n"] - 1, len(responses) - 1)
            status, body = responses[idx]
            return httpx.Response(status, content=body)
        p = int(request.url.params.get("p", 0))
        body = pages_by_p.get(p, b"[]")
        # Reproduce the live decoy: a rel="next" Link header appears even on
        # the FINAL non-empty page — termination must ignore it.
        return httpx.Response(200, content=body, headers={"Link": '<x?p=99>; rel="next"'})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    return HFPapersClient(raw_dir=tmp_path / "raw", http=http), calls


def page_body(pid="2312.00752"):
    return json.dumps([{"paper": {"id": pid, "upvotes": 1}, "numComments": 0}]).encode()


def test_paginates_until_empty_ignoring_link_header(tmp_path):
    client, calls = make_client(
        tmp_path, pages_by_p={0: page_body("2312.00752"), 1: page_body("2111.00396")}
    )
    pages = client.fetch_day(DAY)
    assert pages is not None and [p.page for p in pages] == [0, 1]
    assert calls["n"] == 3  # p=0, p=1, p=2 (empty terminator)
    for p in pages:
        assert p.path.exists()  # persisted before return, path handed back


def test_400_is_permanent_and_does_not_open_circuit(tmp_path):
    client, calls = make_client(tmp_path, responses=[(400, b'{"error":"future"}')])
    assert client.fetch_day(DAY) is None
    assert calls["n"] == 1  # no retries
    assert client.throttle.circuit_open is False
    assert client.throttle._consecutive_failures == 0  # touched neither side


def test_429_feeds_backoff_and_retries(tmp_path):
    client, calls = make_client(tmp_path, responses=[(429, b""), (200, b"[]")])
    assert client.fetch_day(DAY) == []
    assert calls["n"] == 2


def test_non_list_json_fails_fast(tmp_path):
    client, calls = make_client(tmp_path, responses=[(200, b'{"error": "shape"}')])
    assert client.fetch_day(DAY) is None
    assert calls["n"] == 1  # no pagination of garbage


def test_max_pages_runaway_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(client_mod, "MAX_PAGES", 3)
    client, calls = make_client(
        tmp_path, pages_by_p={0: page_body(), 1: page_body(), 2: page_body(), 3: page_body()}
    )
    assert client.fetch_day(DAY) is None  # never saw []; refuses to pretend
    assert calls["n"] == 3
