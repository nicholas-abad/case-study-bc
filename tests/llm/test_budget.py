"""Budget accounting: every row counts, including pending and error."""

import pytest

from frontier_intel.llm import budget


def seed(conn, status: str, cost: float) -> None:
    conn.execute(
        "INSERT INTO llm_runs (task, subject_id, model, prompt_version, status,"
        " cost_usd, created_at) VALUES ('t','s','m','v1',?,?,'now')",
        (status, cost),
    )
    conn.commit()


def test_pending_and_error_rows_count_toward_spend(conn):
    seed(conn, "ok", 1.0)
    seed(conn, "pending", 2.0)  # crash orphan: estimate stands in
    seed(conn, "error", 0.5)  # failed calls still bill
    assert budget.spent_usd(conn) == pytest.approx(3.5)


def test_check_raises_only_when_ceiling_breached(conn):
    seed(conn, "ok", budget.CEILING_USD - 1.0)
    budget.check(conn, 0.5)  # fits
    with pytest.raises(budget.BudgetExceededError):
        budget.check(conn, 1.5)
