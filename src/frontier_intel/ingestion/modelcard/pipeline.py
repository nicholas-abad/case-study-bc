"""Model/system-card ingestion -> model_cards, attributed to the LAB.

The brief: "A lot of the highest-value signal is published by the lab, not a named
person" — model & system cards carry capability claims, benchmarks, and safety
evals. This lane tracks the LAB as a first-class entity: HF model cards for the
open-weight labs (with downloads as an adoption signal) + curated system-card URLs
for the closed labs (OpenAI/Anthropic). Cards feed the extraction layer; the raw
body is stored so extraction can cite it. Idempotent (upsert by natural_key).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.modelcard.client import ModelCardClient
from frontier_intel.ingestion.modelcard.parse import clean_card_text, strip_frontmatter

logger = logging.getLogger(__name__)
SOURCE = "modelcard"

# Curated flagship model cards per lab. HF ids for open-weight labs (structured +
# downloads); a gated repo (Meta/Llama) stores metadata with the body flagged gated.
LAB_HF_MODELS: dict[str, list[str]] = {
    "deepseek": ["deepseek-ai/DeepSeek-R1", "deepseek-ai/DeepSeek-V3"],
    "qwen": ["Qwen/Qwen2.5-72B-Instruct"],
    "mistral": ["mistralai/Mixtral-8x7B-Instruct-v0.1", "mistralai/Mistral-7B-Instruct-v0.3"],
    "meta_fair": ["meta-llama/Llama-3.3-70B-Instruct"],  # gated -> metadata only
    "google_deepmind": ["google/gemma-2-27b-it"],
    "openai": ["openai/gpt-oss-120b"],  # open-weight release, if published on HF
}
# OpenAI's SYSTEM cards live on arXiv (openai.com is Cloudflare-walled and Wayback
# has no snapshot) — reliable, structured, with a real abstract + date.
LAB_ARXIV_CARDS: dict[str, list[str]] = {
    "openai": ["2410.21276", "2412.16720", "2601.03267"],  # GPT-4o, o1, GPT-5 system cards
}
# Curated system-card URLs for labs whose pages fetch cleanly (Wayback fallback).
LAB_SITE_CARDS: dict[str, list[str]] = {
    "anthropic": ["https://www.anthropic.com/model-card"],
}


def _upsert(conn, *, nk, lab, kind, source, model, url, downloads, published, text, gated, now):
    conn.execute(
        """INSERT INTO model_cards
             (natural_key, lab_key, kind, source, model, url, downloads, published_at,
              text, gated, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(natural_key) DO UPDATE SET
             downloads=excluded.downloads, published_at=excluded.published_at,
             text=COALESCE(excluded.text, model_cards.text), gated=excluded.gated,
             retrieved_at=excluded.retrieved_at""",
        (nk, lab, kind, source, model, url, downloads, published, text, 1 if gated else 0, now),
    )


def ingest(conn: sqlite3.Connection, *, client: ModelCardClient | None = None) -> IngestResult:
    own = client is None
    client = client or ModelCardClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    seen = new = errors = 0
    try:
        for lab, ids in LAB_HF_MODELS.items():
            for mid in ids:
                card = client.hf_card(mid)
                if card is None:
                    errors += 1
                    continue
                seen += 1
                body, _fm = strip_frontmatter(card.text) if card.text else ("", {})
                _upsert(conn, nk=f"hf:{mid}", lab=lab, kind="model_card", source="huggingface",
                        model=mid, url=card.url, downloads=card.downloads,
                        published=card.published_at, text=body or None, gated=card.gated, now=now)
                new += 1
            conn.commit()
        for lab, ids in LAB_ARXIV_CARDS.items():
            for aid in ids:
                card = client.arxiv_card(aid)
                if card is None:
                    errors += 1
                    continue
                seen += 1
                _upsert(conn, nk=f"arxiv:{aid}", lab=lab, kind="system_card", source="arxiv",
                        model=card.model, url=card.url, downloads=None,
                        published=card.published_at, text=card.text, gated=False, now=now)
                new += 1
            conn.commit()
        for lab, urls in LAB_SITE_CARDS.items():
            for url in urls:
                html = client.site_card(url)
                if html is None:
                    errors += 1
                    continue
                seen += 1
                _upsert(conn, nk=f"url:{url}", lab=lab, kind="system_card", source="lab_site",
                        model=None, url=url, downloads=None, published=None,
                        text=clean_card_text(html, is_html=True), gated=False, now=now)
                new += 1
            conn.commit()
    finally:
        if own:
            client.close()
    logger.info("modelcard: %d cards (%d errors)", new, errors)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
