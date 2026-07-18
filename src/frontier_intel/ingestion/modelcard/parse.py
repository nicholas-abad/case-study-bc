"""[PURE] Model/system-card parsing — HF card frontmatter + text extraction.

A model/system card is LAB-published signal (the brief names it explicitly): it
carries capability claims, benchmarks, and safety evals attributed to the lab, not
a person. This turns a raw HF README (YAML frontmatter + markdown) or a lab-site
page into a clean (model, text) pair for the extraction layer; the HTTP fetch lives
in client.py.
"""

from __future__ import annotations

import re

_FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_HTML_TAG = re.compile(r"<[^>]+>")
_SCRIPT_STYLE = re.compile(
    r"<(script|style|head|nav|footer)[^>]*>.*?</\1>", re.DOTALL | re.IGNORECASE
)
_WS = re.compile(r"\n{3,}")
_BASE_MODEL = re.compile(r"^\s*base_model:\s*(.+?)\s*$", re.MULTILINE)
_LICENSE = re.compile(r"^\s*license:\s*(.+?)\s*$", re.MULTILINE)
_PIPELINE = re.compile(r"^\s*pipeline_tag:\s*(.+?)\s*$", re.MULTILINE)


def strip_frontmatter(card: str) -> tuple[str, dict[str, str]]:
    """Split an HF README into (body, frontmatter_fields). Frontmatter is the
    leading `---`-delimited YAML; we pull a few high-signal fields (license,
    base_model, pipeline_tag) without a full YAML parse."""
    m = _FRONTMATTER.search(card)
    if not m:
        return card.strip(), {}
    fm = m.group(1)
    fields = {}
    _specs = (("license", _LICENSE), ("base_model", _BASE_MODEL), ("pipeline_tag", _PIPELINE))
    for key, rx in _specs:
        hit = rx.search(fm)
        if hit:
            fields[key] = hit.group(1).strip().strip("\"'")
    return card[m.end():].strip(), fields


def clean_card_text(text: str, *, is_html: bool = False) -> str:
    """Card body as readable plain text. HTML (lab-site pages) is de-tagged
    (script/style/nav dropped first); markdown is left largely intact."""
    if is_html:
        text = _SCRIPT_STYLE.sub(" ", text)
        text = _HTML_TAG.sub(" ", text)
    return _WS.sub("\n\n", text).strip()
