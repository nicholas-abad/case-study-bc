"""Model/system-card parsing + pipeline persistence (mocked; no network)."""

from __future__ import annotations

from frontier_intel.ingestion.modelcard.client import RawCard
from frontier_intel.ingestion.modelcard.parse import clean_card_text, strip_frontmatter
from frontier_intel.ingestion.modelcard.pipeline import ingest
from frontier_intel.storage import connect

HF_README = """---
license: mit
base_model: deepseek-ai/DeepSeek-V3-Base
pipeline_tag: text-generation
---

# DeepSeek-R1

We introduce DeepSeek-R1, trained via large-scale RL.



Benchmarks: AIME 79.8.
"""


def test_strip_frontmatter_pulls_fields_and_body():
    body, fm = strip_frontmatter(HF_README)
    assert fm["license"] == "mit" and fm["base_model"] == "deepseek-ai/DeepSeek-V3-Base"
    assert body.startswith("# DeepSeek-R1")
    assert "---" not in body.split("\n")[0]  # frontmatter delimiters gone


def test_clean_html_card_strips_tags_and_chrome():
    html = "<head><style>x{}</style></head><body><nav>menu</nav><p>Claude 4 system card.</p></body>"
    out = clean_card_text(html, is_html=True)
    assert "Claude 4 system card." in out
    assert "menu" not in out and "x{}" not in out  # nav + style dropped


class _FakeClient:
    def hf_card(self, mid):
        if "Llama" in mid:  # gated repo: metadata yes, body no
            return RawCard(mid, f"https://huggingface.co/{mid}", None, 725768, "2024-12-21", True)
        return RawCard(
            mid, f"https://huggingface.co/{mid}", HF_README, 8855476, "2025-03-27", False
        )

    def arxiv_card(self, aid):  # OpenAI system cards come from arXiv
        return RawCard(
            "GPT-4o System Card", f"https://arxiv.org/abs/{aid}",
            "GPT-4o is an omni model; we evaluate safety.", None, "2024-10-25", False
        )

    def site_card(self, url):
        return "<p>Claude system card: capabilities and safety evaluations.</p>"

    def close(self):
        pass


def test_pipeline_stores_cards_attributed_to_lab(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=_FakeClient())
    assert res.source == "modelcard" and res.items_new > 0

    # HF card: body + downloads + lab attribution
    r1 = conn.execute(
        "SELECT lab_key, kind, downloads, gated, text FROM model_cards WHERE natural_key=?",
        ("hf:deepseek-ai/DeepSeek-R1",),
    ).fetchone()
    assert r1["lab_key"] == "deepseek" and r1["kind"] == "model_card"
    assert r1["downloads"] == 8855476 and r1["gated"] == 0
    assert "DeepSeek-R1" in r1["text"]

    # gated (Meta): metadata kept, body null, gated flagged
    g = conn.execute(
        "SELECT downloads, text, gated FROM model_cards WHERE natural_key=?",
        ("hf:meta-llama/Llama-3.3-70B-Instruct",),
    ).fetchone()
    assert g["gated"] == 1 and g["text"] is None and g["downloads"] == 725768

    # OpenAI system card from arXiv (openai.com is bot-walled)
    o = conn.execute(
        "SELECT lab_key, kind, source, text FROM model_cards WHERE natural_key LIKE 'arxiv:%'"
    ).fetchone()
    assert o["lab_key"] == "openai" and o["kind"] == "system_card" and o["source"] == "arxiv"
    assert "GPT-4o" in o["text"]

    # Anthropic lab-site card stored as system_card
    s = conn.execute(
        "SELECT lab_key, kind, source FROM model_cards WHERE natural_key LIKE 'url:%'"
    ).fetchone()
    assert s["lab_key"] == "anthropic" and s["kind"] == "system_card" and s["source"] == "lab_site"

    # idempotent
    n = conn.execute("SELECT COUNT(*) n FROM model_cards").fetchone()["n"]
    ingest(conn, client=_FakeClient())
    assert conn.execute("SELECT COUNT(*) n FROM model_cards").fetchone()["n"] == n


def test_card_meta_from_atom_parses_arxiv_system_card():
    from frontier_intel.ingestion.arxiv.parse import card_meta_from_atom

    feed = """<feed><entry>
      <id>http://arxiv.org/abs/2410.21276v1</id>
      <title>GPT-4o System Card</title>
      <summary>GPT-4o is an autoregressive omni model. We evaluate safety.</summary>
      <published>2024-10-25T00:00:00Z</published>
    </entry></feed>"""
    m = card_meta_from_atom(feed)
    assert m["title"] == "GPT-4o System Card"
    assert m["abstract"].startswith("GPT-4o is an autoregressive")
    assert m["published"] == "2024-10-25"
