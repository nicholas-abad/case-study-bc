"""Scoring-validation panel runner — sample pairs, run the jury, print the numbers.

DRY-RUN BY DEFAULT: prints the eligible pool size, the sampled pairs by stratum,
a few sample anonymized dossiers, and the jury cost estimate — and calls NOTHING.
Eyeball that before spending.

  uv run python scripts/panel_run.py                 # dry-run (no spend, no writes)
  uv run python scripts/panel_run.py --sample        # persist the sampled pairs
  uv run python scripts/panel_run.py --live          # run the 3-vendor jury (~$0.07)
  uv run python scripts/panel_run.py --analyze       # print the four metrics

Jury spend is ~$0.07 for ~70 pairs on cheap tiers (Haiku + flash-lite + 4o-mini)
— under the $16 ceiling; every live call is budget-gated + ledgered.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402

from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.client import make_live_caller  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.llm.pricing import estimate_usd  # noqa: E402
from frontier_intel.panel import analysis, jury  # noqa: E402
from frontier_intel.panel.dossier import build_dossier, render  # noqa: E402
from frontier_intel.panel.sample import eligible_pool, persist_pairs, sample_pairs  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()

SEED = 1
N_PAIRS = 80
# rough per-call token footprint (two dossiers + system) for the estimate
EST_INPUT_TOK = 900
EST_OUTPUT_TOK = 120


def _fmt(p: analysis.Proportion) -> str:
    return f"{p.p:.0%}  [{p.lo:.0%}, {p.hi:.0%}]  ({p.k}/{p.n})" if p.n else "n=0"


def _dry_run(conn) -> None:
    from collections import Counter

    pool = eligible_pool(conn)
    pairs = sample_pairs(conn, n=N_PAIRS, seed=SEED)
    print(f"\nEligible clean-dossier pool: {len(pool)} people (report_authorships-linked)")
    print(f"Roles: {dict(Counter(p.role for p in pool))}")
    n_foll = sum(1 for p in pool if p.followers is not None)
    print(f"With follower counts (fame baseline): {n_foll}")
    print(f"\nSampled pairs: {len(pairs)}  by stratum: {dict(Counter(p.stratum for p in pairs))}")

    print("\n--- 3 sample dossiers (anonymized, as a judge sees them) ---")
    for e in (pool[0], pool[len(pool) // 2], pool[-1]):
        print(render(build_dossier(conn, e.entity_id), "A"), "\n")

    print("--- 1 sample pair as presented ---")
    p = pairs[0]
    print(render(build_dossier(conn, p.a.entity_id), "A"))
    print(render(build_dossier(conn, p.b.entity_id), "B"))

    per_call = sum(
        estimate_usd(task_model(t), EST_INPUT_TOK, EST_OUTPUT_TOK)
        for t in ("juror_claude", "juror_gemini", "juror_openai")
    )
    total = per_call * len(pairs)
    print(f"\nJury cost estimate: 3 jurors x {len(pairs)} pairs")
    print(f"  ~${per_call:.5f}/pair  ->  ~${total:.4f} total")
    print(f"  ledger spent so far: ${budget.spent_usd(conn):.2f} / ${budget.CEILING_USD:.2f}")
    print("\n(dry-run: nothing called, nothing written. --sample to persist, --live to run.)")


def _print_metrics(conn) -> None:
    m = analysis.summarize(conn)
    print("\n=== Panel results (directional; counts + 95% Wilson CIs) ===")
    layer = m["score_jury_concordance_layer_below"]
    print(f"1. Inter-model agreement (all 3 jurors concur): {_fmt(m['inter_model_agreement'])}")
    print(f"2. Human <-> jury-majority agreement:            {_fmt(m['human_jury_agreement'])}")
    print(f"3. Score <-> jury concordance (overall):         {_fmt(m['score_jury_concordance'])}"
          f"   perm-p={m['score_jury_concordance_p']:.3f}")
    print(f"   ...within layer_below (the mission):          {_fmt(layer)}"
          f"   perm-p={m['score_jury_concordance_layer_below_p']:.3f}")
    fb = m["fame_baseline"]
    print("4. Fame baseline (follower-covered subset):")
    print(f"     score concordance:    {_fmt(fb['score'])}")
    print(f"     follower concordance: {_fmt(fb['fame'])}")
    lift = fb["lift"]
    print(f"     lift (score - fame):  {lift:+.0%}" if lift == lift else "     lift: n/a")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", action="store_true", help="persist sampled pairs")
    ap.add_argument("--live", action="store_true", help="run the 3-vendor jury (spends)")
    ap.add_argument("--analyze", action="store_true", help="print the four metrics")
    ap.add_argument("--limit", type=int, default=None, help="cap pairs judged (--live)")
    args = ap.parse_args()

    conn = connect()

    if args.analyze:
        _print_metrics(conn)
        return

    if args.live:
        pairs = sample_pairs(conn, n=N_PAIRS, seed=SEED)
        persist_pairs(conn, pairs, seed=SEED)
        print(f"persisted {len(pairs)} pairs; running jury...")
        caller = make_live_caller(conn)
        tally = jury.judge_pairs(conn, caller, limit=args.limit)
        print(f"jury done: {tally}")
        print(f"ledger spent: ${budget.spent_usd(conn):.2f} / ${budget.CEILING_USD:.2f}")
        _print_metrics(conn)
        return

    if args.sample:
        pairs = sample_pairs(conn, n=N_PAIRS, seed=SEED)
        persist_pairs(conn, pairs, seed=SEED)
        print(f"persisted {len(pairs)} pairs (seed={SEED}).")
        return

    _dry_run(conn)


if __name__ == "__main__":
    main()
