"""LiteLLM contract test — THE GATE FOR ANY litellm VERSION BUMP.

LiteLLM is a translation layer, and translation layers drift: on 1.92.0 it
routes Anthropic models through the forced-tool-call path and forwards
pydantic constraint keys (minimum/maximum from ge/le) that Anthropic's API
rejects — the upstream fix (PR #21366) was never merged. Our sanitizer
compensates. This test round-trips EVERY task schema, as the client actually
sends it, through LiteLLM's real Anthropic transformation and asserts:

  1. no unsupported constraint key survives into the outgoing request;
  2. the transformation actually engaged structured output (a schema is
     present in the mapped params) rather than silently dropping it;
  3. LiteLLM's registry knows every routed model and confirms
     response-schema support for it.

If a litellm upgrade breaks any of these, the bump is rejected — that is
this file's job.
"""

from __future__ import annotations

import json

import litellm
import pytest
from litellm.llms.anthropic.chat.transformation import AnthropicConfig

from frontier_intel.extraction.schemas import (
    AiTeamMateriality,
    ClaimExtraction,
    ClusterName,
    ClusterSplit,
    InvestmentMateriality,
    TechniqueClassification,
)
from frontier_intel.llm.router import ROUTES
from frontier_intel.llm.sanitize import UNSUPPORTED_KEYS, response_format_for

TASK_SCHEMAS = [
    ClaimExtraction,
    TechniqueClassification,
    ClusterSplit,
    ClusterName,
    InvestmentMateriality,
    AiTeamMateriality,
]

ANTHROPIC_MODELS = sorted({m for m in ROUTES.values() if m.startswith("anthropic/")})


@pytest.mark.parametrize("schema", TASK_SCHEMAS, ids=lambda s: s.__name__)
@pytest.mark.parametrize("model", ANTHROPIC_MODELS)
def test_outgoing_request_carries_no_unsupported_constraints(schema, model):
    mapped = AnthropicConfig().map_openai_params(
        non_default_params={
            "response_format": response_format_for(schema),
            "max_tokens": 2048,
        },
        optional_params={},
        model=model.removeprefix("anthropic/"),
        drop_params=False,
    )
    wire = json.dumps(mapped, default=str)
    for key in UNSUPPORTED_KEYS:
        assert f'"{key}"' not in wire, (
            f"{schema.__name__} -> {model}: '{key}' reached the outgoing request; "
            "litellm's transformation changed — re-verify the sanitizer"
        )


@pytest.mark.parametrize("model", ANTHROPIC_MODELS)
def test_structured_output_actually_engaged(model):
    """Guard against LiteLLM silently dropping response_format for a model."""
    mapped = AnthropicConfig().map_openai_params(
        non_default_params={
            "response_format": response_format_for(InvestmentMateriality),
            "max_tokens": 512,
        },
        optional_params={},
        model=model.removeprefix("anthropic/"),
        drop_params=False,
    )
    wire = json.dumps(mapped, default=str)
    # tool-call path ("json_tool_call") or native structured output — either
    # is fine, but the schema fields must be present somewhere.
    assert '"score"' in wire and '"verdict"' in wire, (
        f"{model}: response_format was dropped by the transformation"
    )


@pytest.mark.parametrize("model", sorted(set(ROUTES.values())))
def test_registry_knows_every_routed_model(model):
    # NOTE: for anthropic/* ids litellm.supports_response_schema returns True
    # even for a nonexistent model string, so this does NOT catch a typo'd
    # Anthropic id (that only fails live). It confirms the family supports
    # structured output; the outbound-schema test above is the real gate.
    assert litellm.supports_response_schema(model), (
        f"{model}: litellm reports no response-schema support for this family"
    )
