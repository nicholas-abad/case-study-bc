"""[PURE] arXiv Atom-feed parsing — the author lists OpenAlex can't see.

OpenAlex fails to index the author lists of some org-authored flagship reports
(GPT-4, the Llama 3 herd, DeepSeek-R1 all return 0 authorships via its DOI
record), but arXiv's OWN Atom metadata carries the full ordered contributor
list. This turns that feed into names; the HTTP fetch lives in client.py.

Ordered, because report author position is a seniority signal downstream (the
scorer voids it only when is_alphabetical flags a surname-ordered list).
"""

from __future__ import annotations

import re

# arXiv wraps EACH result in <entry>…</entry>; the feed itself has no author, so
# scoping author extraction to entries also guards against a stray feed-level name.
_ENTRY = re.compile(r"<entry\b.*?</entry>", re.DOTALL)
_AUTHOR_NAME = re.compile(r"<author>\s*<name>([^<]+)</name>", re.DOTALL)
_ENTRY_ID = re.compile(r"<id>([^<]+)</id>")


def authors_from_atom(xml: str, arxiv_id: str | None = None) -> list[str]:
    """Ordered author names from an arXiv Atom feed. When arxiv_id is given and
    the feed carries multiple entries, restrict to the entry whose <id> contains
    that id (an id_list query returns one, but be robust to search responses)."""
    entries = _ENTRY.findall(xml)
    if arxiv_id and len(entries) > 1:
        matched = [e for e in entries if (m := _ENTRY_ID.search(e)) and arxiv_id in m.group(1)]
        entries = matched or entries
    names: list[str] = []
    for entry in entries:
        names.extend(n.strip() for n in _AUTHOR_NAME.findall(entry) if n.strip())
    return names
