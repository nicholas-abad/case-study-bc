"""Frontier Intel CLI. Every justfile recipe calls through here."""

from __future__ import annotations

import logging
from datetime import date, timedelta

import typer

from frontier_intel.storage import connect
from frontier_intel.storage.queries import counts

app = typer.Typer(help="Frontier Lab Intelligence", no_args_is_help=True)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


# Source registry: name -> lazy day-ingest callable. Lazy imports keep CLI
# startup fast and let adapters land in separate branches without touching
# this dispatch again.
def _ingest_day_fn(source: str):
    if source == "arxiv":
        from frontier_intel.ingestion.arxiv.pipeline import ingest_day

        return ingest_day
    if source == "hn":
        from frontier_intel.ingestion.hn.pipeline import ingest_day

        return ingest_day
    if source == "hf-papers":
        from frontier_intel.ingestion.huggingface.pipeline import ingest_day

        return ingest_day
    raise typer.BadParameter(f"unknown source: {source} (known: arxiv, hn, hf-papers)")


# Per-source default lookback windows (days) when --since is omitted.
DEFAULT_LOOKBACK = {"arxiv": 3, "hn": 2, "hf-papers": 7}


@app.command()
def ingest(
    source: str = typer.Argument(help="Source to ingest: arxiv | hn | hf-papers"),
    since: str = typer.Option(None, help="Earliest day (YYYY-MM-DD); default: per-source window"),
    until: str = typer.Option(None, help="Latest day inclusive; default: today"),
    max_eprints: int = typer.Option(None, help="arXiv only: cap e-print downloads per day"),
) -> None:
    """Pull data from a source for a day range. Idempotent; safe to re-run.

    Explicit --since/--until always win over the per-source default window.
    """
    ingest_day = _ingest_day_fn(source)
    lookback = DEFAULT_LOOKBACK.get(source, 3)
    start = date.fromisoformat(since) if since else date.today() - timedelta(days=lookback)
    end = date.fromisoformat(until) if until else (start if since else date.today())

    conn = connect()
    day = start
    while day <= end:
        # No weekday skip: submissions/features happen 7 days a week; only
        # arXiv *announcements* are weekday-bound (handled by yield floors).
        kwargs = {"max_eprints": max_eprints} if source == "arxiv" else {}
        result = ingest_day(conn, day, **kwargs)
        typer.echo(f"{day}  seen={result.items_seen} new={result.items_new} errors={result.errors}")
        day += timedelta(days=1)
    stats = counts(conn)
    typer.echo(f"totals: {stats}")


@app.command()
def status() -> None:
    """Row counts across all tables."""
    conn = connect()
    for table, count in counts(conn).items():
        typer.echo(f"{table:>20}  {count}")


if __name__ == "__main__":
    app()
