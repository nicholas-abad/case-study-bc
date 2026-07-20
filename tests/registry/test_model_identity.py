"""Canonical model-identity crosswalk: HF ids and OpenRouter slugs -> one key."""

from __future__ import annotations

import pytest

from frontier_intel.registry.model_identity import canonical_key, lab_of


@pytest.mark.parametrize(
    "hf_id, or_slug, expected",
    [
        ("deepseek-ai/DeepSeek-R1", "deepseek/deepseek-r1", "deepseek-r1"),
        # DeepSeek-V3's OR slug has a 'chat' infix the fallback can't bridge -> curated.
        ("deepseek-ai/DeepSeek-V3", "deepseek/deepseek-chat-v3", "deepseek-v3"),
        ("Qwen/Qwen2.5-72B-Instruct", "qwen/qwen-2.5-72b-instruct", "qwen2.5-72b-instruct"),
        ("meta-llama/Llama-3.3-70B-Instruct", "meta-llama/llama-3.3-70b-instruct",
         "llama-3.3-70b-instruct"),
        ("google/gemma-2-27b-it", "google/gemma-2-27b-it", "gemma-2-27b-it"),
        # Mixtral's HF id carries a -v0.1 suffix the OR slug drops -> curated.
        ("mistralai/Mixtral-8x7B-Instruct-v0.1", "mistralai/mixtral-8x7b-instruct",
         "mixtral-8x7b-instruct"),
    ],
)
def test_hf_and_or_resolve_to_same_key(hf_id, or_slug, expected):
    assert canonical_key(hf_id) == expected
    assert canonical_key(or_slug) == expected


def test_qwen_version_variants_collide_via_fallback():
    # Even without curation these fold together (separators collapsed, dots dropped).
    assert canonical_key("Qwen2.5") == canonical_key("qwen-2.5")


def test_unknown_gets_stable_nonnull_fallback():
    # A model we don't hold an HF card for still gets a stable same-source key.
    k1 = canonical_key("deepseek/deepseek-v4-pro")
    k2 = canonical_key("deepseek/deepseek-v4-pro-2026-07-01".split("-2026")[0])
    assert k1 and k1 == k2 == "deepseekv4pro"
    assert canonical_key("") is None
    assert canonical_key(None) is None


def test_system_card_title_resolves_to_usage_slug():
    # closed-lab cards are titled, not slugged; the alias bridges title <-> usage series
    assert canonical_key("GPT-4o System Card") == canonical_key("openai/gpt-4o") == "gpt-4o"
    assert canonical_key("OpenAI GPT-5 System Card") == canonical_key("openai/gpt-5") == "gpt-5"


def test_lab_of_maps_vendor_and_curated():
    assert lab_of("x-ai/grok-4.5") == "xai"  # OR vendor naming
    assert lab_of("google/gemini-3-flash-preview") == "google_deepmind"
    assert lab_of("meta-llama/llama-3.3-70b-instruct") == "meta_fair"
    assert lab_of("deepseek-ai/DeepSeek-R1") == "deepseek"  # HF naming, curated
    assert lab_of("moonshotai/kimi-k3") is None  # outside our labs
