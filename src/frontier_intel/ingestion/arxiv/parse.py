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


_TITLE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
_SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.DOTALL)
_PUBLISHED = re.compile(r"<published>(.*?)</published>")
_WS = re.compile(r"\s+")


def card_meta_from_atom(xml: str) -> dict[str, str] | None:
    """(title, abstract, published) from a single-entry arXiv Atom feed — used to
    ingest a system card that's posted to arXiv (OpenAI's GPT-4o/o1/GPT-5 cards).
    The FEED has a <title> too, so read from the first <entry>. None if no entry."""
    m = _ENTRY.search(xml)
    entry = m.group(0) if m else None
    if not entry:
        return None
    t = _TITLE.search(entry)
    s = _SUMMARY.search(entry)
    p = _PUBLISHED.search(entry)
    return {
        "title": _WS.sub(" ", t.group(1)).strip() if t else "",
        "abstract": _WS.sub(" ", s.group(1)).strip() if s else "",
        "published": (p.group(1)[:10] if p else ""),
    }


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
