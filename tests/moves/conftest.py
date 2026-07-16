"""Scripted-completion fixtures for the moves-agent tests (mirrors dossier)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from frontier_intel.storage import connect


@pytest.fixture
def conn(tmp_path):
    return connect(tmp_path / "t.sqlite")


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
