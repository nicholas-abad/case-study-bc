"""[HTTP] arXiv Atom API client — author lists for OpenAlex-blind reports.

A thin, polite fallback behind OpenAlex in report discovery: when OpenAlex
returns 0 authorships for a landmark paper (org-authored reports like GPT-4 /
Llama 3 / DeepSeek-R1), arXiv's own metadata still has the full list. arXiv asks
for ~1 request / 3s — honored via the shared Throttle.
"""

from __future__ import annotations

import httpx

from frontier_intel.ingestion.arxiv.parse import authors_from_atom
from frontier_intel.ingestion.throttle import Throttle

API = "https://export.arxiv.org/api/query"
USER_AGENT = "frontier-intel/0.1 (register discovery; polite; contact via repo)"


class ArxivClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 3.0) -> None:
        self._throttle = Throttle(min_interval)
        # follow_redirects: the http:// endpoint 302s to https and drops the body
        # otherwise (the exact bug that made an early probe return 0 authors).
        self._http = http or httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=40
        )

    def authors_by_arxiv(self, arxiv_id: str) -> list[str] | None:
        """Full ordered author list for a paper, or None on fetch failure."""
        if self._throttle.circuit_open:
            return None
        self._throttle.wait()
        try:
            r = self._http.get(API, params={"id_list": arxiv_id, "max_results": 1})
            r.raise_for_status()
        except httpx.HTTPError:
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        return authors_from_atom(r.text, arxiv_id) or None

    def close(self) -> None:
        self._http.close()
