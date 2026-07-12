"""Span grounding: exact / near-miss / hallucinated decomposition (M4)."""

from frontier_intel.extraction.grounding import (
    HALLUCINATED,
    NEAR_MISS,
    NO_SPAN,
    ground_span,
)

DOC = (
    "ABSTRACT: We achieve a 2.8x wall-clock speedup on A100 GPUs without "
    "quality loss. INTRODUCTION: Our method eliminates the reward model "
    "entirely, reducing post-training cost by an order of magnitude."
)


def test_exact_quote_grounds_with_offsets():
    g = ground_span("eliminates the reward model entirely", DOC)
    assert g.grounded and g.reject_reason is None
    assert DOC[g.span_start : g.span_end] == "eliminates the reward model entirely"


def test_whitespace_and_quote_drift_absorbed():
    g = ground_span("eliminates  the reward\nmodel entirely", DOC)
    assert g.grounded


def test_paraphrase_is_hallucinated():
    g = ground_span("the reward model is removed from the training pipeline", DOC)
    assert not g.grounded and g.reject_reason == HALLUCINATED


def test_fabricated_number_is_hallucinated():
    g = ground_span("we achieve a 9.9x wall-clock slowdown on H100 CPUs today", DOC)
    assert not g.grounded and g.reject_reason == HALLUCINATED


def test_small_edit_is_near_miss_not_hallucination():
    # model 'fixed' the article — one-word drift on an otherwise real quote
    g = ground_span("We achieve the 2.8x wall-clock speedup on A100 GPUs", DOC)
    assert not g.grounded and g.reject_reason == NEAR_MISS


def test_short_spans_rejected_as_no_span():
    g = ground_span("speedup", DOC)
    assert not g.grounded and g.reject_reason == NO_SPAN
