"""[PURE] Extract versionless arXiv IDs from Hacker News hits.

Scans THREE fields of an Algolia hit: url, title, and story_text. Ask/Show HN
text posts carry HTML-escaped links (https:&#x2F;&#x2F;arxiv.org&#x2F;abs&#x2F;...),
so story_text is html.unescape()d BEFORE any regex runs.

Adapts the arXiv-context patterns from ingestion.arxiv.resolve (pure -> pure
import, zone-legal) and adds forms bibliographies never carry but HN links
do: the /html/ renderer URLs, the DOI form doi.org/10.48550/arXiv.<id>, and
textual 'arXiv:<id>' mentions in titles. Versions are stripped; new-style IDs
must pass VALID_YYMM so plain decimals never match.
"""

from __future__ import annotations

import html
import re

from frontier_intel.ingestion.arxiv.resolve import NEW_ID_HINTED, VALID_YYMM

# resolve's URL pattern covers abs|pdf (bibliography reality); HN also links
# the HTML renderer, so /html/ is added here.
NEW_ID_URL = re.compile(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)
DOI_ID = re.compile(r"10\.48550/arxiv\.(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)
OLD_ID = re.compile(
    r"(?:arxiv[:\s]+|arxiv\.org/(?:abs|pdf|html)/)([a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)

# NEW_ID_HINTED covers the textual 'arXiv:2312.00752' title form.
NEW_ID_PATTERNS = (NEW_ID_URL, DOI_ID, NEW_ID_HINTED)


def extract_arxiv_ids(hit: dict) -> set[str]:
    """All versionless arXiv IDs one hit mentions, across url/title/story_text."""
    fields = (
        hit.get("url") or "",
        hit.get("title") or "",
        html.unescape(hit.get("story_text") or ""),
    )
    ids: set[str] = set()
    for text in fields:
        for pattern in NEW_ID_PATTERNS:
            ids.update(m for m in pattern.findall(text) if VALID_YYMM.match(m))
        ids.update(OLD_ID.findall(text))
    return ids
