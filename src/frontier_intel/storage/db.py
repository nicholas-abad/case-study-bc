"""SQLite connection + schema management.

Deliberately no ORM: the schema is one readable SQL file, queries are typed
functions in queries.py. Migrations-lite: schema.sql uses IF NOT EXISTS
throughout, so applying it is always safe and idempotent.
"""

from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path

DEFAULT_DB_PATH = Path("data") / "frontier.sqlite"


def connect(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open (creating if needed) the database and ensure the schema exists."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    schema = resources.files("frontier_intel.storage").joinpath("schema.sql").read_text()
    conn.executescript(schema)
    _migrate(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    """Additive column migrations. IF NOT EXISTS covers new tables but not new
    columns on existing tables; each entry here is (table, column, DDL type)."""
    for table, column, ddl in [
        ("llm_runs", "output_json", "TEXT"),
        # size-weighted report breadth (derived cache; discovery repopulates it)
        ("contributor_signals", "report_credit", "REAL NOT NULL DEFAULT 0.0"),
        # card -> paper link (arXiv id extracted from the card text)
        ("model_cards", "paper_arxiv_id", "TEXT"),
        # adoption credit: built-a-widely-used-model signal (adoption.credit_contributors)
        ("contributor_signals", "adoption_credit", "REAL NOT NULL DEFAULT 0.0"),
        # crowd attention on a lead (HN points+comments) — the rumor-tier
        # materiality weight (hn/chatter_pipeline)
        ("move_leads", "attention", "INTEGER"),
        # x_posts: NULL = lab org post; set = an individual's post (x/person_pipeline)
        ("x_posts", "entity_id", "INTEGER"),
    ]:
        # table/column are interpolated (SQLite can't bind identifiers); the list
        # above is hardcoded, but assert plain identifiers so a future non-literal
        # entry can never become an injection vector.
        assert table.isidentifier() and column.isidentifier(), (table, column)
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

    # contributor_signals replaced the binary first/last-author counts with a
    # single U-shaped position_credit. It's a DERIVED cache — discovery repopulates
    # the OpenAlex/report columns and `fi ingest github` repopulates the github
    # columns — so a stale-shape table is dropped and recreated from schema.sql
    # (re-run both passes after an upgrade to fully repopulate).
    cs_cols = {r[1] for r in conn.execute("PRAGMA table_info(contributor_signals)")}
    if cs_cols and "position_credit" not in cs_cols:
        conn.execute("DROP TABLE contributor_signals")
        schema = resources.files("frontier_intel.storage").joinpath("schema.sql").read_text()
        conn.executescript(schema)
    conn.commit()
