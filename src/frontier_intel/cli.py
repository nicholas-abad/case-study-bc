"""Frontier Intel CLI. Every justfile recipe calls through here."""

from __future__ import annotations

import logging
from datetime import date, timedelta

import typer

from frontier_intel.storage import connect
from frontier_intel.storage.queries import counts

app = typer.Typer(help="Frontier Lab Intelligence", no_args_is_help=True)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


@app.command()
def ingest(
    source: str = typer.Argument(help="Source to ingest (currently: arxiv)"),
    since: str = typer.Option(None, help="Earliest submission day (YYYY-MM-DD); default 3d ago"),
    until: str = typer.Option(None, help="Latest submission day inclusive; default: same as since"),
    max_eprints: int = typer.Option(None, help="Cap e-print downloads per day (testing)"),
) -> None:
    """Pull data from a source for a day range. Idempotent; safe to re-run."""
    if source != "arxiv":
        raise typer.BadParameter(f"unknown source: {source}")
    from frontier_intel.ingestion.arxiv.pipeline import ingest_day

    start = date.fromisoformat(since) if since else date.today() - timedelta(days=3)
    end = date.fromisoformat(until) if until else start

    conn = connect()
    day = start
    while day <= end:
        # No weekday skip: arXiv SUBMISSIONS happen 24/7 (only announcements
        # are weekday-bound) — skipping weekends would silently drop papers.
        result = ingest_day(conn, day, max_eprints=max_eprints)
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
