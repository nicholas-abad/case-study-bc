"""[PURE] Parse OpenRouter rankings into per-model usage rows.

Two input shapes, one output (`UsageRow`), because the source drifted over the
~3 years Wayback covers (2023-05 onward):
  * API JSON (live + Wayback API snapshots, ~2026+): {"data": [ {row}, ... ]}.
  * RSC page (Wayback page snapshots, 2023-25): the data is embedded in Next.js
    server-component chunks `self.__next_f.push([n, "<js-string>"])`. We rebuild
    the stream by JS-string-decoding each chunk (json.loads of the quoted literal
    — NOT unicode_escape, which mojibakes non-ASCII names), then walk it with a
    JSON decoder to pull every object carrying `total_prompt_tokens` (string-aware,
    so braces inside strings never miscount).

The only field that drifted is the model-name key (`model_permaslug` in the API,
`model` in the older page); the usage fields (`total_prompt_tokens`,
`total_completion_tokens`, `count`, `date`) are stable across all eras.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from frontier_intel.registry.model_identity import canonical_key, lab_of

# strip a trailing date/version stamp so a model's variants share one base slug:
#   '-20250522' (compact YYYYMMDD), '-2024-05-13' (hyphenated), '-07-25' (MM-DD),
#   '-0528' (MMDD). Keeps real tails like 'grok-4.20' or 'deepseek-v4-flash'.
_DATE_SUFFIX = re.compile(
    r"-(?:\d{8}|\d{6}|(?:19|20)\d{2}(?:-\d{2}){1,2}|\d{2}-\d{2}|\d{4})$"
)
_RSC_CHUNK = re.compile(r'self\.__next_f\.push\(\[\d+,\s*("(?:[^"\\]|\\.)*")\]\)', re.DOTALL)


@dataclass(frozen=True)
class UsageRow:
    model_slug: str  # FULL permaslug as published, e.g. 'deepseek/deepseek-r1-0528'
    canonical_key: str | None
    lab_key: str | None
    observed_date: str  # 'YYYY-MM-DD' (the row's own date)
    view: str
    prompt_tokens: int
    completion_tokens: int
    requests: int


def _base_slug(raw: str) -> str:
    s = (raw or "").split(":")[0].strip()  # drop ':variant'
    return _DATE_SUFFIX.sub("", s)


def _row(obj: dict, view: str) -> UsageRow | None:
    slug_raw = obj.get("model_permaslug") or obj.get("model")  # API vs older page
    if not slug_raw or "total_prompt_tokens" not in obj:
        return None
    # model_slug keeps the FULL permaslug: dated checkpoints (r1 vs r1-0528) are
    # distinct usage streams that co-occur on one date — collapsing them here made
    # same-PK rows overwrite/drop (31 collisions measured in one live snapshot).
    # AGGREGATION is canonical_key's job: it derives from the base slug, and
    # load_usage_series sums per key, so variants combine downstream instead.
    raw = str(slug_raw).strip()
    base = _base_slug(raw)
    date = str(obj.get("date") or "")[:10]
    if not date:
        return None
    return UsageRow(
        model_slug=raw,
        canonical_key=canonical_key(base),
        lab_key=lab_of(base) or lab_of(raw),
        observed_date=date,
        view=view,
        prompt_tokens=int(obj.get("total_prompt_tokens") or 0),
        completion_tokens=int(obj.get("total_completion_tokens") or 0),
        requests=int(obj.get("count") or 0),
    )


def parse_api_json(text: str, view: str = "month") -> list[UsageRow]:
    """Parse the API/JSON shape: {"data": [ {row}, ... ]}."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return []
    rows = data.get("data") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return []
    out = [_row(o, view) for o in rows if isinstance(o, dict)]
    return [r for r in out if r is not None]


def _rsc_objects(stream: str) -> list[dict]:
    """Every JSON object in `stream` that carries a `total_prompt_tokens` key.
    JSON-aware: at each '{' we try raw_decode, so braces inside strings can't
    throw off the scan; on failure we advance one char."""
    dec = json.JSONDecoder()
    out: list[dict] = []
    i = 0
    marker = '"total_prompt_tokens"'
    while True:
        hit = stream.find(marker, i)
        if hit == -1:
            break
        start = stream.rfind("{", 0, hit)
        if start == -1:
            i = hit + len(marker)
            continue
        try:
            obj, _end = dec.raw_decode(stream, start)
        except ValueError:
            i = hit + len(marker)
            continue
        if isinstance(obj, dict) and "total_prompt_tokens" in obj:
            out.append(obj)
        i = hit + len(marker)
    return out


def parse_rsc_page(html: str, view: str = "month") -> list[UsageRow]:
    """Parse the server-rendered page shape: reconstruct the RSC stream, extract
    usage objects. De-duplicates identical (slug, date) objects the stream repeats."""
    chunks = _RSC_CHUNK.findall(html)
    if not chunks:
        return []
    parts = []
    for quoted in chunks:
        try:
            parts.append(json.loads(quoted))  # decode the JS string literal safely
        except (ValueError, TypeError):
            continue
    stream = "".join(parts)
    seen: set[tuple[str, str]] = set()
    out: list[UsageRow] = []
    for obj in _rsc_objects(stream):
        r = _row(obj, view)
        if r is None:
            continue
        key = (r.model_slug, r.observed_date)
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def parse_snapshot(text: str, view: str = "month") -> list[UsageRow]:
    """Sniff JSON vs HTML and dispatch. A snapshot that starts with '{' (after any
    whitespace) is the API JSON; otherwise it's the RSC page."""
    if text.lstrip()[:1] == "{":
        return parse_api_json(text, view)
    return parse_rsc_page(text, view)
