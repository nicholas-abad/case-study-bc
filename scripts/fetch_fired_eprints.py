"""Fetch e-prints for every fired (bursting) paper.

Data acquisition for the extraction branch: claim extraction grounds against
abstract + intro/conclusion sections, which live in the LaTeX source. Cache-first
via ArxivClient.fetch_eprint (1 req/3s politeness); resumable — re-running skips
papers whose e-print blob is already on disk.

Usage: uv run python scripts/fetch_fired_eprints.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from frontier_intel.ingestion.arxiv.client import ArxivClient  # noqa: E402
from frontier_intel.storage.db import connect  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("fetch_fired_eprints")


def main() -> None:
    conn = connect()
    fired = [
        r["paper_id"]
        for r in conn.execute("SELECT DISTINCT paper_id FROM bursts ORDER BY paper_id")
    ]
    logger.info("fired papers: %d", len(fired))
    client = ArxivClient()
    ok, miss = 0, []
    try:
        for pid in fired:
            payload = client.fetch_eprint(pid)
            if payload is None:
                miss.append(pid)
                logger.warning("MISS %s", pid)
            else:
                ok += 1
                logger.info(
                    "OK %s kind=%s tex=%d", pid, payload.source_kind, len(payload.files.tex)
                )
    finally:
        client.close()
    logger.info("done: ok=%d miss=%d", ok, len(miss))
    if miss:
        logger.info("missing ids: %s", " ".join(miss))


if __name__ == "__main__":
    main()
