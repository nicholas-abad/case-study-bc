"""[PURE] Model-per-task routing table, with the rationale in one place.

Honest framing (review finding m1): at this corpus size (~53 papers, ~30
clusters) TOTAL spend is under $5 on any routing, so the router optimizes
QUALITY PER TASK with cost as tiebreaker — not cost. It exists because the
architecture must scale to daily ingestion volumes where the Haiku/Sonnet
delta is real money, and because per-task model choice is an explicit
deliverable of this system.

Routing rationale:
  extract_claims      -> sonnet-5   Span-verbatim quoting under a strict
                                    schema is the hardest bulk task; Sonnet 5
                                    is on the structured-outputs support list
                                    (Sonnet 4.6 is NOT) and is currently
                                    cheaper at intro pricing. A Haiku A/B on
                                    the gold set is the pre-registered
                                    evidence for demoting this to Haiku.
  classify_technique  -> haiku-4-5  13-way enum choice over already-extracted
                                    text; cheap, high-volume in production.
  split_cluster       -> opus-4-8   One-shot semantic partition of the dense
                                    32-paper component that graph structure
                                    could not separate — genuinely hard,
                                    runs once.
  name_cluster        -> opus-4-8   Few calls, investor-facing wording;
                                    admittedly overkill (costs cents) but the
                                    output is read by humans making decisions.
  materiality         -> opus-4-8   Judgment synthesis per persona; consumes
                                    only structured fields (never raw paper
                                    text — injection containment M6).

Batch API (50% off) considered and rejected: async complexity buys ~$2 at
this scale; revisit when daily volume makes extraction a standing workload.
"""

from __future__ import annotations

# LiteLLM provider-prefixed ids: the router is where a cross-vendor split
# lives (the faithfulness judge adds a "gemini/..." entry here).
MODELS = {
    "haiku": "anthropic/claude-haiku-4-5",
    "sonnet": "anthropic/claude-sonnet-5",
    "opus": "anthropic/claude-opus-4-8",
}

ROUTES: dict[str, str] = {
    "extract_claims": MODELS["sonnet"],
    "classify_technique": MODELS["haiku"],
    "split_cluster": MODELS["opus"],
    "name_cluster": MODELS["opus"],
    "materiality_investment": MODELS["opus"],
    "materiality_ai_team": MODELS["opus"],
    "dossier": MODELS["opus"],  # agentic deep-dive: multi-turn reasoning over grounded facts
}


def model_for(task: str) -> str:
    return ROUTES[task]
