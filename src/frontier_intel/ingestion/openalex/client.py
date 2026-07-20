"""[HTTP] OpenAlex Graph API client — the register-first discovery backbone.

Free, no key (a `mailto` earns the polite pool). Provides:
  * resolve_institution(name)      -> OpenAlex institution id
  * recent_work_authors(inst, ...) -> authors on the lab's RECENT works (precise
    discovery incl. the layer-below; each carries a disambiguated author id = the
    ER canonical key), ranked by how many recent lab works they appear on
  * work_authors_by_arxiv(id)      -> a paper's full author list (roster ground truth)
  * author_affiliations(author_id) -> institution history (currency / moves)

Design note (verified live before building): the institution->authors endpoint
is noisy (lifetime affiliation + visitors + disambiguation errors), so discovery
is WORKS-based — authors who actually published under the lab affiliation in the
window. Every page is fetched politely with backoff.
"""

from __future__ import annotations

import time
import urllib.parse
from dataclasses import dataclass

import httpx

API = "https://api.openalex.org"
MAILTO = "research@frontier-intel.example"  # polite-pool identifier (not a secret)
USER_AGENT = "frontier-intel/0.1 (register discovery; polite; contact via repo)"


@dataclass(frozen=True)
class InstitutionRef:
    openalex_id: str  # short id, e.g. "I4210161460"
    display_name: str
    country: str | None


@dataclass(frozen=True)
class DiscoveredAuthor:
    openalex_id: str  # short id, e.g. "A5012345678" — the ER canonical key
    name: str
    lab_works: int  # how many of the lab's recent works this author appears on
    total_works: int


class OpenAlexClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 0.12) -> None:
        self.min_interval = min_interval
        self._last = 0.0
        self._http = http or httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=40
        )

    def close(self) -> None:
        self._http.close()

    def _get(self, path: str, params: dict) -> dict:
        params = {**params, "mailto": MAILTO}
        url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
        for attempt in range(5):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self._http.get(url)
                if r.status_code == 429:
                    time.sleep(2 + 2 * attempt)
                    continue
                r.raise_for_status()
                return r.json()
            except httpx.HTTPError:
                if attempt == 4:
                    raise
                time.sleep(1 + attempt)
        raise RuntimeError("unreachable")

    @staticmethod
    def _short(oa_id: str) -> str:
        return oa_id.rstrip("/").split("/")[-1]

    def resolve_institution(self, name: str) -> InstitutionRef | None:
        data = self._get("institutions", {"search": name, "per_page": 1})
        hits = data.get("results", [])
        if not hits:
            return None
        h = hits[0]
        return InstitutionRef(self._short(h["id"]), h["display_name"], h.get("country_code"))

    def recent_work_authors(
        self,
        institution_id: str,
        *,
        since: str,
        max_works: int = 200,
        exclude_arxiv: set[str] | None = None,
        require_affiliation: bool = False,
    ) -> list[DiscoveredAuthor]:
        """Authors on the institution's works published on/after `since` (YYYY-MM-DD).
        `lab_works` counts a person's appearances on the lab's works — threshold it
        (>=2) for a precision/recall balance that survives OpenAlex's institution-id
        fragmentation (Google / Google DeepMind / DeepMind-UK are distinct ids, so a
        strict per-authorship exact-id match drops real members). Set
        require_affiliation=True for the strict (higher-precision, lower-recall)
        variant. `exclude_arxiv` drops reports (e.g. gold rosters) to keep recall
        non-circular."""
        exclude_arxiv = exclude_arxiv or set()
        by_author: dict[str, dict] = {}
        per_page = 200
        cursor = "*"
        fetched = 0
        while fetched < max_works and cursor:
            data = self._get(
                "works",
                {
                    "filter": f"authorships.institutions.id:{institution_id},"
                    f"from_publication_date:{since}",
                    "select": "id,ids,authorships",
                    "per_page": per_page,
                    "cursor": cursor,
                },
            )
            results = data.get("results", [])
            cursor = data.get("meta", {}).get("next_cursor")
            for w in results:
                fetched += 1
                arxiv = (w.get("ids") or {}).get("arxiv")
                if arxiv and self._short(arxiv) in exclude_arxiv:
                    continue
                for a in w.get("authorships", []):
                    if require_affiliation:
                        inst_ids = {
                            self._short(i["id"]) for i in a.get("institutions", []) if i.get("id")
                        }
                        if institution_id not in inst_ids:
                            continue  # strict: only authorships WITH the exact lab id
                    au = a.get("author", {})
                    aid = au.get("id")
                    if not aid:
                        continue
                    aid = self._short(aid)
                    rec = by_author.setdefault(aid, {"name": au.get("display_name", ""), "lab": 0})
                    rec["lab"] += 1
            if not results:
                break
        out = [
            DiscoveredAuthor(openalex_id=aid, name=r["name"], lab_works=r["lab"], total_works=0)
            for aid, r in by_author.items()
        ]
        out.sort(key=lambda a: -a.lab_works)
        return out

    def work_authors_by_arxiv(self, arxiv_id: str) -> list[str] | None:
        """Full author-name list for a paper (roster-recall ground truth)."""
        doi = f"10.48550/arXiv.{arxiv_id}"
        try:
            w = self._get(f"works/doi:{doi}", {"select": "authorships"})
        except httpx.HTTPError:
            return None
        return [a["author"]["display_name"] for a in w.get("authorships", []) if a.get("author")]

    def author_affiliations(self, author_id: str) -> list[dict]:
        """Institution affiliations with year ranges (currency / move detection)."""
        a = self._get(f"authors/{author_id}", {"select": "affiliations"})
        out = []
        for aff in a.get("affiliations", []):
            inst = aff.get("institution", {})
            out.append(
                {
                    "institution_id": self._short(inst.get("id", "")),
                    "institution": inst.get("display_name"),
                    "years": sorted(aff.get("years", []) or []),
                }
            )
        return out
