"""Fake Anthropic client for the REAL LLMCaller (ledger, budget, grounding)
with zero network. Mirrors the messages.create surface the client actually
uses: a Message-shaped response with content blocks, stop_reason, usage, and
_request_id — so tests can produce truncated/refused shapes the way the real
API does (mock fidelity was a review finding; parse()-shaped fakes hid dead
branches).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from frontier_intel.storage import connect


class FakeResponse:
    def __init__(
        self,
        parsed: BaseModel | None = None,
        stop_reason: str = "end_turn",
        text: str | None = None,
        input_tokens: int = 1000,
        output_tokens: int = 200,
    ):
        if text is None:
            text = parsed.model_dump_json() if parsed is not None else ""
        self.content = [SimpleNamespace(type="text", text=text)]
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
            def create(self, **kwargs):
                outer.calls.append(kwargs)
                return handler(**kwargs)

        self.messages = _Messages()


def schema_title(kwargs: dict) -> str:
    """Dispatch key for handlers: the pydantic class name in output_config."""
    return kwargs["output_config"]["format"]["schema"]["title"]


@pytest.fixture
def conn(tmp_path):
    return connect(tmp_path / "test.sqlite")
