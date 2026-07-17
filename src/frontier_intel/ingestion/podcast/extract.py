"""Layer-2 transcript pass: fetch transcripts for register-matched episodes,
window them, and run ONE bounded LLM call per episode.

What it does with the answers:
  * roles — episode_people rows are PROMOTED in place (role -> guest/host,
    match_source -> 'transcript'); never inserted (match-don't-create holds).
  * moves — returned as CITED leads (person, from, to, quote); the quote must be
    a verbatim substring of a window we actually sent (cite-or-drop, enforced
    here, not trusted), and the raw transcript is stored under raw_items first
    so every quote is verifiable against the source bytes.

Transcript acquisition is per-show (the tiering measured in the collection plan):
Lex publishes `<slug>-transcript` pages; Cognitive Revolution carries the
transcript on the episode page; Dwarkesh/Latent Space carry it inline in their
feed (content:encoded). Shows without transcripts stay metadata-only (the
caption lane is a separate, user-gated decision).

Spend: every call goes through LLMCaller.call() — budget gate + ledger row per
episode (task='podcast_extract'). Live is an explicit caller choice (--live in
the script); this module never constructs a live caller itself.

SECURITY (prompt injection): transcripts are UNTRUSTED third-party text. The
blast radius is deliberately bounded — the model can only (a) set role fields
for names the TITLE prefilter already matched (allowlist; it cannot invent
people) and (b) emit move LEADS that are report-only, not persisted. NB the
cite-or-drop quote gate defends against hallucination, NOT against injection
(an adversary controls the window text and can trivially satisfy it) — any
future slice that PERSISTS moves must add out-of-band verification (the cited
news lane), never trust the quote gate alone.
"""

from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from frontier_intel.ingestion.blog.client import BlogClient
from frontier_intel.ingestion.podcast.parse import CONTENT_ENCODED, _flatten
from frontier_intel.ingestion.podcast.pipeline import PODCAST_SOURCES
from frontier_intel.ingestion.podcast.schemas import PodcastExtraction
from frontier_intel.ingestion.podcast.windows import build_windows
from frontier_intel.registry.leads import record_lead
from frontier_intel.registry.resolution import normalize_person

logger = logging.getLogger(__name__)

TASK = "podcast_extract"
PROMPT_VERSION = "v1"
RAW_DIR = Path("data/raw/podcast")
_TAG_RE = re.compile(r"<[^>]+>")

SYSTEM_PROMPT = """\
You extract facts about NAMED AI-lab people from podcast transcript excerpts.
You are given (a) a list of tracked names and (b) short windows from ONE episode's
transcript. Rules:
- Only report people from the given name list, and only what the windows support.
- role: 'guest' only if the windows show they are interviewed ON this episode;
  'host' if they host it; otherwise 'mentioned'.
- moves: ONLY when a window states a person left/joined/founded an organization.
  quote must be an EXACT substring of one window — moves without one are discarded.
- Nothing from memory. Empty lists are a perfectly good answer."""


@dataclass(frozen=True)
class EpisodeJob:
    episode_id: int
    natural_key: str
    show: str
    title: str
    url: str | None
    names: tuple[str, ...]  # register-matched canonical names


@dataclass
class ExtractReport:
    episodes_processed: int
    roles_promoted: int
    moves: list[dict]
    skipped_no_transcript: int
    cost_note: str


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def jobs(conn: sqlite3.Connection, *, shows: tuple[str, ...] | None = None) -> list[EpisodeJob]:
    """The queue: register-matched episodes, optionally filtered to shows with a
    known transcript path."""
    rows = conn.execute(
        """SELECT pe.id, pe.natural_key, pe.show, pe.title, pe.url,
                  GROUP_CONCAT(ep.name, '||') AS names
           FROM podcast_episodes pe JOIN episode_people ep ON ep.episode_id = pe.id
           GROUP BY pe.id ORDER BY pe.published_at DESC"""
    ).fetchall()
    out = []
    for r in rows:
        if shows is not None and r["show"] not in shows:
            continue
        out.append(
            EpisodeJob(
                episode_id=r["id"],
                natural_key=r["natural_key"],
                show=r["show"],
                title=r["title"] or "",
                url=r["url"],
                names=tuple((r["names"] or "").split("||")),
            )
        )
    return out


