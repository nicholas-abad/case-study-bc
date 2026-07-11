"""Polite rate limiting with backoff + jitter.

arXiv's stated politeness rule is ~1 request / 3 seconds. We honor it
per-host, with exponential backoff on failures and jitter to avoid
thundering-herd retries.
"""

from __future__ import annotations

import random
import time


class Throttle:
    def __init__(self, min_interval_seconds: float = 3.0) -> None:
        self.min_interval = min_interval_seconds
        self._last_request: float = 0.0
        self._consecutive_failures: int = 0

    def wait(self) -> None:
        """Block until it's polite to make the next request."""
        backoff = 0.0
        if self._consecutive_failures:
            backoff = min(60.0, 2.0**self._consecutive_failures) + random.uniform(0, 1)
        elapsed = time.monotonic() - self._last_request
        sleep_for = max(0.0, self.min_interval - elapsed) + backoff
        if sleep_for > 0:
            time.sleep(sleep_for)
        self._last_request = time.monotonic()

    def record_success(self) -> None:
        self._consecutive_failures = 0

    def record_failure(self) -> None:
        self._consecutive_failures += 1

    @property
    def circuit_open(self) -> bool:
        """After 6 consecutive failures, stop hammering the source."""
        return self._consecutive_failures >= 6
