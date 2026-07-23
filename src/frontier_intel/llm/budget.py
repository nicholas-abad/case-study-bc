"""Ledger-backed hard budget: the kill switch fires BEFORE a call is made.

Spend accounting (review fix M1):
  * every llm_runs row counts toward spend, INCLUDING 'pending' rows (their
    pre-call estimate stands in until real usage arrives) and 'error' rows
    (failed calls can still bill) — the ceiling can only be over-, never
    under-enforced;
  * ledger writes are each their own committed transaction, so a
    BudgetExceededError raised mid-batch never rolls back records of calls
    that already billed;
  * calls run sequentially (no TOCTOU between check and reservation).

CEILING_USD covers the LLM slice of the case study's E100 (~$108) budget.
"""

from __future__ import annotations

import sqlite3

CEILING_USD = 20.00  # LLM-layer allocation; 17->20 user-approved 2026-07-22 for the
# recent-materiality cross-vendor pass (Sonnet primary + OpenAI gpt-4o-mini second
# opinion; ~$0.70, the OpenAI slice on the user's prepaid credits). 16->17 user-approved
# 2026-07-21 for the exposure convergence run (test_time_compute). Prior: raised 15->16
# after the user topped up $20
# 12->13 (extraction), 13->14 (exposure run 1), 14->15 (exposure retry after
# the server search-limit failure — the refusal-to-fabricate run), all
# user-approved 2026-07-19. Console check at the 13->14 raise: org credits
# $7.51 remaining; console spend $12.50 vs ledger $12.25 — the $0.25 delta is
# the OFF-LEDGER server-side search fees (review C2), now empirically measured.


class BudgetExceededError(RuntimeError):
    pass


def spent_usd(conn: sqlite3.Connection) -> float:
    row = conn.execute("SELECT COALESCE(SUM(cost_usd), 0.0) AS s FROM llm_runs").fetchone()
    return float(row["s"])


def check(conn: sqlite3.Connection, next_estimate_usd: float) -> None:
    """Raise before the call if this call could breach the ceiling."""
    total = spent_usd(conn) + next_estimate_usd
    if total > CEILING_USD:
        raise BudgetExceededError(
            f"projected spend ${total:.2f} exceeds ceiling ${CEILING_USD:.2f} "
            f"(spent ${spent_usd(conn):.2f}, next call ~${next_estimate_usd:.2f})"
        )
