"""[PURE] Canonical model identity — crosswalk HF ids <-> OpenRouter slugs.

HuggingFace ids (``deepseek-ai/DeepSeek-R1``) and OpenRouter permaslugs
(``deepseek/deepseek-r1``) name the same model differently — org prefix, case,
and quirks like DeepSeek-V3's ``chat`` infix or Mixtral's version suffix. To
rank-aggregate adoption across BOTH sources we need ONE key per model.

A normalized fallback pairs the easy cases (Qwen/Llama/Gemma line up once
separators are collapsed); a small CURATED table (``CANON``) pins the ones the
fallback can't (DeepSeek-V3's ``chat``, Mixtral's ``-v0.1``). CANON is
intentionally scoped to the flagship models we hold HF model-cards for — the
only place the OpenRouter+HF aggregate can actually fire. Everything else falls
back to a stable normalized self-key, so same-source ranking still works even
when cross-source pairing can't be proven.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CanonModel:
    canonical_key: str
    lab_key: str
    hf_ids: tuple[str, ...] = ()
    openrouter_slugs: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()  # other names for the same model (e.g. system-card titles)


# Curated crosswalk — one entry per flagship we hold an HF card for (see
# ingestion/modelcard/pipeline.py:LAB_HF_MODELS). Each lists the HF id(s) and the
# OpenRouter base slug(s) that denote the same model, so both resolve to one key.
CANON: tuple[CanonModel, ...] = (
    CanonModel(
        "deepseek-r1", "deepseek",
        ("deepseek-ai/DeepSeek-R1",),
        ("deepseek/deepseek-r1", "deepseek/deepseek-r1-0528"),
    ),
    CanonModel(
        "deepseek-v3", "deepseek",
        ("deepseek-ai/DeepSeek-V3",),
        (
            "deepseek/deepseek-chat-v3",
            "deepseek/deepseek-chat-v3-0324",
            "deepseek/deepseek-chat-v3.1",
        ),
    ),
    CanonModel(
        "qwen2.5-72b-instruct", "qwen",
        ("Qwen/Qwen2.5-72B-Instruct",),
        ("qwen/qwen-2.5-72b-instruct",),
    ),
    CanonModel(
        "mixtral-8x7b-instruct", "mistral",
        ("mistralai/Mixtral-8x7B-Instruct-v0.1",),
        ("mistralai/mixtral-8x7b-instruct",),
    ),
    CanonModel(
        "mistral-7b-instruct", "mistral",
        ("mistralai/Mistral-7B-Instruct-v0.3",),
        ("mistralai/mistral-7b-instruct",),
    ),
    CanonModel(
        "llama-3.3-70b-instruct", "meta_fair",
        ("meta-llama/Llama-3.3-70B-Instruct",),
        ("meta-llama/llama-3.3-70b-instruct",),
    ),
    CanonModel(
        "gemma-2-27b-it", "google_deepmind",
        ("google/gemma-2-27b-it",),
        ("google/gemma-2-27b-it",),
    ),
    CanonModel(
        "gpt-oss-120b", "openai",
        ("openai/gpt-oss-120b",),
        ("openai/gpt-oss-120b",),
    ),
    # Closed-lab flagships: no HF id; the alias is the system-card TITLE as stored in
    # model_cards.model, so a card resolves to the same key as its usage-series slug —
    # this is what lets adoption credit reach closed-lab builders.
    CanonModel(
        "gpt-4o", "openai",
        (),
        ("openai/gpt-4o",),
        aliases=("GPT-4o System Card",),
    ),
    CanonModel(
        "o1", "openai",
        (),
        ("openai/o1",),
        aliases=("OpenAI o1 System Card",),
    ),
    CanonModel(
        "gpt-5", "openai",
        (),
        ("openai/gpt-5",),
        aliases=("OpenAI GPT-5 System Card",),
    ),
)

# Vendor prefix (either naming convention) -> our registry.yaml lab_key.
LAB_OF_VENDOR: dict[str, str] = {
    "openai": "openai",
    "anthropic": "anthropic",
    "x-ai": "xai",
    "xai": "xai",
    "google": "google_deepmind",
    "google-deepmind": "google_deepmind",
    "deepseek": "deepseek",
    "deepseek-ai": "deepseek",
    "qwen": "qwen",
    "alibaba": "qwen",
    "mistralai": "mistral",
    "mistral": "mistral",
    "meta-llama": "meta_fair",
    "meta": "meta_fair",
    "facebookresearch": "meta_fair",
}

_SEP = re.compile(r"[-._ ]+")


def _norm(raw: str) -> str:
    """Fold a HF id or OR slug to a comparison key: drop org prefix + ``:variant``,
    lowercase, collapse all separators. ``Qwen/Qwen2.5-72B-Instruct`` and
    ``qwen/qwen-2.5-72b-instruct`` both fold to ``qwen2572binstruct``."""
    s = raw.lower().strip().split("/")[-1].split(":")[0]
    return _SEP.sub("", s)


# Reverse index: normalized identifier -> canonical_key (curated pairings).
_INDEX: dict[str, str] = {}
_LAB_OF_CANON: dict[str, str] = {}
for _m in CANON:
    _LAB_OF_CANON[_m.canonical_key] = _m.lab_key
    for _ident in (*_m.hf_ids, *_m.openrouter_slugs, *_m.aliases, _m.canonical_key):
        _INDEX[_norm(_ident)] = _m.canonical_key


def canonical_key(raw: str | None) -> str | None:
    """One key per model, from a HF id OR an OpenRouter slug. Curated pairings win;
    unknown names get a stable normalized self-key (never None unless input empty)."""
    if not raw:
        return None
    n = _norm(raw)
    if not n:
        return None
    return _INDEX.get(n, n)


def lab_of(raw: str | None) -> str | None:
    """Map a HF id or OR slug to a registry.yaml lab_key (curated first, then the
    vendor prefix). None when the vendor is outside our tracked labs."""
    if not raw:
        return None
    ck = _INDEX.get(_norm(raw))
    if ck:
        return _LAB_OF_CANON[ck]
    vendor = raw.lower().split("/")[0] if "/" in raw else raw.lower()
    return LAB_OF_VENDOR.get(vendor)
