"""Frontier Intel CLI. Every justfile recipe calls through here."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, timedelta

import typer

from frontier_intel.storage import connect
from frontier_intel.storage.queries import counts

app = typer.Typer(help="Frontier Lab Intelligence", no_args_is_help=True)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


# Source registry: lazy imports keep CLI startup fast and let adapters land
# in separate branches without touching this dispatch again. The client is
# constructed ONCE per run and shared across the day loop so the throttle's
# inter-request spacing and circuit breaker actually accumulate state
# (per-day construction would reset both every iteration).
def _make(source: str):
    """Return (ingest_day_fn, client_or_None) for a source."""
    if source == "arxiv":
        from frontier_intel.ingestion.arxiv.client import ArxivClient
        from frontier_intel.ingestion.arxiv.pipeline import ingest_day

        return ingest_day, ArxivClient()
    if source == "hn":
        from frontier_intel.ingestion.hn.client import HNClient
        from frontier_intel.ingestion.hn.pipeline import ingest_day

        return ingest_day, HNClient()
    if source == "hf-papers":
        from frontier_intel.ingestion.huggingface.client import HFPapersClient
        from frontier_intel.ingestion.huggingface.pipeline import ingest_day

        return ingest_day, HFPapersClient()
    raise typer.BadParameter(f"unknown source: {source} (known: arxiv, hn, hf-papers)")


# Per-source default lookback windows (days) when --since is omitted.
DEFAULT_LOOKBACK = {"arxiv": 3, "hn": 2, "hf-papers": 7}


@app.command()
def ingest(
    source: str = typer.Argument(help="Source to ingest: arxiv | hn | hf-papers"),
    since: str = typer.Option(
        None, help="Earliest day (YYYY-MM-DD); default: per-source lookback window"
    ),
    until: str = typer.Option(
        None, help="Latest day inclusive; default: same as --since, else today (UTC)"
    ),
    max_eprints: int = typer.Option(None, help="arXiv only: cap e-print downloads per day"),
) -> None:
    """Pull data from a source for a day range. Idempotent; safe to re-run.

    Day semantics are UTC throughout (pipelines define days as UTC windows).
    """
    ingest_day, client = _make(source)
    today = datetime.now(UTC).date()
    lookback = DEFAULT_LOOKBACK.get(source, 3)
    start = date.fromisoformat(since) if since else today - timedelta(days=lookback)
    end = date.fromisoformat(until) if until else (start if since else today)
    if end < start:
        raise typer.BadParameter(f"--until {end} is before --since {start}")

    conn = connect()
    day = start
    try:
        while day <= end:
            # No weekday skip: submissions/features happen 7 days a week; only
            # arXiv *announcements* are weekday-bound (handled by yield floors).
            kwargs: dict = {"client": client}
            if source == "arxiv":
                kwargs["max_eprints"] = max_eprints
            result = ingest_day(conn, day, **kwargs)
            typer.echo(
                f"{day}  seen={result.items_seen} new={result.items_new} errors={result.errors}"
            )
            day += timedelta(days=1)
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    stats = counts(conn)
    typer.echo(f"totals: {stats}")


@app.command()
def detect() -> None:
    """Detect bursts, fetch fired papers' metadata, promote authors, cluster."""
    from frontier_intel.detection.live import (
        cluster_bursts,
        detect_s2_channel,
        fired_paper_ids,
        promote_all_bursts,
    )
    from frontier_intel.registry.accumulator import registry_summary
    from frontier_intel.storage.queries import PaperMeta, upsert_paper

    conn = connect()
    result = detect_s2_channel(conn)
    typer.echo(f"detect[s2]: {result}")

    # fetch author metadata for fired papers we don't hold locally (the
    # accumulator records visible gaps otherwise)
    fired = fired_paper_ids(conn)
    have = (
        {
            r["arxiv_id"]
            for r in conn.execute(
                "SELECT arxiv_id FROM papers WHERE arxiv_id IN ({})".format(
                    ",".join("?" * len(fired))
                ),
                tuple(fired),
            )
        }
        if fired
        else set()
    )
    missing = sorted(fired - have)
    if missing:
        from frontier_intel.ingestion.arxiv.client import ArxivClient, utcnow_iso

        typer.echo(f"fetching metadata for {len(missing)} fired papers ...")
        client = ArxivClient()
        try:
            entries = client.fetch_by_ids(missing)
        finally:
            client.close()
        now = utcnow_iso()
        for e in entries:
            upsert_paper(
                conn,
                PaperMeta(
                    arxiv_id=e.arxiv_id,
                    latest_version=e.version,
                    title=e.title,
                    abstract=e.abstract,
                    primary_category=e.primary_category,
                    categories=e.categories,
                    published_at=e.published_at,
                    updated_at=e.updated_at,
                    retrieved_at=now,
                    authors=e.authors,
                ),
            )
        conn.commit()

    promoted = promote_all_bursts(conn)
    n_clusters = cluster_bursts(conn)
    typer.echo(f"promoted author-links: {promoted}; clusters: {n_clusters}")
    typer.echo(f"registry: {registry_summary(conn)}")


