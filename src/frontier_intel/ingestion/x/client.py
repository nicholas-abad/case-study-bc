"""[HTTP] X API v2 user-lookup client — the LICENSED, pay-per-use visibility source.

Official API (Bearer app-only auth), NOT scraping — the ToS-clean door to the X
signal we've otherwise kept as a deliberate gap. Pay-per-use: a user lookup costs
~$0.010/resource (docs.x.com/x-api/getting-started/pricing, 2026-07). This client
BATCHES up to 100 handles per request (fewer requests; cost is still per-resource)
and refuses to spend past a small ceiling.

The endpoint shape (GET /2/users/by?usernames=…&user.fields=public_metrics) is the
long-stable v2 contract; the pay-per-use change is billing, not endpoints. If the
live shape/auth has drifted, it surfaces on the FIRST live call as an error — the
spike gate — and the pure parser + tests never depend on it.
"""

from __future__ import annotations

import logging
import os

import httpx

logger = logging.getLogger(__name__)

BASE = "https://api.x.com/2"
COST_PER_USER_LOOKUP = 0.010  # USD/resource, pay-per-use (verify vs current pricing)
MAX_PER_REQUEST = 100
DEFAULT_CEILING_USD = 2.0  # hard stop; a full xAI-handle run is ~$0.16


class XBudgetError(RuntimeError):
    """Raised before a call that would exceed the X spend ceiling."""


class XClient:
    def __init__(
        self,
        bearer_token: str | None = None,
        http: httpx.Client | None = None,
        ceiling_usd: float = DEFAULT_CEILING_USD,
    ) -> None:
        self.bearer = bearer_token if bearer_token is not None else os.environ.get("X_BEARER_TOKEN")
        self.ceiling_usd = ceiling_usd
        self.spent_usd = 0.0
        self._http = http or httpx.Client(timeout=30)

    @staticmethod
    def estimate_cost(n_handles: int) -> float:
        return n_handles * COST_PER_USER_LOOKUP

    def lookup_users(self, handles: list[str]) -> dict:
        """Raw users/by response for up to 100 handles. Charges the estimated
        cost against the ceiling BEFORE calling (fail-closed on spend)."""
        if not self.bearer:
            raise XBudgetError("no X_BEARER_TOKEN — set it in .env for a live X lookup")
        if len(handles) > MAX_PER_REQUEST:
            raise ValueError(f"{len(handles)} handles > {MAX_PER_REQUEST}/request; batch them")
        cost = self.estimate_cost(len(handles))
        if self.spent_usd + cost > self.ceiling_usd:
            raise XBudgetError(
                f"X lookup would exceed ceiling: "
                f"${self.spent_usd + cost:.2f} > ${self.ceiling_usd:.2f}"
            )
        r = self._http.get(
            f"{BASE}/users/by",
            params={
                "usernames": ",".join(h.lstrip("@") for h in handles),
                "user.fields": "public_metrics,verified,description",
            },
            headers={"Authorization": f"Bearer {self.bearer}"},
        )
        r.raise_for_status()
        self.spent_usd += cost  # only count a call that actually happened
        logger.info(
            "x: looked up %d handles (~$%.2f; total $%.2f)", len(handles), cost, self.spent_usd
        )
        return r.json()

    def close(self) -> None:
        self._http.close()
