"""[HTTP] Model/system-card fetching — HuggingFace API + hardened lab-site fetch.

Two tiers (smoke-measured 2026-07-18):
  * HuggingFace: /api/models/{id} gives downloads + lastModified (a free adoption +
    recency signal); /{id}/raw/main/README.md gives the card. Gated repos (Meta/
    Llama) 401 on the README -> we keep the metadata, flag gated, skip the body.
  * lab-site system cards (OpenAI/Anthropic): heterogeneous pages, some bot-block
    (OpenAI 403s a plain client) -> browser headers, and a Wayback fallback for a
    hard block, reusing the same trick as the moves-corroboration fetch.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from frontier_intel.ingestion.throttle import Throttle

HF_API = "https://huggingface.co/api/models/{id}"
HF_CARD = "https://huggingface.co/{id}/raw/main/README.md"
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
}
WAYBACK = "https://web.archive.org/web/2id_/{url}"  # 2id_ = latest snapshot, raw


@dataclass(frozen=True)
class RawCard:
    model: str
    url: str
    text: str | None
    downloads: int | None
    published_at: str | None
    gated: bool


class ModelCardClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 0.5) -> None:
        self._throttle = Throttle(min_interval)
        self._http = http or httpx.Client(headers=BROWSER, follow_redirects=True, timeout=30)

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
        """A lab-site card page (HTML), browser-headered; Wayback fallback on a
        hard block (403/blocked), so a bot-walled OpenAI card is still recoverable."""
        self._throttle.wait()
        try:
            r = self._http.get(url)
            if r.status_code == 200 and len(r.text) > 500:
                self._throttle.record_success()
                return r.text
        except httpx.HTTPError:
            pass
        try:  # Wayback fallback — the archived copy is usually fetchable
            wb = self._http.get(WAYBACK.format(url=url))
            if wb.status_code == 200 and len(wb.text) > 500:
                self._throttle.record_success()
                return wb.text
        except httpx.HTTPError:
            pass
        self._throttle.record_failure()
        return None

    def close(self) -> None:
        self._http.close()
