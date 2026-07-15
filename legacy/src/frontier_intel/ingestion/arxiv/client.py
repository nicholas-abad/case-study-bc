"""[HTTP] arXiv client: metadata queries + e-print downloads with safe extraction.

The only module in the arxiv package allowed to touch the network. Raw
payloads are written to data/raw/ before any parsing so acquisition is never
repeated (parsing is re-runnable; downloads are not).

Safe tar extraction (danger-register #2): e-print tarballs are untrusted
input. We reject path traversal and absolute paths, cap archive/member sizes
and member counts, and only ever read file contents into memory — nothing is
extracted onto the filesystem.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import logging
import tarfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import feedparser
import httpx

from frontier_intel.ingestion.arxiv.references import EprintFiles
from frontier_intel.ingestion.throttle import Throttle

logger = logging.getLogger(__name__)

API = "https://export.arxiv.org/api/query"
EPRINT_URL = "https://arxiv.org/e-print/{arxiv_id}"
USER_AGENT = "frontier-intel/0.1 (research prototype; polite; contact via repo)"

MAX_ARCHIVE_BYTES = 50_000_000  # reject archives larger than 50 MB (compressed)
MAX_MEMBER_BYTES = 20_000_000  # skip single members larger than 20 MB
MAX_MEMBERS = 2_000  # reject absurd member counts
MAX_TOTAL_EXTRACTED = 100_000_000  # aggregate decompressed budget (bomb defense)
TEXT_SUFFIXES = (".tex", ".ltx", ".bbl", ".bib")


@dataclass(frozen=True)
class ArxivEntry:
    arxiv_id: str  # versionless
    version: int
    title: str
    abstract: str
    primary_category: str
    categories: str  # space-separated
    published_at: str
    updated_at: str
    authors: tuple[str, ...]


@dataclass(frozen=True)
class EprintPayload:
    arxiv_id: str
    content_hash: str
    payload_path: str
    source_kind: str  # tar | gzip-tex | single-tex | pdf-only
    files: EprintFiles


class ArxivClient:
    def __init__(self, raw_dir: Path = Path("data/raw/arxiv")) -> None:
        self.raw_dir = raw_dir
        self.throttle = Throttle(min_interval_seconds=3.0)
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60
        )

    # ------------------------------------------------------------------ meta
    def fetch_day(
        self, day: date, categories: list[str], max_results: int = 2000
    ) -> tuple[list[ArxivEntry], int]:
        """All papers submitted on `day` in `categories` (paginated, polite).

        Returns (entries, page_errors). Failed pages are RETRIED in place
        (never skipped — a silently dropped page is 200 missing papers);
        after per-page retries are exhausted the page counts as an error.
        """
        start = day.strftime("%Y%m%d") + "0000"
        end = (day + timedelta(days=1)).strftime("%Y%m%d") + "0000"
        cat_q = "+OR+".join(f"cat:{c}" for c in categories)
        entries: list[ArxivEntry] = []
        page_errors = 0
        per_page = 200
        offset = 0
        while offset < max_results:
            url = (
                f"{API}?search_query=%28{cat_q}%29+AND+submittedDate:[{start}+TO+{end}]"
                f"&start={offset}&max_results={per_page}"
                f"&sortBy=submittedDate&sortOrder=descending"
            )
            feed = None
            for _attempt in range(3):
                self.throttle.wait()
                try:
                    resp = self._client.get(url)
                    resp.raise_for_status()
                    self.throttle.record_success()
                    feed = feedparser.parse(resp.text)
                    break
                except httpx.HTTPError:
                    self.throttle.record_failure()
                    if self.throttle.circuit_open:
                        logger.error("arXiv API circuit open; aborting day fetch")
                        return entries, page_errors + 1
            if feed is None:
                page_errors += 1
                logger.error("page offset=%d failed after retries — data gap", offset)
                offset += per_page
                continue
            batch = [_parse_entry(e) for e in feed.entries]
            entries.extend(b for b in batch if b is not None)
            if len(feed.entries) < per_page:
                return entries, page_errors
            offset += per_page
        logger.warning("fetch_day hit max_results=%d — day may be truncated", max_results)
        return entries, page_errors

    def fetch_by_ids(self, arxiv_ids: list[str]) -> list[ArxivEntry]:
        """Metadata for explicit IDs via id_list (~100/request, polite).

        Used by the backtest's v1-date resolution: the returned published_at
        is the v1 submission time — the honest 'knowable when' for citations
        (S2's publicationDate carries venue/issue dates, incl. future ones).
        """
        entries: list[ArxivEntry] = []
        batch_size = 100
        for i in range(0, len(arxiv_ids), batch_size):
            batch = arxiv_ids[i : i + batch_size]
            self.throttle.wait()
            try:
                resp = self._client.get(
                    API, params={"id_list": ",".join(batch), "max_results": batch_size}
                )
                resp.raise_for_status()
                self.throttle.record_success()
            except httpx.HTTPError as exc:
                self.throttle.record_failure()
                logger.warning("id_list batch failed (%d ids): %s", len(batch), exc)
                if self.throttle.circuit_open:
                    logger.error("arXiv API circuit open; aborting id_list fetch")
                    break
                continue
            feed = feedparser.parse(resp.text)
            entries.extend(e for e in (_parse_entry(x) for x in feed.entries) if e is not None)
        return entries

    # --------------------------------------------------------------- eprints
    def fetch_eprint(self, arxiv_id: str) -> EprintPayload | None:
        """Return decoded e-print contents, downloading only if not already on disk.

        Re-parses (parser-version bumps) read the persisted raw blob — the
        acquisition layer is immutable and never re-downloaded.
        """
        cached = self.raw_dir / f"{arxiv_id.replace('/', '_')}.eprint"
        if cached.exists():
            blob = cached.read_bytes()
        else:
            blob = self._download(arxiv_id)
            if blob is None:
                return None
        content_hash = hashlib.sha256(blob).hexdigest()
        payload_path = self._persist(arxiv_id, blob)
        source_kind, files = decode_eprint(blob)
        return EprintPayload(
            arxiv_id=arxiv_id,
            content_hash=content_hash,
            payload_path=str(payload_path),
            source_kind=source_kind,
            files=files,
        )

    def _download(self, arxiv_id: str) -> bytes | None:
        self.throttle.wait()
        try:
            resp = self._client.get(EPRINT_URL.format(arxiv_id=arxiv_id))
        except httpx.HTTPError as exc:
            self.throttle.record_failure()
            logger.warning("e-print fetch failed id=%s err=%s", arxiv_id, exc)
            return None
        if resp.status_code != 200:
            # 5xx (arXiv's rate-limit signal) must feed the backoff/circuit;
            # 4xx is a per-item miss, not a source-health problem.
            if resp.status_code >= 500:
                self.throttle.record_failure()
            else:
                self.throttle.record_success()
            logger.warning("e-print fetch id=%s http=%d", arxiv_id, resp.status_code)
            return None
        self.throttle.record_success()
        blob = resp.content
        if len(blob) > MAX_ARCHIVE_BYTES:
            logger.warning("e-print too large id=%s bytes=%d — skipping", arxiv_id, len(blob))
            return None
        return blob

    def _persist(self, arxiv_id: str, blob: bytes) -> Path:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        path = self.raw_dir / f"{arxiv_id.replace('/', '_')}.eprint"
        if not path.exists():
            path.write_bytes(blob)
        return path

    def close(self) -> None:
        self._client.close()


# ---------------------------------------------------------------- decoding
def decode_eprint(blob: bytes) -> tuple[str, EprintFiles]:
    """Classify an e-print blob and safely read its text contents.

    Pure function of bytes (no I/O) so it is unit-testable against fixture
    tarballs, including hostile ones.
    """
    if blob[:4] == b"%PDF":
        return "pdf-only", EprintFiles(tex=(), bbl=())

    tex: list[str] = []
    bbl: list[str] = []
    bib: list[str] = []
    total_extracted = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:*") as tar:
            members = tar.getmembers()
            if len(members) > MAX_MEMBERS:
                logger.warning("tar member count %d exceeds cap — treating as empty", len(members))
                return "tar", EprintFiles(tex=(), bbl=(), bib=())
            for member in members:
                if not _safe_member(member):
                    continue
                if total_extracted + member.size > MAX_TOTAL_EXTRACTED:
                    logger.warning(
                        "aggregate extraction budget exceeded — stopping at %d bytes",
                        total_extracted,
                    )
                    break
                name = member.name.lower()
                if name.endswith(TEXT_SUFFIXES):
                    f = tar.extractfile(member)
                    if f is None:
                        continue
                    data = f.read(MAX_MEMBER_BYTES)
                    total_extracted += len(data)
                    text = data.decode("utf-8", errors="replace")
                    if name.endswith(".bbl"):
                        bbl.append(text)
                    elif name.endswith(".bib"):
                        bib.append(text)
                    else:
                        tex.append(text)
            return "tar", EprintFiles(tex=tuple(tex), bbl=tuple(bbl), bib=tuple(bib))
    except tarfile.TarError:
        pass

    try:
        # Stream-decompress with a cap: gzip.decompress() on a 50 MB bomb can
        # expand to tens of GB in memory.
        with gzip.GzipFile(fileobj=io.BytesIO(blob)) as gz:
            data = gz.read(MAX_TOTAL_EXTRACTED + 1)
        if len(data) > MAX_TOTAL_EXTRACTED:
            logger.warning("gzip payload exceeds decompression budget — treating as empty")
            return "gzip-tex", EprintFiles(tex=(), bbl=(), bib=())
        return "gzip-tex", EprintFiles(
            tex=(data.decode("utf-8", errors="replace"),), bbl=(), bib=()
        )
    except (OSError, gzip.BadGzipFile, EOFError):
        text = blob[:MAX_MEMBER_BYTES].decode("utf-8", errors="replace")
        return "single-tex", EprintFiles(tex=(text,), bbl=(), bib=())


def _safe_member(member: tarfile.TarInfo) -> bool:
    """Reject traversal, absolute paths, links, devices, and oversized members."""
    name = member.name
    if name.startswith("/") or name.startswith("\\"):
        logger.warning("tar member with absolute path rejected: %s", name)
        return False
    if ".." in Path(name).parts:
        logger.warning("tar member with path traversal rejected: %s", name)
        return False
    if not member.isfile():
        return False
    if member.size > MAX_MEMBER_BYTES:
        logger.warning("tar member too large rejected: %s (%d bytes)", name, member.size)
        return False
    return True


def _parse_entry(entry) -> ArxivEntry | None:
    try:
        raw_id = entry.id.split("/abs/")[-1]  # e.g. '2312.00752v1'
        if "v" in raw_id.rsplit("/", 1)[-1]:
            arxiv_id, _, version_s = raw_id.rpartition("v")
            version = int(version_s) if version_s.isdigit() else 1
        else:
            arxiv_id, version = raw_id, 1
        return ArxivEntry(
            arxiv_id=arxiv_id,
            version=version,
            title=" ".join(entry.title.split()),
            abstract=" ".join(getattr(entry, "summary", "").split()),
            primary_category=entry.get("arxiv_primary_category", {}).get(
                "term", entry.tags[0]["term"] if entry.tags else "unknown"
            ),
            categories=" ".join(t["term"] for t in entry.tags),
            published_at=getattr(entry, "published", ""),
            updated_at=getattr(entry, "updated", ""),
            authors=tuple(a.name for a in getattr(entry, "authors", [])),
        )
    except (AttributeError, KeyError, IndexError) as exc:
        logger.warning("unparseable API entry: %s", exc)
        return None


def utcnow_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
