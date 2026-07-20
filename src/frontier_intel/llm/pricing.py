"""[PURE] Price table + cost computation.

Versioned so ledger rows can be recomputed if a price was wrong (raw usage
fields are stored alongside cost_usd for exactly this reason). Prices are
USD per million tokens from platform.claude.com, cached 2026-06-24.

Budget is denominated in USD throughout the codebase; the case study's E100
budget is ~$108 at ~1.08 USD/EUR (documented conversion, review fix M1).
"""

from __future__ import annotations

PRICE_TABLE_VERSION = "2026-06-24"

# model -> (input $/MTok, output $/MTok)
# sonnet-5 is at introductory pricing ($2/$10) through 2026-08-31; we book at
# the intro rate — REVISIT THIS ROW after 2026-08-31 or post-intro runs
# under-book by 33% against the ceiling (raw usage is stored; recomputable).
# the intro rate because that is what invoices will show during this project.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-opus-4-8": (5.00, 25.00),
    "gemini-3.1-pro-preview": (2.00, 12.00),  # cross-vendor judge (ai.google.dev pricing)
    "gpt-4o-mini": (0.15, 0.60),  # third juror for the scoring-validation panel (OpenAI pricing)
    "gemini-3.1-flash-lite": (0.10, 0.40),  # cheap Gemini juror (est.; revisit vs invoice)
}

CACHE_READ_MULT = 0.10  # of input price
CACHE_WRITE_MULT = 1.25


def cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_input_tokens: int = 0,
    cache_read_input_tokens: int = 0,
) -> float:
    p_in, p_out = PRICES[model.split("/")[-1]]  # accept LiteLLM provider prefixes
    return (
        input_tokens * p_in
        + output_tokens * p_out
        + cache_creation_input_tokens * p_in * CACHE_WRITE_MULT
        + cache_read_input_tokens * p_in * CACHE_READ_MULT
    ) / 1_000_000


def estimate_usd(model: str, est_input_tokens: int, est_output_tokens: int) -> float:
    """Pre-call estimate used for the pending ledger row and budget check."""
    return cost_usd(model, est_input_tokens, est_output_tokens)