# --- transcript acquisition (per-show) --------------------------------------


_DROP_BLOCKS = re.compile(
    r"<(script|style|head|nav|footer)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL
)


def _strip_html(html: str) -> str:
    """Drop <script>/<style>/<head>/<nav>/<footer> CONTENT (not just their tags)
    before stripping the rest — otherwise CSS leaks into the windows as prose
    ("poppins sans serif ..."; smoke-found on the Ghost/WordPress pages), and we'd
    pay to send the model page chrome."""
    return re.sub(r"\s+", " ", _TAG_RE.sub(" ", _DROP_BLOCKS.sub(" ", html)))


def _fetch_lex(client: BlogClient, job: EpisodeJob) -> str | None:
    if not job.url:
        return None
    slug = job.url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    page = client.fetch_page(f"https://lexfridman.com/{slug}-transcript/")
    text = _strip_html(page) if page else None
    return text if text and len(text) > 30_000 else None


def _fetch_page_transcript(client: BlogClient, job: EpisodeJob) -> str | None:
    """Shows whose episode page carries the transcript (Cognitive Revolution)."""
    if not job.url:
        return None
    page = client.fetch_page(job.url)
    text = _strip_html(page) if page else None
    return text if text and len(text) > 30_000 else None


_FEED_CACHE: dict[str, dict[str, str]] = {}


def _fetch_inline(client: BlogClient, job: EpisodeJob) -> str | None:
    """Substack shows: transcript rides the feed's content:encoded — one feed
    fetch per show per run, then a guid lookup."""
    if job.show not in _FEED_CACHE:
        feed_url = next((c["feed"] for c in PODCAST_SOURCES if c["show"] == job.show), None)
        xml = client.fetch_feed(feed_url, probe=False) if feed_url else None
        mapping: dict[str, str] = {}
        if xml:
            import xml.etree.ElementTree as ET

            try:
                root = ET.fromstring(xml)
                for item in root.iter("item"):
                    guid = (item.findtext("guid") or item.findtext("link") or "").strip()
                    enc = item.find(CONTENT_ENCODED)
                    if guid and enc is not None and enc.text:
                        mapping[guid] = _strip_html(enc.text)
            except ET.ParseError:
                pass
        _FEED_CACHE[job.show] = mapping
    text = _FEED_CACHE[job.show].get(job.natural_key)
    return text if text and len(text) > 20_000 else None


TRANSCRIPT_FETCHERS = {
    "lex_fridman": _fetch_lex,
    "cognitive_revolution": _fetch_page_transcript,
    "dwarkesh": _fetch_inline,
    "latent_space": _fetch_inline,
}


def _store_raw(conn: sqlite3.Connection, job: EpisodeJob, text: str) -> None:
    """Transcript -> data/raw/podcast/<sha>.txt + a raw_items row, so every
    extracted quote is verifiable against stored source bytes."""
    digest = hashlib.sha256(text.encode()).hexdigest()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{digest[:24]}.txt"
    if not path.exists():
        path.write_text(text, encoding="utf-8")
    conn.execute(
        """INSERT INTO raw_items (source, natural_key, payload_path,
                                  content_hash, retrieved_at)
           VALUES ('podcast_transcript', ?, ?, ?, ?)
           ON CONFLICT(source, natural_key) DO UPDATE SET
             payload_path=excluded.payload_path, content_hash=excluded.content_hash,
             retrieved_at=excluded.retrieved_at""",
        (job.natural_key, str(path), digest, _utcnow()),
    )


# --- the pass ----------------------------------------------------------------


