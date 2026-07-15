"""S2 client against httpx.MockTransport — the race-sensitive acquisition
path had zero coverage (PR #4 review): cap arithmetic, shrinking final page,
completion sentinels, resumability checks."""

from __future__ import annotations

import json

import httpx
import pytest

from frontier_intel.ingestion.semanticscholar.client import (
    PAGE_LIMIT,
    S2Client,
    pages_look_complete,
)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(
        "frontier_intel.ingestion.semanticscholar.client.time.sleep", lambda s: None
    )


def make_client(tmp_path, pages_by_offset):
    """pages_by_offset: offset -> list of citation items (dict)."""
    calls = {"params": []}

    def handler(request):
        params = dict(request.url.params)
        calls["params"].append(params)
        offset = int(params.get("offset", 0))
        items = pages_by_offset.get(offset, [])
        return httpx.Response(200, content=json.dumps({"data": items}).encode())

    http = httpx.Client(transport=httpx.MockTransport(handler))
    return S2Client(raw_dir=tmp_path / "s2", http=http), calls


def item(i):
    return {"citingPaper": {"externalIds": {"ArXiv": f"2401.{i:05d}"}}}


def test_two_page_paper_terminates_on_short_page(tmp_path):
    client, calls = make_client(
        tmp_path, {0: [item(i) for i in range(PAGE_LIMIT)], PAGE_LIMIT: [item(1)]}
    )
    pages = client.fetch_all_citations("2312.00752")
    assert [p.offset for p in pages] == [0, PAGE_LIMIT]
    assert len(calls["params"]) == 2  # short second page terminates, no third call


def test_offset_cap_final_page_shrinks_to_999(tmp_path):
    # every page full -> the loop must request offset 9000 with limit 999
    # and stop (offset+limit strictly < 10000). This exact arithmetic
    # dropped DPO's tail once (commit 975e345).
    full = [item(i) for i in range(PAGE_LIMIT)]
    pages_by_offset = {o: full for o in range(0, 9000, 1000)}
    pages_by_offset[9000] = [item(i) for i in range(999)]
    client, calls = make_client(tmp_path, pages_by_offset)
    pages = client.fetch_all_citations("2305.18290")
    last_call = calls["params"][-1]
    assert (int(last_call["offset"]), int(last_call["limit"])) == (9000, 999)
    assert sum(len(p.items) for p in pages) == 9 * PAGE_LIMIT + 999


def test_zero_citation_paper_persists_completion_sentinel(tmp_path):
    """No sentinel meant zero-citation papers were re-fetched on every run,
    forever (PR #4 review, critical 3)."""
    client, _ = make_client(tmp_path, {})  # empty first page
    pages = client.fetch_all_citations("2404.99999")
    assert pages == []
    on_disk = list((tmp_path / "s2").glob("2404.99999.citations.o*.json"))
    assert len(on_disk) == 1  # the empty page IS the sentinel
    assert pages_look_complete(on_disk) is True


def test_pages_look_complete_semantics(tmp_path):
    d = tmp_path / "s2"
    d.mkdir()
    full = json.dumps({"data": [item(i) for i in range(PAGE_LIMIT)]}).encode()
    short = json.dumps({"data": [item(1)]}).encode()
    (d / "x.citations.o0.aaa.json").write_bytes(full)
    assert pages_look_complete(list(d.glob("x.*"))) is False  # full last page = interrupted
    (d / "x.citations.o1000.bbb.json").write_bytes(short)
    assert pages_look_complete(list(d.glob("x.*"))) is True
    assert pages_look_complete([]) is False
