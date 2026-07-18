"""[HTTP] Model/system-card fetching — HuggingFace API + hardened lab-site fetch.

Three tiers (smoke-measured 2026-07-18):
  * HuggingFace: /api/models/{id} gives downloads + lastModified (a free adoption +
    recency signal); /{id}/raw/main/README.md gives the card. Gated repos (Meta/
    Llama) 401 on the README -> we keep the metadata, flag gated, skip the body.
  * arXiv: OpenAI's system cards (GPT-4o/o1/GPT-5) are posted to arXiv — reliable,
    no bot-block — so we fetch title+abstract+date there rather than fight
    openai.com's Cloudflare wall (403, and Wayback has no snapshot of it).
  * lab-site cards (Anthropic): a plain page fetch, with a real Wayback fallback
    (via WaybackClient CDX+snapshot) for a future bot-block.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from frontier_intel.ingestion.arxiv.parse import card_meta_from_atom
from frontier_intel.ingestion.throttle import Throttle
from frontier_intel.ingestion.wayback.client import WaybackClient

HF_API = "https://huggingface.co/api/models/{id}"
HF_CARD = "https://huggingface.co/{id}/raw/main/README.md"
ARXIV_API = "https://export.arxiv.org/api/query"
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
}


@dataclass(frozen=True)
class RawCard:
    model: str
    url: str
    text: str | None
    downloads: int | None
    published_at: str | None
    gated: bool


class ModelCardClient:
    def __init__(
        self,
        http: httpx.Client | None = None,
        min_interval: float = 0.5,
        wayback: WaybackClient | None = None,
    ) -> None:
        self._throttle = Throttle(min_interval)
        self._http = http or httpx.Client(headers=BROWSER, follow_redirects=True, timeout=30)
        self._wayback = wayback  # lazily created in site_card if needed

    def arxiv_card(self, arxiv_id: str) -> RawCard | None:
        """A system card posted to arXiv (title + abstract + date). Used for
        OpenAI's cards, which openai.com bot-blocks and Wayback hasn't archived."""
        self._throttle.wait()
        try:
            r = self._http.get(ARXIV_API, params={"id_list": arxiv_id, "max_results": "1"})
            r.raise_for_status()
        except httpx.HTTPError:
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        meta = card_meta_from_atom(r.text)
        if not meta or not meta.get("title"):
            return None
        return RawCard(
            model=meta["title"],
            url=f"https://arxiv.org/abs/{arxiv_id}",
            text=meta.get("abstract") or None,
            downloads=None,
            published_at=meta.get("published") or None,
            gated=False,
        )

    def hf_card(self, model_id: str) -> RawCard | None:
        """HF model card + adoption/recency metadata. text=None (gated=True) if the
        README is license-walled; None only on a hard metadata failure."""
        self._throttle.wait()
        try:
            meta = self._http.get(HF_API.format(id=model_id))
            meta.raise_for_status()
            m = meta.json()
        except (httpx.HTTPError, ValueError):
            self._throttle.record_failure()
            return None
        self._throttle.record_success()
        card = self._http.get(HF_CARD.format(id=model_id))
        gated = card.status_code in (401, 403)
        return RawCard(
            model=model_id,
            url=f"https://huggingface.co/{model_id}",
            text=card.text if card.status_code == 200 else None,
            downloads=m.get("downloads"),
            published_at=(m.get("lastModified") or "")[:10] or None,
            gated=gated,
        )

    def site_card(self, url: str) -> str | None:
        """A lab-site card page (HTML), browser-headered; on a hard block, a REAL
        Wayback fallback via WaybackClient (CDX -> latest snapshot), not a guessed
        URL. None if both the live page and the archive are unavailable."""
        self._throttle.wait()
        try:
            r = self._http.get(url)
            if r.status_code == 200 and len(r.text) > 500:
                self._throttle.record_success()
                return r.text
        except httpx.HTTPError:
            pass
        self._wayback = self._wayback or WaybackClient()
        snaps = self._wayback.cdx(url, limit=3)
        if snaps:
            ts, original = snaps[-1]  # latest archived snapshot
            html = self._wayback.snapshot(ts, original)
            if html and len(html) > 500:
                self._throttle.record_success()
                return html
        self._throttle.record_failure()
        return None

    def close(self) -> None:
        self._http.close()
        if self._wayback:
            self._wayback.close()
