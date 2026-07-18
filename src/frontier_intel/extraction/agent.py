"""Insight extraction — raw source content -> structured, attributed, cited insights.

One bounded LLM turn per source (no web_search — the model reads ONLY the provided
text), the same ledger/budget discipline as moves.agent. Two guards against
hallucination:
  1. attribution (lab + source_url) is taken from the ingested content's provenance,
     NOT from the model — it can't misattribute;
  2. every insight must carry a VERBATIM quote that actually appears in the source;
     _grounded() drops the rest. The drop-rate IS the measured hallucination rate.

The model reads content we already fetched, so an insight's citation is that
content's own URL — clean provenance end to end.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import unicodedata
from dataclasses import dataclass

from frontier_intel.extraction.schemas import InsightBatch
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.sanitize import sanitize_schema

logger = logging.getLogger(__name__)

TASK = "extract"
SUBMIT_TOOL_NAME = "submit_insights"
_WS = re.compile(r"\s+")

SYSTEM_PROMPT = """\
You extract KEY DEVELOPMENTS from one source document for a technology equity fund \
tracking frontier AI labs. Read ONLY the provided text — never use outside knowledge.

For each material development in the text (a capability, a release, a benchmark \
result, an efficiency/architecture change, a safety finding), produce:
  * summary: one neutral, specific line in your own words;
  * quote: a SHORT span copied VERBATIM from the source that supports it;
  * kind and confidence.
Extract only what the text actually states. Skip boilerplate, licenses, and \
marketing. If nothing material is present, submit an empty list — that is fine. \
Call submit_insights EXACTLY ONCE."""


@dataclass(frozen=True)
class ContentItem:
    lab_key: str
    source_type: str  # 'model_card' | 'system_card' | 'blog' | ...
    source_url: str
    text: str


@dataclass
class ExtractedInsight:
    lab_key: str
    source_type: str
    source_url: str
    kind: str
    summary: str
    quote: str
    confidence: str


@dataclass
class ExtractionOutcome:
    source_url: str
    kept: list[ExtractedInsight]
    dropped_unfaithful: int  # insights whose quote wasn't in the source (hallucinations)
    cost_usd: float
    status: str  # ok | error | budget


def _fold(text: str) -> str:
    """Lowercase, accent-fold, collapse whitespace — for a robust verbatim check
    that tolerates spacing/case/accent noise but not invented content."""
    t = unicodedata.normalize("NFD", (text or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return _WS.sub(" ", t).strip()


def _grounded(quote: str, source_folded: str) -> bool:
    """True iff the quote (folded) actually appears in the source — the gate that
    a claim is grounded, not hallucinated. Too-short quotes are rejected (a 3-char
    fragment matches anything)."""
    q = _fold(quote)
    return len(q) >= 12 and q in source_folded


def _submit_tool() -> dict:
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_TOOL_NAME,
            "description": "Submit all insights extracted from this source. Call once. "
            "Each insight needs a verbatim supporting quote from the source.",
            "parameters": sanitize_schema(InsightBatch.model_json_schema()),
        },
    }


def extract_one(caller: LLMCaller, item: ContentItem, model: str) -> ExtractionOutcome:
    from frontier_intel.llm.budget import BudgetExceededError

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Source: {item.source_type} from lab '{item.lab_key}' "
            f"({item.source_url}).\n\n---\n{item.text[:24000]}\n---\n\n"
            "Extract the material developments, then call submit_insights.",
        },
    ]
    try:
        resp, _rid, cost = caller.complete_turn(
            task=TASK,
            subject_id=item.source_url,
            model=model,
            messages=messages,
            tools=[_submit_tool()],
        )
    except BudgetExceededError:
        return ExtractionOutcome(item.source_url, [], 0, 0.0, "budget")
    if resp is None:
        return ExtractionOutcome(item.source_url, [], 0, cost, "error")
    calls = resp.choices[0].message.tool_calls or []
    sub = next((c for c in calls if c.function.name == SUBMIT_TOOL_NAME), None)
    if sub is None:
        return ExtractionOutcome(item.source_url, [], 0, cost, "error")
    try:
        batch = InsightBatch.model_validate(json.loads(sub.function.arguments or "{}"))
    except (json.JSONDecodeError, ValueError):
        return ExtractionOutcome(item.source_url, [], 0, cost, "error")

    src = _fold(item.text)
    kept, dropped = [], 0
    for ins in batch.insights:
        if _grounded(ins.quote, src):  # HALLUCINATION GATE: quote must be in the source
            kept.append(
                ExtractedInsight(
                    item.lab_key,
                    item.source_type,
                    item.source_url,
                    ins.kind,
                    ins.summary,
                    ins.quote,
                    ins.confidence,
                )
            )
        else:
            dropped += 1
            logger.warning(
                "extract %s: dropped ungrounded insight %r", item.source_url, ins.summary
            )
    return ExtractionOutcome(item.source_url, kept, dropped, cost, "ok")


def run_extraction(
    conn: sqlite3.Connection,
    caller: LLMCaller,
    items: list[ContentItem],
    *,
    model: str,
    now: str,
    apply: bool = True,
) -> list[ExtractionOutcome]:
    """Extract + (if apply) store grounded insights. Idempotent on (source_url, summary)."""
    outcomes = []
    for item in items:
        o = extract_one(caller, item, model)
        outcomes.append(o)
        if apply:
            for ins in o.kept:
                conn.execute(
                    """INSERT OR IGNORE INTO insights
                         (lab_key, source_type, source_url, kind, summary, quote,
                          confidence, extracted_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        ins.lab_key,
                        ins.source_type,
                        ins.source_url,
                        ins.kind,
                        ins.summary,
                        ins.quote,
                        ins.confidence,
                        now,
                    ),
                )
            conn.commit()
    return outcomes
