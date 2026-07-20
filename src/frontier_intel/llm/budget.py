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

CEILING_USD = 13.00  # LLM-layer allocation (~E12 of the E100 case budget; raised
# 12->13 on 2026-07-19, user-approved, to fund the extraction run — total case
# spend incl. X remains ~$17 of ~$108)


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
