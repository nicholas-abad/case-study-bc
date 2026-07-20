"""[HTTP] Wikidata client — QID lookup + entity JSON for employment history.

Wikimedia enforces a robot policy: a NON-compliant User-Agent gets a 403 on
every endpoint (search AND EntityData) — the exact trap an early probe hit. The
policy-compliant UA below (client + contact + library) restores access. We
throttle politely via the shared Throttle.
"""

from __future__ import annotations

import httpx

from frontier_intel.ingestion.throttle import Throttle

API = "https://www.wikidata.org/w/api.php"
ENTITY = "https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
# Wikimedia-policy format: <client>/<ver> (<contact>) <lib>/<ver>
USER_AGENT = (
    "frontier-intel-research/0.1 (https://github.com/frontier-intel; research contact) httpx/0.27"
)


class WikidataClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 1.5) -> None:
        self._throttle = Throttle(min_interval)
        self._http = http or httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30
        )

    def _json(self, url: str, **params) -> dict | None:
        if self._throttle.circuit_open:
            return None
        self._throttle.wait()
        try:
            r = self._http.get(url, params=params or None)
            r.raise_for_status()
        except httpx.HTTPError:
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        if "json" not in r.headers.get("content-type", ""):
            return None
        return r.json()

    def qid_for(self, name: str) -> str | None:
        """Best-match item QID for a person name (first search hit), or None."""
        data = self._json(
            API, action="wbsearchentities", search=name, language="en", type="item", format="json"
        )
        hits = (data or {}).get("search", [])
        return hits[0]["id"] if hits else None

    def entity(self, qid: str) -> dict | None:
        """Full entity JSON (claims incl. P108 employment), or None."""
        return self._json(ENTITY.format(qid=qid))

    def close(self) -> None:
        self._http.close()