@app.command(name="seed-registry")
def seed_registry() -> None:
    """Load config/seed_registry.yaml into the registry (idempotent)."""
    from datetime import datetime

    import yaml

    from frontier_intel.registry.accumulator import registry_summary, seed_from_config

    conn = connect()
    seed = yaml.safe_load(open("config/seed_registry.yaml"))
    counts = seed_from_config(conn, seed, datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    typer.echo(f"seeded: {counts}")
    typer.echo(f"registry: {registry_summary(conn)}")


@app.command(name="export-registry")
def export_registry() -> None:
    """Write the registry (with provenance) to docs/examples/registry_export.md."""
    from pathlib import Path

    from frontier_intel.registry.export import render_markdown

    conn = connect()
    out = Path("docs/examples/registry_export.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(conn))
    typer.echo(f"registry export -> {out}")


@app.command()
def extract(
    live: bool = typer.Option(
        False,
        "--live",
        help="Actually call the Anthropic API (spends money). Default is a dry-run plan.",
    ),
) -> None:
    """LLM extraction pipeline: canonical docs -> claims -> techniques ->
    split dense clusters -> name -> materiality (order is load-bearing).

    Live mode is an explicit flag, never inferred from credential presence.
    The budget module hard-stops the run before the ceiling is breached.
    """
    from frontier_intel.extraction.tasks import (
        PROMPT_VERSIONS,
        build_canonical_docs,
        run_pipeline,
    )
    from frontier_intel.llm import budget
    from frontier_intel.llm.router import ROUTES

    conn = connect()
    if not live:
        stats = build_canonical_docs(conn)  # no API calls; safe in dry-run
        typer.echo(f"canonical docs: {stats}")
        n_papers = conn.execute("SELECT COUNT(DISTINCT paper_id) c FROM bursts").fetchone()["c"]
        done_runs = {
            task: conn.execute(
                "SELECT COUNT(*) c FROM llm_runs WHERE task=? AND prompt_version=? AND status='ok'",
                (task, PROMPT_VERSIONS[task]),
            ).fetchone()["c"]
            for task in ROUTES
        }
        typer.echo(f"DRY RUN — no API calls made. {n_papers} fired papers in scope.")
        typer.echo(f"routing: {ROUTES}")
        typer.echo(f"already-done runs per task (replayed free on --live): {done_runs}")
        typer.echo(
            f"budget: ${budget.spent_usd(conn):.2f} spent of ${budget.CEILING_USD:.2f} ceiling"
        )
        typer.echo(
            "re-run with --live to execute (needs ANTHROPIC_API_KEY exported, or in"
            " .env when run via `just extract-live`)."
        )
        return

    from frontier_intel.llm.client import make_live_caller

    caller = make_live_caller(conn)
    result = run_pipeline(conn, caller)
    for stage, stats in result.items():
        typer.echo(f"{stage}: {stats}")
    typer.echo(f"spend: ${budget.spent_usd(conn):.2f} of ${budget.CEILING_USD:.2f}")


@app.command()
def report(
    persona: str = typer.Option(
        "both",
        "--persona",
        help="investment | ai_team | both",
    ),
    out_dir: str = typer.Option("reports", "--out", help="Directory to write Markdown into."),
    run_at: str = typer.Option(
        "", "--run-at", help="Clustering run to build from (default: latest scored)."
    ),
) -> None:
    """Render the tailored persona report(s) from already-computed data.

    No API calls — reads scored movements + grounded claims and writes
    Markdown. The version pin (v2 materiality/claims, v1 techniques) and the
    honesty rules (filter, direction-with-tickers, verbatim spans, vintage
    stamp) live in delivery/; this command is just wiring.
    """
    from pathlib import Path

    from frontier_intel.delivery.build import build_bundle
    from frontier_intel.delivery.render import PERSONAS, render

    if persona == "both":
        personas = list(PERSONAS)
    elif persona in PERSONAS:
        personas = [persona]
    else:
        raise typer.BadParameter(f"persona must be one of {PERSONAS} or 'both'")

    conn = connect()
    bundle = build_bundle(conn, run_at=run_at or None)
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    for p in personas:
        md = render(bundle, p)
        path = dest / f"{p}.md"
        path.write_text(md, encoding="utf-8")  # reports carry ⚠️/≥/em-dashes
        typer.echo(f"wrote {path} ({len(md.splitlines())} lines)")


@app.command()
def dossier(
    top: int = typer.Option(3, "--top", help="How many top-scored movements to deep-dive."),
    live: bool = typer.Option(
        False, "--live", help="Actually run the agent (spends money). Default is a dry-run plan."
    ),
    out_dir: str = typer.Option(
        "reports/dossiers", "--out", help="Directory for dossier Markdown."
    ),
    max_turns: int = typer.Option(12, "--max-turns", help="Per-dossier agent turn cap."),
) -> None:
    """Deep-dive the top-scored movements with the read-only dossier agent.

    Live mode runs a bounded tool-use loop per movement through the spend
    ledger; the budget module hard-stops before the ceiling. Dry-run prints
    the plan (which movements, model, budget headroom) and makes no API calls.
    """
    from pathlib import Path

    from frontier_intel.delivery.build import MATERIALITY_VERSION, latest_run
    from frontier_intel.llm import budget
    from frontier_intel.llm.router import model_for

    conn = connect()
    run_at = latest_run(conn)
    if run_at is None:
        typer.echo("no scored clustering run — run `fi extract --live` first.")
        raise typer.Exit(1)

    rows = conn.execute(
        """SELECT cn.cluster_key, cn.name, MAX(cm.score) AS top_score
           FROM cluster_names cn
           JOIN cluster_materiality cm
             ON cm.run_at=cn.run_at AND cm.cluster_key=cn.cluster_key
                AND cm.prompt_version=cn.prompt_version
           WHERE cn.run_at=? AND cn.prompt_version=?
           GROUP BY cn.cluster_key, cn.name
           ORDER BY top_score DESC, cn.cluster_key
           LIMIT ?""",
        (run_at, MATERIALITY_VERSION, top),
    ).fetchall()
    model = model_for("dossier")

    if not live:
        typer.echo(f"DRY RUN — no API calls. Would deep-dive {len(rows)} movements ({model}):")
        for r in rows:
            typer.echo(f"  [{r['top_score']}/5] {r['name']}  ({r['cluster_key']})")
        typer.echo(
            f"budget: ${budget.spent_usd(conn):.2f} spent of ${budget.CEILING_USD:.2f} ceiling"
        )
        typer.echo("re-run with --live to execute (needs ANTHROPIC_API_KEY / `just` env).")
        return

    from frontier_intel.dossier.agent import PROMPT_VERSION, persist_dossier, run_dossier
    from frontier_intel.dossier.render import render as render_dossier
    from frontier_intel.dossier.tools import ToolContext
    from frontier_intel.extraction.value_chain import load_value_chain
    from frontier_intel.llm.client import make_live_caller

    families = load_value_chain()
    caller = make_live_caller(conn)
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    for r in rows:
        ctx = ToolContext(
            conn=conn, run_at=run_at, target_cluster_key=r["cluster_key"], families=families
        )
        result = run_dossier(caller, ctx, movement_name=r["name"], model=model, max_turns=max_turns)
        typer.echo(f"{r['name']}: {result.status} · {result.turns} turns · ${result.cost_usd:.3f}")
        if result.status == "ok":
            persist_dossier(conn, ctx, result, model)
            path = dest / f"{r['cluster_key']}.md"
            path.write_text(render_dossier(result.resolved), encoding="utf-8")
            typer.echo(f"  wrote {path}")
        if result.status == "budget":
            break
    typer.echo(
        f"spend: ${budget.spent_usd(conn):.2f} of ${budget.CEILING_USD:.2f} "
        f"(dossier prompt {PROMPT_VERSION})"
    )


@app.command()
def status() -> None:
    """Row counts across all tables."""
    conn = connect()
    for table, count in counts(conn).items():
        typer.echo(f"{table:>20}  {count}")


if __name__ == "__main__":
    app()
