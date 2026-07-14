"""Seeded DB + scripted-completion fixtures for the dossier agent tests."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from frontier_intel.dossier.tools import ToolContext
from frontier_intel.extraction.value_chain import load_value_chain
from frontier_intel.storage import connect

RUN = "2026-07-13T05:55:18Z"
P1, P2 = "2301.00001", "2301.00002"


def _seed(conn):
    now = "2026-07-13T00:00:00Z"
    conn.execute(
        "INSERT INTO llm_runs (id, task, subject_id, model, prompt_version, status, created_at)"
        " VALUES (1, 'x', 's', 'm', 'v2', 'ok', ?)",
        (now,),
    )
    for pid, title in ((P1, "Mamba"), (P2, "RWKV")):
        conn.execute(
            "INSERT INTO papers (arxiv_id, title, abstract, primary_category, categories,"
            " published_at, retrieved_at) VALUES (?, ?, 'an abstract', 'cs.LG', 'cs.LG', ?, ?)",
            (pid, title, now, now),
        )
        conn.execute(
            "INSERT INTO bursts (paper_id, detector, channel, fire_week, fire_date, run_at)"
            " VALUES (?, 'd', 's2', 1, ?, ?)",
            (pid, now, now),
        )
        conn.execute(
            "INSERT INTO burst_clusters (run_at, cluster_key, paper_id) VALUES (?, 'A', ?)",
            (RUN, pid),
        )
    conn.execute(
        "INSERT INTO cluster_names (run_at, cluster_key, prompt_version, run_id, name, summary,"
        " observed_at) VALUES (?, 'A', 'v2', 1, 'Efficient architectures', 'sub-quadratic', ?)",
        (RUN, now),
    )
    for persona, score, verdict in (("investment", 4, "thesis-relevant"), ("ai_team", 3, "adopt")):
        conn.execute(
            "INSERT INTO cluster_materiality (run_at, cluster_key, persona, prompt_version,"
            " run_id, score, verdict, rationale, observed_at)"
            " VALUES (?, 'A', ?, 'v2', 1, ?, ?, 'why', ?)",
            (RUN, persona, score, verdict, now),
        )
    # grounded claims with KNOWN ids (1,2 on P1); id 3 ungrounded on P1
    claims = [
        (1, P1, "contribution", "Introduces selective scan.", "we introduce a selective scan", 1),
        (2, P1, "result", "2x faster inference.", "we observe a 2x speedup", 1),
        (3, P1, "result", "HALLUCINATED", "not in source", 0),
    ]
    for cid, pid, ctype, ctext, span, grounded in claims:
        conn.execute(
            "INSERT INTO claims (id, paper_id, run_id, prompt_version, claim_type, claim_text,"
            " span_text, source_doc_hash, grounded, observed_at)"
            " VALUES (?, ?, 1, 'v2', ?, ?, ?, 'h', ?, ?)",
            (cid, pid, ctype, ctext, span, grounded, now),
        )
    conn.execute(
        "INSERT INTO paper_techniques (paper_id, prompt_version, run_id, technique, confidence,"
        " observed_at) VALUES (?, 'v1', 1, 'efficient_architectures', 'high', ?)",
        (P1, now),
    )
    conn.commit()


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "t.sqlite")
    _seed(c)
    return c


@pytest.fixture
def ctx(conn):
    return ToolContext(conn=conn, run_at=RUN, target_cluster_key="A", families=load_value_chain())


# --- scripted-completion helpers -------------------------------------------


def tool_call(call_id: str, name: str, args: dict) -> SimpleNamespace:
    return SimpleNamespace(
        id=call_id,
        type="function",
        function=SimpleNamespace(name=name, arguments=json.dumps(args)),
    )


def response(*, tool_calls=None, content=None) -> SimpleNamespace:
    return SimpleNamespace(
        id="resp",
        choices=[
            SimpleNamespace(
                finish_reason="tool_calls" if tool_calls else "stop",
                message=SimpleNamespace(content=content, tool_calls=tool_calls),
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=800,
            completion_tokens=150,
            cache_creation_input_tokens=0,
            cache_read_input_tokens=0,
            prompt_tokens_details=None,
        ),
    )


class Scripted:
    """litellm.completion stand-in that returns queued responses in order."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls: list[dict] = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)
