"""Option B — map the recent 90-day lead through the value-chain (LLM technique
tag -> non-obvious mid-cap beneficiary), instead of the coarse mega-cap lab proxy.

The problem it fixes: the recent-developments lead is all frontier labs, i.e.
mega-caps (META/GOOGL) or private-with-mega-cap-proxy (OpenAI->MSFT). "Buy the
lab" is the consensus, already-priced trade. This tags each fresh development
with the value_chain technique family it implies, then reads off WHERE the value
lands in the chain — the interconnect / memory / neocloud mid-caps that are the
actual edge, or 'other' (honest no-edge) for product/pricing announcements.

DRY-RUN BY DEFAULT: prints the lead items + per-item cost estimate; calls nothing.
`--live` classifies (budget-gated, idempotent per source_url) and prints the
value-chain read. Cheap: the lead is ~12 items on Haiku.

  uv run python scripts/recent_value_chain.py                 # dry (no spend)
  uv run python scripts/recent_value_chain.py --live          # classify + map
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import UTC, datetime
from typing import Literal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from frontier_intel.delivery.build import build_bundle  # noqa: E402
from frontier_intel.delivery.render import select_lead  # noqa: E402
from frontier_intel.delivery.value_chain import DEFAULT_PATH, load_value_chain  # noqa: E402
from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.client import make_live_caller  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.llm.pricing import estimate_usd  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()

PROMPT_VERSION = "vc-v2"  # v2: added datacenter_power_cooling + semicap_equipment families
MODEL = task_model("extract_post")  # Haiku — a cheap one-shot classifier

Family = Literal[
    "efficient_architectures", "test_time_compute", "alignment_post_training",
    "rl_reasoning_training", "fast_decoding", "quantization_compression",
    "moe_sparsity", "long_context_memory", "retrieval_grounding",
    "agents_tool_use", "multimodal", "synthetic_data",
    "datacenter_power_cooling", "semicap_equipment", "other",
]


class TechTag(BaseModel):
    family: Family
    confidence: Literal["high", "med", "low"]
    rationale: str  # no length cap — the client re-enforces pydantic bounds post-hoc


def _system(families: dict) -> str:
    lines = [
        "You map a frontier-AI development to the ONE value-chain technique family "
        "that best explains WHERE compute/value shifts in the hardware+software stack. "
        "This is for an equity investor: the goal is the non-obvious beneficiary, not "
        "the lab. Families (key — where value accrues — thesis):",
    ]
    for k, f in families.items():
        if k == "other":
            continue
        lines.append(f"  - {k} — {f.value_accrues} — {f.thesis[:120]}")
    lines += [
        "  - other — none — pure pricing / packaging / plan / partnership / access "
        "announcements with no compute implication at all.",
        "",
        "Map to the family whose compute shift the development would most DRIVE, even if "
        "the technique isn't named — e.g. a very large or open-weight model launch drives "
        "all-to-all networking + serving memory (moe_sparsity / long_context_memory); a "
        "throughput/latency claim is fast_decoding; an agentic/tool result is "
        "agents_tool_use; an RL/reasoning training result is rl_reasoning_training. Reserve "
        "'other' for items with NO compute implication (a price change, a seat-limit tweak, "
        "an API-access note). Set confidence low when you're inferring the technique rather "
        "than reading it. Return JSON {family, confidence, rationale}.",
    ]
    return "\n".join(lines)


def _lead_union(conn):
    """The union of both personas' report leads, unique by source_url (order:
    investment lead first, then any ai_team-only items)."""
    bundle = build_bundle(conn)
    seen, items = set(), []
    for persona in ("investment", "ai_team"):
        for i in select_lead(bundle.insights, persona):
            if i.source_url not in seen:
                seen.add(i.source_url)
                items.append(i)
    return items


def _existing(conn) -> dict[str, dict]:
    return {
        r["source_url"]: dict(r)
        for r in conn.execute(
            "SELECT source_url, family, confidence, rationale FROM recent_insight_techniques "
            "WHERE prompt_version = ?",
            (PROMPT_VERSION,),
        )
    }


def _read(family_key: str, families: dict) -> dict | None:
    f = families.get(family_key)
    if f is None or family_key == "other" or (not f.tickers and not f.midlarge):
        return None
    return {
        "family": f.name, "accrues": f.value_accrues, "direction": f.direction,
        "near": list(f.tickers), "midlarge": list(f.midlarge), "thesis": f.thesis,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="classify (spends; budget-gated)")
    args = ap.parse_args()
    conn = connect()
    families = load_value_chain(DEFAULT_PATH)
    items = _lead_union(conn)
    done = _existing(conn)
    todo = [i for i in items if i.source_url not in done]

    print(f"recent lead: {len(items)} items ({len(items) - len(todo)} already tagged, "
          f"{len(todo)} to classify) · model {MODEL} · prompt {PROMPT_VERSION}")

    if not args.live:
        system = _system(families)
        est = sum(
            estimate_usd(MODEL, int((len(system) + len(i.summary) + len(i.quote)) / 4) + 80, 120)
            for i in todo
        )
        print(f"\nDRY-RUN (no spend). would classify {len(todo)} items, est ~${est:.3f} · "
              f"ledger ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}")
        for i in todo:
            print(f"  [{i.lab_name}] {i.summary[:72]}")
        print("\n--live to classify + map through the value chain.")
        return

    system = _system(families)
    caller = make_live_caller(conn)
    for i in todo:
        user = f"LAB: {i.lab_name}\nKIND: {i.kind}\nDEVELOPMENT: {i.summary}\nQUOTE: {i.quote}"
        tag, _run = caller.call(
            task="recent_value_chain", subject_id=i.source_url, model=MODEL,
            prompt_version=PROMPT_VERSION, system=system, user_text=user,
            schema=TechTag, max_tokens=400, est_output_tokens=120,
        )
        if tag is None:
            print(f"  classify failed: {i.summary[:50]}")
            continue
        conn.execute(
            "INSERT OR REPLACE INTO recent_insight_techniques "
            "(source_url, prompt_version, family, confidence, rationale, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (i.source_url, PROMPT_VERSION, tag.family, tag.confidence, tag.rationale,
             datetime.now(UTC).isoformat()),
        )
        conn.commit()

    # report: development -> value-chain read (the non-obvious names)
    tags = _existing(conn)
    out = []
    print(f"\n{'=' * 70}\nRECENT DEVELOPMENTS → VALUE CHAIN (Option B)\n{'=' * 70}")
    for i in items:
        t = tags.get(i.source_url)
        if not t:
            continue
        read = _read(t["family"], families)
        proxies = list(i.tickers)
        row = {"summary": i.summary, "lab": i.lab_name, "family": t["family"],
               "confidence": t["confidence"], "lab_proxies": proxies, "value_chain": read}
        out.append(row)
        print(f"\n▸ [{i.lab_name}] {i.summary[:74]}")
        print(f"    lab proxies (consensus): {', '.join(proxies) or '—'}")
        if read:
            mids = ", ".join(read["midlarge"]) or "—"
            print(f"    TECHNIQUE: {t['family']} ({t['confidence']}) · value → {read['accrues']} "
                  f"({read['direction']})")
            print(f"    NON-OBVIOUS mid-cap: {mids}   | near: {', '.join(read['near'])}")
        else:
            print(f"    technique: {t['family']} — no distinct value-chain edge (product/PR)")
    # persist for UI wiring
    dest = "reports/recent_value_chain.json"
    with open(dest, "w") as f:
        json.dump({"generated_at": datetime.now(UTC).isoformat(), "items": out}, f, indent=2)
    print(f"\nwrote {dest} ({len(out)} items) · ledger ${budget.spent_usd(conn):.2f}"
          f"/{budget.CEILING_USD:.2f}")


if __name__ == "__main__":
    main()
