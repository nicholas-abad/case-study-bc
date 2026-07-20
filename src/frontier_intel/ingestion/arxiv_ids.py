"""[PURE] arXiv-ID regex patterns, shared across ingestion sources.

These id-recognition patterns are source-agnostic (they match arXiv IDs in any
text), so they live here rather than inside a single source package. The HN and
HuggingFace lanes import them directly; the reference-resolution ladder (in the
archived v1 arXiv pipeline) carried its own copy.

New-style IDs are YYMM.4-5 digits; require arXiv context (url/label/eprint
wording) so plain decimals never match, and gate on VALID_YYMM so a bare
`1234.5678` that isn't a real year-month is rejected.
"""

from __future__ import annotations

import re

NEW_ID_URL = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)
NEW_ID_HINTED = re.compile(
    r"(?:arxiv[:\s{]*|abs/|eprint[\s={]*)(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE
)
OLD_ID = re.compile(
    r"(?:arxiv[:\s{]*|arxiv\.org/abs/)([a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)
BARE_NEW_ID = re.compile(r"^(\d{4}\.\d{4,5})(?:v\d+)?$")
VALID_YYMM = re.compile(r"^(9[1-9]|[0-3]\d)(0[1-9]|1[0-2])\.")
