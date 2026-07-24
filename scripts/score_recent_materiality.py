"""The judgment layer — per-persona MATERIALITY verdict on each recent
development, scored CROSS-VENDOR (two AI judges from different vendors).

The recent-developments lead is ranked by a persona-agnostic signal-vs-noise
score (engagement/recency/authority/corroboration). That surfaces buzz over
substance and lets recency-decay bury genuinely material items. This adds the
missing judgment: each development gets, per persona, a 1-5 score + verdict
(investment: watch/thesis-relevant/actionable; ai_team: ignore/investigate/adopt)
+ a two-sentence rationale — reusing the `cluster_materiality` rubric (lifted to
`delivery/materiality.py`).

CROSS-VENDOR by design: Sonnet is the primary judge, Gemini an independent BLIND
second opinion (a genuinely different vendor — correlated-error guard). Where they
AGREE the verdict is high-confidence; where they DISAGREE it is surfaced as
"contested", never silently resolved. Inter-model agreement stands in — honestly,
with no hand-labeling — for the (deferred) frozen persona-gold.

DRY-RUN BY DEFAULT: prints the pool, the call breakdown, per-vendor cost, the
projected total, and ledger headroom; calls nothing. `--live` scores (budget-gated,
idempotent per (source_url, persona, vendor)). Materiality runs on Sonnet+Gemini
over the FULL gated pool, so a live pass will very likely need a user-approved
ceiling raise — the dry-run prints the number to approve first.

  uv run python scripts/score_recent_materiality.py             # dry (no spend)
  uv run python scripts/score_recent_materiality.py --top 40    # dry, top-40 slice
  uv run python scripts/score_recent_materiality.py --live      # score (spends)
"""

from __future__ import annotations

import argparse
import logging
import os
import sqlite3
import sys
from datetime import UTC, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402

from frontier_intel.delivery.build import build_bundle  # noqa: E402
from frontier_intel.delivery.materiality import (  # noqa: E402
    PERSONAS,
    PROMPT_VERSION,
    VENDORS,
    user_text,
)
from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.budget import BudgetExceededError  # noqa: E402
from frontier_intel.llm.client import make_live_caller  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.llm.pricing import estimate_usd  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()

_MAX_TOKENS = 1024  # headroom for reason-first output (rationale precedes score);
# 512 truncated some Sonnet responses before the closing score/verdict → invalid JSON.
# Only generated tokens are billed, so the higher cap costs nothing extra on short replies.
_EST_OUTPUT = 150


def _task(persona: str, vendor: str) -> str:
    """config/models.yaml task key: recent_materiality_<persona>[_openai]."""
    base = f"recent_materiality_{persona}"
    return base if vendor == "sonnet" else f"{base}_{vendor}"


def _vc_str(item) -> str:
    vc = item.value_chain
    if vc and (vc.midlarge or vc.near):
        mids = ", ".join(vc.midlarge) or "—"
        return f"{vc.family_name}: value accrues to {vc.accrues} ({vc.direction}); mid-cap {mids}"
    return ""


def _pool(conn: sqlite3.Connection, top: int | None):
    """The FULL quality-gated insight pool the report consumes (build_bundle),
    deduped by source_url. `top` slices the highest-scored N (cost control for a
    first live slice — note it can't surface a buried item below the cut)."""
    items, seen = [], set()
    for i in build_bundle(conn).insights:  # already sorted -score
        if i.source_url in seen:
            continue
        seen.add(i.source_url)
        items.append(i)
    return items[:top] if top else items


