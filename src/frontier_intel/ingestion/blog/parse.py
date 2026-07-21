"""[PURE] Parse a lab blog's RSS/Atom feed into posts and their authors.

The blog channel is the one source that sees the labs OpenAlex can't — Anthropic
publishes its research on its site, not arXiv — so this is the discovery lane that
closes that hole. Parsing is stdlib `xml.etree` only (no `feedparser`, which the
zone contract forbids, and no HTTP — the client fetches, this shapes), which keeps
the byline-extraction logic (where the brittleness lives) unit-testable offline
against fixture feeds.

Handles both feed dialects and the common author conventions:
  * RSS 2.0  — <item>, author in <dc:creator> (or a name-shaped <author>)
  * Atom 1.0 — <entry>, author in <author><name>
Namespaces are stripped by local tag name so a feed's declared prefixes don't matter.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from email.utils import parsedate_to_datetime

from frontier_intel.registry.resolution import normalize_person


@dataclass(frozen=True)
class BlogPost:
    title: str
    url: str
    published: str | None  # raw feed date string (unparsed; provenance only)
    authors: tuple[str, ...]  # display-name bylines, in feed order, emails dropped
    category: str | None = field(default=None)  # feed <category> / JSON-LD articleSection


@dataclass(frozen=True)
class BlogAuthor:
    name: str  # display name (first spelling seen)
    n_posts: int  # posts on this feed bylined to them
    latest: str | None  # most recent post date string seen


def _local(tag: str) -> str:
    """Strip an XML namespace: '{http://www.w3.org/2005/Atom}entry' -> 'entry'."""
    return tag.rsplit("}", 1)[-1].lower()


def _looks_like_name(text: str) -> bool:
    """RSS <author> is conventionally an email; keep only name-shaped bylines."""
    t = text.strip()
    return bool(t) and "@" not in t and not t.startswith("http")


def _first_child_text(el: ET.Element, want: str) -> str | None:
    for child in el:
        if _local(child.tag) == want and child.text and child.text.strip():
            return child.text.strip()
    return None


def _entry_authors(entry: ET.Element) -> list[str]:
    """Collect bylines from an item/entry across the known author conventions,
    de-duplicated in first-seen order."""
    out: list[str] = []

    def _add(name: str | None) -> None:
        if name and _looks_like_name(name) and name.strip() not in out:
            out.append(name.strip())

    for child in entry:
        tag = _local(child.tag)
        if tag == "creator":  # dc:creator (RSS)
            _add(child.text)
        elif tag == "author":
            # Atom: <author><name>…</name>; RSS: text (often an email → dropped)
            name_child = _first_child_text(child, "name")
            _add(name_child if name_child else child.text)
    return out


def _entry_url(entry: ET.Element) -> str:
    """RSS <link> carries the URL as text; Atom <link href=…> as an attribute."""
    for child in entry:
        if _local(child.tag) != "link":
            continue
        if child.text and child.text.strip():
            return child.text.strip()
        href = child.attrib.get("href")
        if href:
            return href.strip()
    return ""


def _entry_date(entry: ET.Element) -> str | None:
    for want in ("pubdate", "published", "updated", "date"):
        found = _first_child_text(entry, want)
        if found:
            return found
    return None


def parse_feed(xml_text: str) -> list[BlogPost]:
    """RSS/Atom XML → posts. Returns [] on malformed XML (a flaky feed must not
    sink a run) rather than raising."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    posts: list[BlogPost] = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        title = _first_child_text(el, "title") or ""
        posts.append(
            BlogPost(
                title=title,
                url=_entry_url(el),
                published=_entry_date(el),
                authors=tuple(_entry_authors(el)),
                category=_entry_category(el),
            )
        )
    return posts


def _entry_category(entry: ET.Element) -> str | None:
    """First category of an item/entry: RSS carries it as text (often CDATA),
    Atom as a `term` attribute."""
    for child in entry:
        if _local(child.tag) != "category":
            continue
        if child.text and child.text.strip():
            return child.text.strip()
        term = child.attrib.get("term")
        if term:
            return term.strip()
    return None


