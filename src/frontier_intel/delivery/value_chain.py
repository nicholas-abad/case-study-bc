"""[PURE] Loader for config/value_chain.yaml — the only source of tickers.

The LLM classifies onto family keys (schemas.TechniqueKey); this module does
the deterministic key -> value-chain-position/ticker lookup. No LLM output
string is ever used as a ticker (containment boundary, review fix M6).

No module-level file reads: load_value_chain() is called explicitly so the
zone-contract import test stays side-effect free.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_PATH = Path("config/value_chain.yaml")


@dataclass(frozen=True)
class Family:
    key: str
    name: str
    value_accrues: str
    direction: str
    tickers: tuple[str, ...]
    thesis: str
    midlarge: tuple[str, ...] = ()  # mid/large-growth names ($2-100bn) — BIT's mandate band


@dataclass(frozen=True)
class Company:
    """Human reference for a ticker symbol — name, exchange, one-line business.
    Reference data only (not advice); no market cap here (goes stale — the
    Exposure lane supplies a measured, dated cap where one exists)."""

    ticker: str
    name: str
    exchange: str
    note: str


def load_value_chain(path: Path = DEFAULT_PATH) -> dict[str, Family]:
    data = yaml.safe_load(path.read_text())
    families = {}
    for f in data["families"]:
        families[f["key"]] = Family(
            key=f["key"],
            name=f["name"],
            value_accrues=f["value_accrues"],
            direction=f["direction"],
            tickers=tuple(f.get("tickers", [])),
            thesis=" ".join(str(f["thesis"]).split()),
            midlarge=tuple(f.get("midlarge_tickers", [])),
        )
    return families


def load_companies(path: Path = DEFAULT_PATH) -> dict[str, Company]:
    """ticker -> Company, from the `companies:` block. Empty if absent (older
    config): callers fall back to showing the bare ticker."""
    data = yaml.safe_load(path.read_text())
    out: dict[str, Company] = {}
    for ticker, c in (data.get("companies") or {}).items():
        out[ticker] = Company(
            ticker=ticker,
            name=c.get("name", ticker),
            exchange=c.get("exchange", ""),
            note=" ".join(str(c.get("note", "")).split()),
        )
    return out
