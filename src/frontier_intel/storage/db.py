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
    return conn