# --- HTML path (for labs with no feed, e.g. Anthropic) ---------------------
# Feeds carry posts but seldom bylines; the bylines live on the server-rendered
# post pages. These pull post links off an index page and author names off a post
# page. Heuristic, not a full DOM parse (kept dependency-free + pure) — brittle to
# a site redesign, so the pipeline treats a miss as coverage loss, never an error.

_EM_RE = re.compile(r"<em>(.*?)</em>", re.IGNORECASE | re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
# A name token: capitalised (unicode-aware) word, or a lowercase particle.
_NAME_TOKEN = r"(?:[A-ZÀ-Þ][\wÀ-ÿ.'’-]*|van|von|de|der|del|di|da|bin|al|el|the)"
_PERSON_RE = re.compile(rf"^{_NAME_TOKEN}(?:\s+{_NAME_TOKEN}){{1,3}}$")


def extract_post_links(index_html: str, prefix: str) -> list[str]:
    """Distinct post paths under `prefix` (e.g. '/research/') found in an index
    page's raw HTML, in DOCUMENT order (first occurrence wins). Index pages list
    newest first, so a downstream cap keeps the newest posts — a sorted order
    would cap alphabetically and permanently skip late-alphabet slugs (review
    finding). The bare prefix root is dropped."""
    root = prefix.rstrip("/")
    found = re.findall(re.escape(prefix) + r"[A-Za-z0-9][A-Za-z0-9_\-]+", index_html)
    return [p for p in dict.fromkeys(found) if p != root]


def extract_post_urls(index_html: str, pattern: str) -> list[str]:
    """Distinct ABSOLUTE post URLs matching `pattern` (one capture group), document
    order. For newsroom indexes whose links are absolute and/or nested-dated
    (about.fb.com/news/2026/06/slug) — extract_post_links' slug charset stops at
    '/' by design, so those need an explicit per-publisher pattern."""
    found = re.findall(pattern, index_html)
    return list(dict.fromkeys(u.rstrip("/") for u in found))


def _split_names(text: str) -> list[str]:
    text = re.sub(r"\s+(?:and|&)\s+", ", ", text.strip())
    return [p.strip() for p in text.split(",") if p.strip()]


def _is_byline(inner: str) -> list[str] | None:
    """A byline <em> is a short, all-names list ('A, B, and C'). Returns the names,
    or None. Precision-first (review finding): a LONE title-case phrase is far more
    likely italic emphasis ("Constitutional AI", "Scaling Monosemanticity") than a
    single-author byline, and a fake byline permanently pollutes the register — so
    require ≥2 comma/and-separated name parts and reject org-shaped tokens. The
    accepted cost: genuine single-author <em> bylines are missed (recall), never
    invented (precision)."""
    inner = _TAG_RE.sub("", inner).strip()
    if not inner or len(inner) > 200:
        return None
    parts = _split_names(inner)
    if len(parts) < 2:
        return None
    ok = all(_PERSON_RE.match(p) and len(p.split()) >= 2 and not _org_shaped(p) for p in parts)
    return parts if ok else None


# Unquoted-attr tolerant on purpose: DeepMind serves `<script type=application/ld+json>`
# (no quotes) — a quoted-attribute regex silently yields nothing (smoke-test finding).
_LDJSON_RE = re.compile(
    r"<script[^>]*type=[\"']?application/ld\+json[\"']?[^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)


def extract_jsonld_meta(post_html: str) -> tuple[list[str], str | None]:
    """(named Person authors, articleSection) from a post page's JSON-LD blocks.
    Organization/empty authors are correctly skipped (a team post has no person
    byline). ([], None) when absent — the caller falls back to visible-byline
    heuristics."""
    authors: list[str] = []
    section: str | None = None
    for m in _LDJSON_RE.finditer(post_html):
        try:
            data = json.loads(m.group(1))
        except json.JSONDecodeError:
            continue
        for d in data if isinstance(data, list) else [data]:
            if not isinstance(d, dict) or d.get("@type") not in (
                "BlogPosting",
                "Article",
                "NewsArticle",
            ):
                continue
            raw = d.get("author") or []
            for a in raw if isinstance(raw, list) else [raw]:
                if isinstance(a, dict) and a.get("@type") == "Person":
                    name = (a.get("name") or "").strip()
                    if name and name not in authors:
                        authors.append(name)
            section = d.get("articleSection") or section
    return authors, section


# Meta's convention (smoke-verified): <i>Written by:</i><br/><i>Name, Name, …</i> —
# the names live in the NEXT italic span, not adjacent text.
_WRITTEN_BY_RE = re.compile(r"Written by:?", re.IGNORECASE)
# Org-shaped strings pass the person regex ("Meta Superintelligence Labs" is three
# capitalised tokens) — reject any part carrying an org word.
_ORG_TOKENS = frozenset({"team", "teams", "labs", "lab", "ai", "inc", "research", "group"})


def _org_shaped(part: str) -> bool:
    return any(tok in _ORG_TOKENS for tok in part.lower().split())


def extract_written_by(post_html: str) -> list[str]:
    """Names from a free-text 'Written by:' byline block. [] when absent or when
    the span is org-level ("Meta Superintelligence Labs") rather than person names."""
    m = _WRITTEN_BY_RE.search(post_html)
    if not m:
        return []
    tail = post_html[m.start() : m.start() + 600]
    for span in re.findall(r"<(?:i|em)>([^<]{4,200})</(?:i|em)>", tail):
        parts = [p.strip() for p in re.split(r",|\s+and\s+", span) if p.strip()]
        names = [
            p for p in parts if _PERSON_RE.match(p) and len(p.split()) >= 2 and not _org_shaped(p)
        ]
        # accept only a span that is (almost) all names — skips the "Written by:"
        # label span itself and org-level lines
        if names and len(names) >= len(parts) - 1:
            return names
    return []


def extract_bylines(post_html: str) -> list[str]:
    """Author names from a post page. Scans <em> spans (the byline convention) and
    returns the names of the strongest candidate — the one with the most name-parts
    (a multi-author byline beats an incidental italicised full name). [] if none."""
    best: list[str] = []
    for m in _EM_RE.finditer(post_html):
        names = _is_byline(m.group(1))
        if names and len(names) > len(best):
            best = names
    return best


def build_author_records(posts: list[BlogPost]) -> list[BlogAuthor]:
    """Roll posts up to distinct authors. Deduped by normalized name (so spelling
    drift doesn't split a person), counting posts and keeping the first-seen
    display spelling. Stable order = first appearance."""
    order: list[str] = []
    display: dict[str, str] = {}
    counts: dict[str, int] = {}
    latest: dict[str, str | None] = {}
    for post in posts:
        for raw in post.authors:
            key = normalize_person(raw)
            if not key:
                continue
            if key not in display:
                display[key] = raw
                order.append(key)
                latest[key] = post.published
            counts[key] = counts.get(key, 0) + 1
            # keep a date if we didn't have one yet (feeds are newest-first)
            if latest.get(key) is None:
                latest[key] = post.published
    return [BlogAuthor(display[k], counts[k], latest[k]) for k in order]


# --- article body extraction (the recent-extraction lane needs TEXT) ----------
# blog_posts stores titles only; these turn a fetched post page into plain
# article text the grounded extractor can quote from. Deterministic, no DOM
# library: strip the non-content containers, prefer the semantic article/main
# region, fall back to joined <p> blocks.

_STRIP_BLOCKS_RE = re.compile(
    r"<(script|style|nav|header|footer|aside|form|noscript)\b.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_ARTICLE_RE = re.compile(r"<(article|main)\b[^>]*>(.*?)</\1>", re.IGNORECASE | re.DOTALL)
_P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.IGNORECASE | re.DOTALL)
_WS_RE = re.compile(r"\s+")
_ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&nbsp;": " "}


def _detag(html: str) -> str:
    text = _TAG_RE.sub(" ", html)
    for ent, ch in _ENTITIES.items():
        text = text.replace(ent, ch)
    return _WS_RE.sub(" ", text).strip()


def extract_article_text(post_html: str) -> str:
    """Plain article text from a post page, or '' when nothing article-shaped is
    found (the caller records status='empty' — counted, never invented).

    Order: strip script/style/nav/etc -> the <article>/<main> region's <p>
    blocks -> all <p> blocks page-wide (joined) -> the detagged region itself.
    Paragraphs under 40 chars are dropped (nav crumbs, share buttons)."""
    cleaned = _STRIP_BLOCKS_RE.sub(" ", post_html)
    region_m = _ARTICLE_RE.search(cleaned)
    region = region_m.group(2) if region_m else cleaned
    paras = [_detag(p) for p in _P_RE.findall(region)]
    paras = [p for p in paras if len(p) >= 40]
    if not paras and region_m:  # article region without <p> markup
        body = _detag(region)
        return body if len(body) >= 200 else ""
    return "\n\n".join(paras)


def parse_feed_date(raw: str | None) -> str | None:
    """Feed date string -> ISO date. blog_posts.published_at is stored raw
    (mostly RFC-822, sometimes ISO); junk returns None (callers count it)."""
    if not raw:
        return None
    try:  # ISO first — cheap and covers already-clean rows
        return date.fromisoformat(raw[:10]).isoformat()
    except ValueError:
        pass
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except (ValueError, TypeError):
        return None


# --- publish-date extraction from a post PAGE ---------------------------------
# HTML-scraped lab blogs (Anthropic/GDM/Meta/DeepSeek) carry no feed date, so the
# ingest stores published=None and the recent-window body capture can't place
# them in the 90-day window. But the date IS on the page — JSON-LD datePublished,
# an og/article:published_time meta, a <time datetime>, or a dated URL slug.
# Pulling it here unblocks windowing for those labs with NO headless browser
# (verified: their pages return static HTML with the date present).

_LD_PUBLISHED = re.compile(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})', re.I)
_META_PUB_A = re.compile(
    r'<meta[^>]+(?:property|name)=["\'](?:article:published_time|og:published_time)'
    r'["\'][^>]+content=["\'](\d{4}-\d{2}-\d{2})',
    re.I,
)
_META_PUB_B = re.compile(
    r'<meta[^>]+content=["\'](\d{4}-\d{2}-\d{2})[^"\']*["\'][^>]+(?:property|name)='
    r'["\'](?:article:published_time|og:published_time)',
    re.I,
)
_TIME_DT = re.compile(r'<time[^>]+datetime=["\'](\d{4}-\d{2}-\d{2})', re.I)
_SLUG_YMD = re.compile(r"/(20\d{2})/(\d{2})/(\d{2})(?:/|\b)")  # blog.google, about.fb.com
_SLUG_NEWS = re.compile(r"/news(\d{2})(\d{2})(\d{2})\b")  # deepseek: news260424 -> 2026-04-24


def _valid_iso(s: str) -> str | None:
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        return None


def extract_published_date(post_html: str, url: str = "") -> str | None:
    """ISO publish date from a post page (or its URL), else None. Tries, in order:
    JSON-LD datePublished, og/article:published_time meta, <time datetime>, then a
    dated URL slug. Deterministic; no network."""
    for rx in (_LD_PUBLISHED, _META_PUB_A, _META_PUB_B, _TIME_DT):
        m = rx.search(post_html)
        if m and (v := _valid_iso(m.group(1))):
            return v
    if (m := _SLUG_YMD.search(url)) and (v := _valid_iso(f"{m[1]}-{m[2]}-{m[3]}")):
        return v
    if (m := _SLUG_NEWS.search(url)) and (v := _valid_iso(f"20{m[1]}-{m[2]}-{m[3]}")):
        return v
    return None
