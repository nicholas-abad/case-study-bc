"""[PURE] Corroboration gate: backward-looking HN confirmation.

protocol.yaml (scoring.corroboration_gate): the window is [-14, 0] days
relative to the detector fire — the gate may only look BACKWARD; a
confirmation that arrives after the fire is future information the live
system would not have at alert time (lookahead leak closed after the
methodology review). Coverage bias (HN covers systems/LLM work, not
theory) is a documented scope restriction; the harness reports fire rates
with the gate on AND off.
"""

from __future__ import annotations

from datetime import date, timedelta

GATE_WINDOW_DAYS = 14


def hn_gate(fire_date: date, hn_event_dates: list[date]) -> bool:
    """True if any HN signal exists in [fire - 14d, fire]."""
    lo = fire_date - timedelta(days=GATE_WINDOW_DAYS)
    return any(lo <= d <= fire_date for d in hn_event_dates)