def _existing(conn: sqlite3.Connection) -> set[tuple[str, str, str]]:
    try:
        return {
            (r["source_url"], r["persona"], r["vendor"])
            for r in conn.execute(
                "SELECT source_url, persona, vendor FROM recent_materiality "
                "WHERE prompt_version = ?",
                (PROMPT_VERSION,),
            )
        }
    except sqlite3.OperationalError:  # table absent on a fresh DB
        return set()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="score (spends; budget-gated)")
    ap.add_argument("--top", type=int, default=None, help="score only the top-N by score")
    args = ap.parse_args()
    conn = connect()
    pool = _pool(conn, args.top)
    done = _existing(conn)

    # (item, persona, vendor) units still needing a verdict
    todo = [
        (item, persona, vendor)
        for item in pool
        for persona in PERSONAS
        for vendor in VENDORS
        if (item.source_url, persona, vendor) not in done
    ]
    n_units = len(pool) * len(PERSONAS) * len(VENDORS)
    print(
        f"pool: {len(pool)} developments × {len(PERSONAS)} personas × {len(VENDORS)} vendors "
        f"= {n_units} verdicts ({n_units - len(todo)} already scored, {len(todo)} to do) · "
        f"prompt {PROMPT_VERSION}"
    )

    def _est_one(item, persona: str, vendor: str) -> float:
        _schema, system, _q = PERSONAS[persona]
        user = user_text(
            lab_name=item.lab_name,
            kind=item.kind,
            summary=item.summary,
            quote=item.quote,
            value_chain=_vc_str(item),
        )
        model = task_model(_task(persona, vendor))
        return estimate_usd(model, int((len(system) + len(user)) / 4) + 40, _EST_OUTPUT)

    if not args.live:
        by_vendor = {v: 0.0 for v in VENDORS}
        for item, persona, vendor in todo:
            by_vendor[vendor] += _est_one(item, persona, vendor)
        total = sum(by_vendor.values())
        print(f"\nDRY-RUN (no spend). would score {len(todo)} verdicts:")
        for v in VENDORS:
            print(f"  {v:8} ({task_model(_task('investment', v))}): ~${by_vendor[v]:.3f}")
        print(f"  {'TOTAL':8}: ~${total:.3f}")
        head = budget.CEILING_USD - budget.spent_usd(conn)
        print(
            f"\nledger ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f} "
            f"(headroom ${head:.2f}). projected after: ${budget.spent_usd(conn) + total:.2f}"
        )
        if total > head:
            print(
                f"\n⚠  projected spend EXCEEDS the ${budget.CEILING_USD:.2f} ceiling by "
                f"${total - head:.2f}. A ceiling raise must be approved before --live."
            )
        print("\n--live to score (budget-gated; idempotent per source_url/persona/vendor).")
        return

    caller = make_live_caller(conn)
    tally = {"scored": 0, "errors": 0}
    try:
        for item, persona, vendor in todo:
            schema, system, _q = PERSONAS[persona]
            user = user_text(
                lab_name=item.lab_name,
                kind=item.kind,
                summary=item.summary,
                quote=item.quote,
                value_chain=_vc_str(item),
            )
            verdict, run_id = caller.call(
                task=_task(persona, vendor),
                subject_id=item.source_url,
                model=task_model(_task(persona, vendor)),
                prompt_version=PROMPT_VERSION,
                system=system,
                user_text=user,
                schema=schema,
                max_tokens=_MAX_TOKENS,
                est_output_tokens=_EST_OUTPUT,
            )
            if verdict is None:
                tally["errors"] += 1
                continue
            conn.execute(
                "INSERT OR REPLACE INTO recent_materiality "
                "(source_url, persona, vendor, prompt_version, run_id, score, verdict, "
                " rationale, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    item.source_url,
                    persona,
                    vendor,
                    PROMPT_VERSION,
                    run_id,
                    verdict.score,
                    verdict.verdict,
                    verdict.rationale,
                    datetime.now(UTC).isoformat(),
                ),
            )
            conn.commit()
            tally["scored"] += 1
    except BudgetExceededError:
        conn.commit()
        print("\n⚠  budget ceiling hit — aborted cleanly; verdicts so far are persisted.")

    print(
        f"\nscored {tally['scored']} verdicts ({tally['errors']} errors) · "
        f"ledger ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}"
    )


if __name__ == "__main__":
    main()
