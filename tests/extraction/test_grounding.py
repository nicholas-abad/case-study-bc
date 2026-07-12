"""Span grounding: exact / near-miss / hallucinated decomposition (M4),
and offset fidelity into the ORIGINAL text (C1)."""

from frontier_intel.extraction.grounding import (
    HALLUCINATED,
    NEAR_MISS,
    NO_SPAN,
    ground_span,
    match_normalize,
)

DOC = (
    "ABSTRACT: We achieve a 2.8x wall-clock speedup on A100 GPUs without "
    "quality loss. INTRODUCTION: Our method eliminates the reward model "
    "entirely, reducing post-training cost by an order of magnitude."
)

# The real canonical files contain section joins (\n\n) and wrapped lines —
# exactly what shifted offsets before the C1 fix.
MULTILINE_DOC = (
    "ABSTRACT: We achieve a 2.8x wall-clock speedup on A100 GPUs without\n"
    "quality loss.\n\nINTRODUCTION: Our method  eliminates the\nreward model "
    "entirely, reducing post-training cost."
)


def test_exact_quote_grounds_with_offsets():
    g = ground_span("eliminates the reward model entirely", DOC)
    assert g.grounded and g.reject_reason is None
    assert DOC[g.span_start : g.span_end] == "eliminates the reward model entirely"


def test_offsets_index_the_original_text_not_the_normalized_one():
    """C1: matching happens in whitespace-collapsed space, but the stored
    offsets must slice the ORIGINAL document (the one source_doc_hash
    identifies), even across newlines and double spaces."""
    span = "eliminates the reward model entirely"
    g = ground_span(span, MULTILINE_DOC)
    assert g.grounded
    sliced = MULTILINE_DOC[g.span_start : g.span_end]
    assert "\n" in sliced  # the original really is line-wrapped here
    assert match_normalize(sliced) == match_normalize(span)


def test_offsets_survive_leading_whitespace_and_quotes():
    doc = "  \n “Quoted” — start.  The 2.8x wall-clock speedup on A100 GPUs holds."
    span = "The 2.8x wall-clock speedup on A100 GPUs"
    g = ground_span(span, doc)
    assert g.grounded
    assert match_normalize(doc[g.span_start : g.span_end]) == match_normalize(span)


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


def test_drift_in_first_chars_is_still_near_miss():
    """S4: drift inside the first 6 characters must not blind the detector —
    the interior anchor catches it."""
    g = ground_span("They achieve a 2.8x wall-clock speedup on A100 GPUs", DOC)
    assert not g.grounded and g.reject_reason == NEAR_MISS


def test_short_spans_rejected_as_no_span():
    g = ground_span("speedup", DOC)
    assert not g.grounded and g.reject_reason == NO_SPAN
