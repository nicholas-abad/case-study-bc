"""Fake LiteLLM completion: exercises the REAL LLMCaller (ledger, budget,
grounding) with zero network. The handler receives completion kwargs and
returns a fake in LiteLLM's OpenAI shape — dispatch on
kwargs['response_format']['json_schema']['name'] to fake per-task outputs.
Shapes mirror what litellm.completion actually returns (finish_reason,
message.content JSON string, prompt/completion token usage) so tests can
produce truncated/refused responses the way the real path does.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from frontier_intel.storage import connect


def fake_response(
    parsed: BaseModel | None = None,
    finish_reason: str = "stop",
    content: str | None = None,
    input_tokens: int = 1000,
    output_tokens: int = 200,
) -> SimpleNamespace:
    """OpenAI-shaped response: content is a JSON string, as LiteLLM returns."""
    if content is None:
        content = parsed.model_dump_json() if parsed is not None else ""
    return SimpleNamespace(
        id="resp_fake_123",
        choices=[
            SimpleNamespace(
                finish_reason=finish_reason,
                message=SimpleNamespace(content=content),
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=input_tokens,
            completion_tokens=output_tokens,
            cache_creation_input_tokens=0,
            cache_read_input_tokens=0,
            prompt_tokens_details=None,
        ),
    )


class FakeCompletion:
    """Callable with litellm.completion's signature; records every call."""

    def __init__(self, handler):
        self.calls: list[dict] = []
        self._handler = handler

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return self._handler(**kwargs)


def schema_name(kwargs: dict) -> str:
    """Dispatch key for handlers: the pydantic class name in response_format."""
    return kwargs["response_format"]["json_schema"]["name"]


@pytest.fixture
def conn(tmp_path):
    return connect(tmp_path / "test.sqlite")
