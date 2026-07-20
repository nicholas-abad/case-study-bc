"""[PURE] JSON-schema sanitizer for the LiteLLM -> Anthropic path.

Why this exists (verified on litellm==1.92.0 before writing a line): LiteLLM
routes our Anthropic models through the forced-tool-call path and forwards
pydantic-generated schemas VERBATIM — including `minimum`/`maximum` from
ge/le fields, which Anthropic's API rejects ("For 'integer' type, properties
maximum, minimum are not supported"). The upstream fix (litellm PR #21366)
was never merged. So we strip unsupported constraints ourselves before the
schema leaves our code, and enforce those same constraints CLIENT-SIDE via
pydantic's model_validate_json on the response — nothing is lost, the wire
schema just stays within what Anthropic accepts.

tests/llm/test_litellm_contract.py round-trips every task schema through
LiteLLM's actual transformation and asserts no forbidden key survives; it is
the gate for any litellm version bump.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

# Constraints Anthropic's structured-output/tool schemas reject. Enforcement
# moves client-side (pydantic validates the parsed response against the
# ORIGINAL model, ge/le and length bounds included).
UNSUPPORTED_KEYS = frozenset(
    {
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "multipleOf",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "uniqueItems",
        "pattern",
    }
)


def sanitize_schema(node: Any) -> Any:
    """Recursively drop unsupported constraint keys; never mutates the input.

    Also closes every object (`additionalProperties: false`): OpenAI's strict
    structured-output mode REQUIRES it (a 400 otherwise), and Anthropic/Gemini
    accept it — so the one sanitized schema works across all three juror vendors.
    """
    if isinstance(node, dict):
        out = {k: sanitize_schema(v) for k, v in node.items() if k not in UNSUPPORTED_KEYS}
        is_object = out.get("type") == "object" or "properties" in out
        if is_object and "additionalProperties" not in out:
            out["additionalProperties"] = False
        return out
    if isinstance(node, list):
        return [sanitize_schema(v) for v in node]
    return node


def response_format_for(schema: type[BaseModel]) -> dict:
    """OpenAI-shape response_format dict LiteLLM accepts, pre-sanitized."""
    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema.__name__,
            "schema": sanitize_schema(schema.model_json_schema()),
            "strict": True,
        },
    }
