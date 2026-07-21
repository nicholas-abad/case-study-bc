"""One-off: fetch REAL titles for the landmark reports into config/landmark_reports.yaml.

The 21 landmark reports in `report_authorships` (GPT-4, Llama 3, DeepSeek-R1,
Constitutional AI, Chinchilla, ...) predate the citation corpus in `papers`, so
their titles live nowhere in the DB. The scoring-validation dossier needs the
real title of each report as evidence — and we must NOT fabricate titles. This
pulls them once from arXiv's Atom metadata (free, polite ~1 req/3s) and writes a
small curated YAML the [PURE] dossier builder reads. Re-run only if the landmark
set changes.

    uv run python scripts/build_landmark_titles.py
"""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from frontier_intel.ingestion.arxiv.client import API, USER_AGENT
from frontier_intel.ingestion.arxiv.parse import card_meta_from_atom
from frontier_intel.ingestion.throttle import Throttle
from frontier_intel.storage import connect

OUT = Path("config/landmark_reports.yaml")


def main() -> None:
    conn = connect()
    ids = [
        r["arxiv_id"]
        for r in conn.execute(
            "SELECT DISTINCT arxiv_id FROM report_authorships ORDER BY arxiv_id"
        )
    ]
    print(f"fetching titles for {len(ids)} landmark reports from arXiv...")
    throttle = Throttle(3.0)
    http = httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=40)
    reports: dict[str, dict[str, str]] = {}
    for aid in ids:
        throttle.wait()
        try:
            r = http.get(API, params={"id_list": aid, "max_results": 1})
            r.raise_for_status()
            meta = card_meta_from_atom(r.text)
        except httpx.HTTPError as e:
            print(f"  {aid}: FETCH FAILED ({e})")
            continue
        if not meta or not meta["title"]:
            print(f"  {aid}: no title in feed")
            continue
        reports[aid] = {"title": meta["title"], "year": (meta["published"] or "")[:4]}
        print(f"  {aid}: {meta['title'][:70]}  ({reports[aid]['year']})")
    http.close()

    OUT.write_text(
        "# Landmark-report titles for the scoring-validation dossier — fetched once\n"
        "# from arXiv (scripts/build_landmark_titles.py). These reports predate the\n"
        "# `papers` citation corpus, so their titles are curated here. Real titles\n"
        "# only; do not hand-edit.\n"
        + yaml.safe_dump({"reports": reports}, sort_keys=True, allow_unicode=True)
    )
    print(f"\nwrote {len(reports)}/{len(ids)} → {OUT}")


if __name__ == "__main__":
    main()