def run_extract(
    conn: sqlite3.Connection,
    caller,
    *,
    model: str,
    limit: int | None = None,
    client: BlogClient | None = None,
) -> ExtractReport:
    """One bounded LLM call per register-matched episode with a fetchable
    transcript. `caller` duck-types LLMCaller.call (tests pass a stub)."""
    own_client = client is None
    client = client or BlogClient()
    _FEED_CACHE.clear()  # per-run cache — a stale process-global would serve old feeds
    queue = jobs(conn, shows=tuple(TRANSCRIPT_FETCHERS))
    if limit is not None:
        queue = queue[:limit]

    from frontier_intel.llm.budget import BudgetExceededError

    processed = promoted = skipped = 0
    all_moves: list[dict] = []
    try:
        for job in queue:
            try:  # one bad episode (fetch/parse) must not sink the pass
                fetch = TRANSCRIPT_FETCHERS[job.show]
                text = fetch(client, job)
                if not text:
                    skipped += 1
                    continue
                _store_raw(conn, job, text)
                windows = build_windows(text, list(job.names))
                if not windows:
                    skipped += 1
                    continue
                user = (
                    f"Episode: {job.title!r} (show: {job.show})\n"
                    f"Tracked names: {', '.join(job.names)}\n\n" + "\n\n---\n\n".join(windows)
                )
                parsed, _run_id = caller.call(
                    task=TASK,
                    subject_id=job.natural_key,
                    model=model,
                    prompt_version=PROMPT_VERSION,
                    system=SYSTEM_PROMPT,
                    user_text=user,
                    schema=PodcastExtraction,
                    max_tokens=1024,
                    est_output_tokens=300,
                )
                processed += 1
                if parsed is None:  # error already on the ledger row
                    continue
                matched = {n for n in job.names}
                for p in parsed.people:
                    # normalize_person, not .lower(): job.names are normalized
                    # (casefold + dot-spacing), so "J.Smith" must fold to "j. smith"
                    # to match — a bare .lower() would drop a real hit (review)
                    name = normalize_person(p.name)
                    if name not in matched:
                        continue  # never write names the prefilter didn't establish
                    cur = conn.execute(
                        """UPDATE episode_people SET role=?, match_source='transcript'
                       WHERE episode_id=? AND name=?
                         AND NOT (role IN ('guest','host') AND ? = 'mentioned')""",
                        (p.role, job.episode_id, name, p.role),
                    )
                    promoted += cur.rowcount
                for m in parsed.moves:
                    # cite-or-drop: the quote must come from a window we sent. Compare
                    # FLATTENED (windows are already flat; models re-case quotes — an
                    # exact-substring check falsely dropped "When Dario Amodei left…").
                    flat_quote = _flatten(m.quote).strip()
                    if not flat_quote or not any(flat_quote in w for w in windows):
                        logger.info("podcast_extract %s: uncited move dropped", job.natural_key)
                        continue
                    if normalize_person(m.person) not in matched:
                        continue  # a move must be about a title-established person
                    record_lead(
                        conn,
                        source="podcast",
                        person=m.person,
                        to_org=m.to_org,
                        from_org=m.from_org,
                        when_hint=m.when_hint,
                        evidence_quote=m.quote.strip(),
                        evidence_url=job.url,
                        now=_utcnow(),
                    )
                    all_moves.append(
                        {
                            "person": m.person.strip().lower(),
                            "from_org": m.from_org,
                            "to_org": m.to_org,
                            "when_hint": m.when_hint,
                            "quote": m.quote.strip(),
                            "episode": job.title,
                            "show": job.show,
                            "url": job.url,
                        }
                    )
            except BudgetExceededError:
                # ceiling hit: stop the run; per-episode commits below already
                # persisted everything the ledger paid for
                logger.error("podcast_extract: budget ceiling hit — stopping the pass")
                break
            except Exception:
                logger.exception("podcast_extract: episode %s failed", job.natural_key)
                skipped += 1
            conn.commit()  # per episode — a later abort never discards paid results
        conn.commit()
    finally:
        if own_client:
            client.close()
    return ExtractReport(
        episodes_processed=processed,
        roles_promoted=promoted,
        moves=all_moves,
        skipped_no_transcript=skipped,
        cost_note="itemized on llm_runs (task='podcast_extract')",
    )
