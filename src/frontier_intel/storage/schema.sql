-- Frontier Lab Intelligence — storage schema (arXiv ingestion slice).
--
-- Principles:
--   * raw_items is IMMUTABLE: acquisition is not re-runnable, parsing is.
--     Derived tables can always be rebuilt from raw payloads on disk.
--   * Natural keys carry idempotency: re-ingesting a day is a no-op
--     (INSERT OR IGNORE against UNIQUE constraints), never a duplicate.
--   * Every row that feeds statistics carries observed_at so backtests can
--     enforce no-lookahead ("what did we know, when").

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Immutable acquisition layer
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS raw_items (
    id            INTEGER PRIMARY KEY,
    source        TEXT NOT NULL,              -- 'arxiv_meta' | 'arxiv_eprint' | ...
    natural_key   TEXT NOT NULL,              -- e.g. '2312.00752v1'
    payload_path  TEXT,                       -- file under data/raw/ (NULL if inline)
    content_hash  TEXT NOT NULL,              -- sha256 of payload
    retrieved_at  TEXT NOT NULL,              -- ISO8601 UTC
    UNIQUE (source, natural_key)
);

-- ---------------------------------------------------------------------------
-- Papers (from arXiv metadata; enriched by e-print parsing)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS papers (
    arxiv_id         TEXT PRIMARY KEY,        -- versionless: '2312.00752'
    latest_version   INTEGER NOT NULL DEFAULT 1,
    title            TEXT NOT NULL,
    abstract         TEXT,
    primary_category TEXT NOT NULL,
    categories       TEXT NOT NULL,           -- space-separated, as arXiv provides
    published_at     TEXT NOT NULL,           -- v1 submission time (ISO8601)
    updated_at       TEXT,                    -- latest version time
    retrieved_at     TEXT NOT NULL,
    source_kind      TEXT,                    -- tar | gzip-tex | single-tex | pdf-only
    parsed_at        TEXT,                    -- when e-print parsing last ran (NULL = not yet)
    parser_version   INTEGER,                 -- read by unparsed_paper_ids: rows below the
                                              -- current version are re-parse candidates
    affiliation_spans TEXT                    -- JSON array of raw spans, PAPER-level and
                                              -- deliberately unaligned: macro order does not
                                              -- reliably map to author order (alignment +
                                              -- classification is later LLM work)
);

CREATE INDEX IF NOT EXISTS idx_papers_published ON papers (published_at);
CREATE INDEX IF NOT EXISTS idx_papers_primary_cat ON papers (primary_category);

-- ---------------------------------------------------------------------------
-- Authors (ordered). Affiliation spans live at PAPER level (papers.
-- affiliation_spans) — positional author<->span alignment from LaTeX macro
-- order is unsound (dedup/collapse shifts positions) and is deferred to the
-- LLM extraction branch.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS paper_authors (
    id               INTEGER PRIMARY KEY,
    arxiv_id         TEXT NOT NULL REFERENCES papers (arxiv_id),
    position         INTEGER NOT NULL,        -- 0-based author order
    name             TEXT NOT NULL,           -- as given in metadata
    UNIQUE (arxiv_id, position)
);

CREATE INDEX IF NOT EXISTS idx_authors_name ON paper_authors (name);

-- ---------------------------------------------------------------------------
-- Citation edges — THE burst-detection input.
-- One row per reference in a paper's bibliography. cited_arxiv_id is NULL when
-- regex resolution failed; cited_title_raw preserves the reference for later
-- resolution passes (local index / S2 fallback).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS citation_edges (
    id              INTEGER PRIMARY KEY,
    citing_id       TEXT NOT NULL REFERENCES papers (arxiv_id),
    ref_index       INTEGER NOT NULL,         -- position in the bibliography
    cited_arxiv_id  TEXT,                     -- versionless, NULL if unresolved
    cited_title_raw TEXT,                     -- raw \bibitem text (truncated)
    observed_at     TEXT NOT NULL,            -- when WE first saw this edge
    UNIQUE (citing_id, ref_index)
);

CREATE INDEX IF NOT EXISTS idx_edges_cited ON citation_edges (cited_arxiv_id)
    WHERE cited_arxiv_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_edges_observed ON citation_edges (observed_at);

-- ---------------------------------------------------------------------------
-- Title index — normalized title -> arXiv ID, built by backfill.py from the
-- Kaggle metadata snapshot. Resolution rung 3 (spike showed regex-only
-- resolves ~34%; most .bib entries carry titles but no arXiv IDs).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS title_index (
    normalized_title TEXT PRIMARY KEY,
    arxiv_id         TEXT NOT NULL
) WITHOUT ROWID;

-- ---------------------------------------------------------------------------
-- Acknowledgements — stored raw for later registry enrichment (layer-below
-- discovery). Not processed in this branch.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS acknowledgements (
    arxiv_id  TEXT PRIMARY KEY REFERENCES papers (arxiv_id),
    text      TEXT NOT NULL,
    observed_at TEXT NOT NULL
);
