"""Fake Anthropic client: exercises the REAL LLMCaller (ledger, budget,
grounding) with zero network. Handler receives the parse() kwargs and returns
a FakeResponse — dispatch on kwargs['output_format'] to fake per-task shapes.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from frontier_intel.storage import connect


class FakeResponse:
    def __init__(
        self,
        parsed_output,
        stop_reason: str = "end_turn",
        input_tokens: int = 1000,
        output_tokens: int = 200,
    ):
        self.parsed_output = parsed_output
        self.stop_reason = stop_reason
        self.usage = SimpleNamespace(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_input_tokens=0,
            cache_read_input_tokens=0,
        )
        self._request_id = "req_fake_123"


class FakeAnthropic:
    def __init__(self, handler):
        self.calls: list[dict] = []
        outer = self

        class _Messages:
            def parse(self, **kwargs):
                outer.calls.append(kwargs)
                return handler(**kwargs)

        self.messages = _Messages()


@pytest.fixture
def conn(tmp_path):
    return connect(tmp_path / "test.sqlite")
