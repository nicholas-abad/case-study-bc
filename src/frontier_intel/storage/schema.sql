-- Frontier Lab Intelligence — the FULL storage schema: every table the system
-- uses, across ingestion (papers, blogs, X, conferences, podcasts, model cards,
-- usage), the register of labs+people, scoring, moves, the LLM spend ledger,
-- recent-lane extraction/judgment, and the validation panel.
--
-- A plain-language guide to these tables (grouped by pipeline stage, with
-- diagrams) lives beside this file: src/frontier_intel/storage/README.md.
--
-- Principles:
--   * raw_items is IMMUTABLE: acquisition is not re-runnable, parsing is.
--     Derived tables can always be rebuilt from raw payloads on disk.
--     (One carved-out exception: podcast transcript re-fetch upserts its
--     payload_path/content_hash in place — a re-fetch of the SAME episode.)
--   * Natural keys carry idempotency: re-ingesting a day is a no-op
--     (INSERT OR IGNORE against UNIQUE constraints), never a duplicate.
--   * Every row that feeds statistics carries observed_at so backtests can
--     enforce no-lookahead ("what did we know, when").
--   * Tables marked [v1-frozen] were populated by the ARCHIVED first
--     architecture (legacy/ — citation-burst detection, since abandoned). They
--     are retained because the delivered reports still read them for the
--     2023-24 backtest appendix; no live code writes them.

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
-- Citation edges — [v1-frozen] the input the archived burst detector consumed.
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
-- Title index — [v1-frozen] normalized title -> arXiv ID, built by the archived
-- backfill from the Kaggle metadata snapshot. Resolution rung 3 (spike showed
-- regex-only resolves ~34%; most .bib entries carry titles but no arXiv IDs).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS title_index (
    normalized_title TEXT PRIMARY KEY,
    arxiv_id         TEXT NOT NULL
) WITHOUT ROWID;

-- ---------------------------------------------------------------------------
-- Signals — attention events from corroboration channels (HN, HF Papers,
-- Bluesky, ...). One row per (source, external item, cited paper).
--   * observed_at is FIRST-seen and immutable ("what did we know, when" —
--     no-lookahead bookkeeping); last_observed_at tracks re-polls.
--   * value/comments are fetch-time state, refreshed on re-observation.
--     Backtests must never threshold on them — existence/count/timing only.
--   * tier encodes the costliness hierarchy (chatter < citations <
--     implementations); NOT NULL with no default — populated exclusively by
--     upsert_signal() from SOURCE_TIERS so it can't be silently forgotten.
--   * arxiv_id may reference papers we haven't ingested: such signals are
--     DISCOVERY input, never to be silently dropped by inner joins.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS signals (
    id               INTEGER PRIMARY KEY,
    source           TEXT NOT NULL,          -- 'hn' | 'hf_papers' | ...
    external_id      TEXT NOT NULL,          -- HN objectID / HF featured date
    arxiv_id         TEXT NOT NULL,          -- versionless
    kind             TEXT NOT NULL,          -- 'story' | 'feature' | ...
    value            INTEGER,                -- points/upvotes at last observation
    comments         INTEGER,
    event_at         TEXT NOT NULL,          -- ISO8601 UTC full timestamp (source truth)
    observed_at      TEXT NOT NULL,          -- first seen, immutable
    last_observed_at TEXT NOT NULL,
    url              TEXT,
    tier             TEXT NOT NULL,
    UNIQUE (source, external_id, arxiv_id)
);

CREATE INDEX IF NOT EXISTS idx_signals_arxiv ON signals (arxiv_id, source);
CREATE INDEX IF NOT EXISTS idx_signals_event ON signals (event_at);

-- ---------------------------------------------------------------------------
-- Backtest citations — S2-reconstructed streams for label/control/cohort
-- papers ONLY. [v1-frozen] Deliberately separate from citation_edges: backtest
-- reconstruction must never pollute the live tables. Restricted to citing
-- papers WITH arXiv IDs (protocol.yaml: arxiv_only_citers), event-timed by
-- the citing paper's arXiv v1 date resolved via the arXiv API (S2
-- publicationDate is unusable: venue/issue dates, including future ones).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS backtest_citations (
    id               INTEGER PRIMARY KEY,
    cited_arxiv_id   TEXT NOT NULL,          -- label/control/cohort paper
    citing_arxiv_id  TEXT NOT NULL,
    citing_v1_date   TEXT,                   -- ISO8601; NULL until resolved
    source           TEXT NOT NULL DEFAULT 's2',
    UNIQUE (cited_arxiv_id, citing_arxiv_id)
);

CREATE INDEX IF NOT EXISTS idx_bt_cited ON backtest_citations (cited_arxiv_id, citing_v1_date);
-- the v1-date resolver updates by citing id ~30k times; without this index
-- every update is a full-table scan (PR #4 review)
CREATE INDEX IF NOT EXISTS idx_bt_citing ON backtest_citations (citing_arxiv_id);

-- Roster of papers in the backtest, with their own v1 dates and roles. [v1-frozen]
-- role: 'anchor' (label anchor paper) | 'control' (curated non-winner) |
--       'cohort' (random sample). year_cohort drives the strictly-prior-
--       cohort curve rule (protocol.yaml: metrics.cohort_curves).
CREATE TABLE IF NOT EXISTS backtest_papers (
    arxiv_id    TEXT PRIMARY KEY,
    role        TEXT NOT NULL,
    label_id    TEXT,                         -- breakouts/non_winners id, if any
    v1_date     TEXT,                         -- ISO8601; resolved via arXiv API
    year_cohort INTEGER
);

-- ---------------------------------------------------------------------------
-- REGISTRY: entities (labs + people). The registry is an ACCUMULATOR, not a
-- guest list — labs are seeded from config; people enter via discovery lanes
-- (OpenAlex works, landmark reports, GitHub org membership, blog bylines,
-- Wayback team pages), each with its provenance recorded in `origin`.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS entities (
    id             INTEGER PRIMARY KEY,
    kind           TEXT NOT NULL,             -- 'person' | 'lab'
    canonical_name TEXT NOT NULL,
    origin         TEXT NOT NULL,             -- discovery lane: 'seed' | 'openalex' |
                                              -- 'lab_report' | 'github' | blog SOURCE |
                                              -- 'wayback_xai_team' ('burst' = v1-era rows)
    first_seen     TEXT NOT NULL,             -- ISO8601 UTC
    UNIQUE (kind, canonical_name)
);

-- Cross-namespace identities (arXiv author string, GitHub login, HF org,
-- domain, ...) with evidence and confidence tier. Does NO fuzzy merging:
-- same-name authors share an entity (documented limitation — proper
-- disambiguation needs OpenAlex IDs / coauthor graphs, later branch).
-- NOTE on tiers: the only writer is INSERT OR IGNORE, so a tier never
-- upgrades in place and a second entity claiming the same (namespace, value)
-- is dropped — first-writer-wins, a known conservative simplification.
CREATE TABLE IF NOT EXISTS identities (
    id           INTEGER PRIMARY KEY,
    entity_id    INTEGER NOT NULL REFERENCES entities (id),
    namespace    TEXT NOT NULL,               -- 'arxiv_author' | 'github' | 'hf_org' |
                                              -- 'domain' | 'x' | 'xai_team_page'
    value        TEXT NOT NULL,
    evidence_url TEXT,
    tier         TEXT NOT NULL,               -- 'confirmed' | 'strong' | 'weak'
    observed_at  TEXT NOT NULL,
    UNIQUE (namespace, value)
);

-- Why an entity is in the registry: one row per promotion event.
CREATE TABLE IF NOT EXISTS entity_promotions (
    id          INTEGER PRIMARY KEY,
    entity_id   INTEGER REFERENCES entities (id),  -- NULL = paper-level event
                                                   -- (e.g. burst w/o local authors)
    reason      TEXT NOT NULL,                -- 'burst_author' | 'seed' | ...
    paper_id    TEXT,                         -- the bursting paper, if any
    burst_id    INTEGER,                      -- bursts.id, if any
    detail      TEXT,                         -- human-readable provenance
    observed_at TEXT NOT NULL,
    UNIQUE (entity_id, reason, paper_id)
);

-- Per-person scoring signals, MATERIALIZED from discovery so the (pure) scorer
-- ranks "who matters" from numbers, not by re-parsing promotion prose. One row
-- per entity, upserted (ON CONFLICT) so the discovery and GitHub channels each
-- own their columns; discovery recomputes its aggregate fully each run
-- (idempotent). Alphabetical author lists earn no first/last-author credit.
-- latest_year IS live (populated by scripts/register_currency.py; drives the
-- contribution × recency cohorts on the dashboard).
CREATE TABLE IF NOT EXISTS contributor_signals (
    entity_id      INTEGER PRIMARY KEY REFERENCES entities (id),
    lab_key        TEXT,                          -- primary lab association
    n_lab_works     INTEGER NOT NULL DEFAULT 0,   -- OpenAlex recent works under the lab
    n_reports       INTEGER NOT NULL DEFAULT 0,   -- landmark reports authored (raw count)
    report_credit   REAL NOT NULL DEFAULT 0.0,    -- size-weighted report breadth (scorer input;
                                                  --   sum of scoring.report_size_weight, so a
                                                  --   focused report >> 1-of-561 on a mega-report)
    position_credit REAL NOT NULL DEFAULT 0.0,    -- U-shaped author-position credit
                                                  --   (sum over non-alphabetical reports of
                                                  --    scoring.position_weight: high at first
                                                  --    AND last author, hollow in the middle)
    alphabetical_n  INTEGER NOT NULL DEFAULT 0,   -- reports whose list is alphabetical (position void)
    github_login   TEXT,                          -- confirmed GitHub org membership (PR-B/2)
    n_repos_owned  INTEGER NOT NULL DEFAULT 0,
    latest_year    INTEGER,                        -- most recent activity year (recency)
    adoption_credit REAL NOT NULL DEFAULT 0.0,     -- max adoption %ile of models they built
                                                   --   (card->paper->author join; see
                                                   --    registry/adoption.py::credit_contributors)
    sources        TEXT NOT NULL DEFAULT '',       -- comma-set: openalex,lab_report,github
    updated_at     TEXT NOT NULL
);

-- Retained RAW author-position evidence: one row per (person, landmark report).
-- position_credit in contributor_signals is DERIVED from these rows, so the
-- position model (which U shape? what weight?) can be re-swept and measured
-- without re-running discovery (see scripts/position_sweep.py). Also a derived
-- cache; INSERT OR IGNORE keeps re-runs idempotent.
CREATE TABLE IF NOT EXISTS report_authorships (
    entity_id    INTEGER NOT NULL REFERENCES entities (id),
    arxiv_id     TEXT NOT NULL,              -- the landmark report
    position     INTEGER NOT NULL,           -- 0-based author order on that report
    n_authors    INTEGER NOT NULL,           -- author-list length
    alphabetical INTEGER NOT NULL,           -- 1 = list is alphabetical (position void)
    PRIMARY KEY (entity_id, arxiv_id)
);

-- ---------------------------------------------------------------------------
-- Detection outputs: fired bursts + report-time co-citation clusters. [v1-frozen]
-- Written only by the archived pipeline; still READ by delivery/build.py for
-- the reports' 2023-24 backtest appendix.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bursts (
    id          INTEGER PRIMARY KEY,
    paper_id    TEXT NOT NULL,
    detector    TEXT NOT NULL,                -- config name, e.g. 'accel-q0.95-s3.0'
    channel     TEXT NOT NULL,                -- 's2' | 'live'
    fire_week   INTEGER NOT NULL,             -- age-week (end-of-week convention applies)
    fire_date   TEXT NOT NULL,
    run_at      TEXT NOT NULL,
    UNIQUE (paper_id, detector, channel)
);

CREATE TABLE IF NOT EXISTS burst_clusters (
    id         INTEGER PRIMARY KEY,
    run_at     TEXT NOT NULL,                 -- clustering run timestamp
    cluster_key TEXT NOT NULL,                -- stable within a run
    paper_id   TEXT NOT NULL,
    label      TEXT,                          -- mechanical v1 label; LLM naming later
    UNIQUE (run_at, paper_id)
);

-- ---------------------------------------------------------------------------
-- Acknowledgements — stored raw for later registry enrichment (layer-below
-- discovery). Not processed in this branch.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS acknowledgements (
    arxiv_id  TEXT PRIMARY KEY REFERENCES papers (arxiv_id),
    text      TEXT NOT NULL,
    observed_at TEXT NOT NULL
);

-- ---------------------------------------------------------------------------
-- LLM layer (extraction branch). Conventions: every LLM output row carries
-- (a) the llm_runs row that produced it (spend provenance), (b) the
-- prompt_version it was computed under (recompute = intentional respend),
-- and (c) natural keys so re-runs are no-ops.
-- ---------------------------------------------------------------------------

-- Ledger: one row per API call, two-phase. A 'pending' row is committed
-- BEFORE the request is sent so a crash after the call never loses spend;
-- it is updated to ok/error/rejected with real usage afterwards. Raw usage
-- fields are stored (not only computed cost) so costs can be recomputed
-- under a corrected price table. NEVER written inside a multi-call
-- transaction.
CREATE TABLE IF NOT EXISTS llm_runs (
    id           INTEGER PRIMARY KEY,
    task         TEXT NOT NULL,               -- extract_claims | classify_technique | ...
    subject_id   TEXT NOT NULL,               -- paper_id or cluster_key the call is about
    model        TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending',  -- pending | ok | error | rejected
    request_id   TEXT,                        -- SDK _request_id (billing disputes)
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cache_creation_input_tokens INTEGER,
    cache_read_input_tokens     INTEGER,
    cost_usd     REAL,                        -- computed; recomputable from raw fields
    price_table_version TEXT,
    error_kind   TEXT,                        -- refusal | max_tokens | schema | http | ...
    output_json  TEXT,                        -- parsed output persisted on 'ok': paid
                                              -- results survive a crash between the
                                              -- ok-commit and the output-table commit
                                              -- (review fix C2). Kept for audit/replay;
                                              -- the automatic replay-reader lives in the
                                              -- archived v1 tree — live scripts avoid
                                              -- re-spend via their own skip-already-done
                                              -- checks instead.
    created_at   TEXT NOT NULL,
    updated_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_llm_runs_task ON llm_runs (task, subject_id, prompt_version);

-- Canonical documents: the exact text the LLM saw. [v1-frozen] Grounding matched
-- spans against THIS text (never raw LaTeX) — the LLM and the matcher must see
-- the same bytes. normalizer_version mirrors papers.parser_version semantics.
CREATE TABLE IF NOT EXISTS canonical_docs (
    paper_id     TEXT NOT NULL REFERENCES papers (arxiv_id),
    normalizer_version INTEGER NOT NULL,
    input_scope  TEXT NOT NULL,               -- full | abstract_only (e-print fallback)
    content_hash TEXT NOT NULL,
    payload_path TEXT NOT NULL,               -- canonical text on disk under data/
    created_at   TEXT NOT NULL,
    UNIQUE (paper_id, normalizer_version)
);

-- Span-grounded claims. [v1-frozen] grounded=0 rows are KEPT with reject_reason so the
-- rejection metric can be decomposed (hallucination vs matcher miss vs
-- output failure) instead of reported as one conflated number.
CREATE TABLE IF NOT EXISTS claims (
    id           INTEGER PRIMARY KEY,
    paper_id     TEXT NOT NULL REFERENCES papers (arxiv_id),
    run_id       INTEGER NOT NULL REFERENCES llm_runs (id),
    prompt_version TEXT NOT NULL,
    claim_type   TEXT NOT NULL,               -- contribution | novelty | result | method | resource | deployment
    claim_text   TEXT NOT NULL,
    span_text    TEXT NOT NULL,               -- verbatim quote per the model
    span_start   INTEGER,                     -- offsets into the canonical doc (matched)
    span_end     INTEGER,
    source_doc_hash TEXT NOT NULL,            -- canonical_docs.content_hash provenance
    grounded     INTEGER NOT NULL,            -- 1 = span matched canonical text
    reject_reason TEXT,                       -- hallucinated | near_miss | no_span
    observed_at  TEXT NOT NULL,
    UNIQUE (paper_id, prompt_version, claim_type, span_text)
);

-- Technique classification per paper. [v1-frozen] Onto the value_chain.yaml enum ONLY —
-- tickers are a deterministic YAML lookup in PURE code; the LLM never emits
-- a ticker string (prompt-injection containment).
CREATE TABLE IF NOT EXISTS paper_techniques (
    paper_id     TEXT NOT NULL REFERENCES papers (arxiv_id),
    prompt_version TEXT NOT NULL,
    run_id       INTEGER NOT NULL REFERENCES llm_runs (id),
    technique    TEXT NOT NULL,               -- enum key from config/value_chain.yaml
    confidence   TEXT NOT NULL,               -- high | medium | low
    rationale    TEXT,
    observed_at  TEXT NOT NULL,
    UNIQUE (paper_id, prompt_version)
);

-- Clustering-run provenance. [v1-frozen] Post-split memberships are written as NEW
-- burst_clusters rows under a new run_at; this table records lineage.
CREATE TABLE IF NOT EXISTS cluster_runs (
    run_at       TEXT PRIMARY KEY,
    method       TEXT NOT NULL,               -- llm-split (co-citation runs predate this table and are unmarked)
    parent_run_at TEXT,                       -- the run this one refines
    detail       TEXT
);

CREATE TABLE IF NOT EXISTS cluster_names (
    run_at       TEXT NOT NULL,
    cluster_key  TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    run_id       INTEGER NOT NULL REFERENCES llm_runs (id),
    name         TEXT NOT NULL,
    summary      TEXT,
    observed_at  TEXT NOT NULL,
    UNIQUE (run_at, cluster_key, prompt_version)
);

-- Materiality per POST-split cluster x persona. [v1-frozen] Scored only against the
-- cluster set named by run_at (ordering guard: split before scoring).
CREATE TABLE IF NOT EXISTS cluster_materiality (
    run_at       TEXT NOT NULL,
    cluster_key  TEXT NOT NULL,
    persona      TEXT NOT NULL,               -- investment | ai_team
    prompt_version TEXT NOT NULL,
    run_id       INTEGER NOT NULL REFERENCES llm_runs (id),
    score        INTEGER NOT NULL,            -- 1..5 per the rubric
    verdict      TEXT NOT NULL,               -- investment: watch|thesis-relevant|actionable
                                              -- ai_team: ignore|investigate|adopt
    rationale    TEXT NOT NULL,
    observed_at  TEXT NOT NULL,
    UNIQUE (run_at, cluster_key, persona, prompt_version)
);

-- Deep-dive dossiers: the read-only agent's synthesis of a top movement.
-- An AUDIT ARCHIVE: persisted for provenance; rendering uses the in-memory
-- result, so nothing SELECTs from this table.
-- content_json is the RESOLVED, grounding-checked dossier (evidence quotes are
-- filled from claims by claim_id, never trusted from the model). run_id anchors
-- the terminal submit turn for spend provenance; cost_usd sums ALL turns of the
-- agent run (the read turns cost money too). turns records loop length.
CREATE TABLE IF NOT EXISTS dossiers (
    run_at         TEXT NOT NULL,               -- clustering run the dossier is about
    cluster_key    TEXT NOT NULL,
    prompt_version TEXT NOT NULL,               -- dossier agent prompt version
    run_id         INTEGER NOT NULL REFERENCES llm_runs (id),  -- terminal submit turn
    model          TEXT NOT NULL,
    content_json   TEXT NOT NULL,               -- resolved Dossier (schemas.ResolvedDossier)
    turns          INTEGER NOT NULL,            -- agent loop turns taken
    cost_usd       REAL NOT NULL,               -- summed spend across all turns
    observed_at    TEXT NOT NULL,
    UNIQUE (run_at, cluster_key, prompt_version)
);

-- Blog posts: per-source table (per-source data-model design; each source's table is
-- shaped to its own author semantics — papers: ordered list, tweets: single column,
-- blogs: the optional link below). The row itself
-- carries the lab-theme signal (category); authorship is a SEPARATE optional link
-- table because blog bylines are weak — absent, prose, or team-authored — unlike
-- papers (ordered list) or tweets (single column). publisher covers non-lab feeds
-- (newsletters ride along with lab_key NULL).
CREATE TABLE IF NOT EXISTS blog_posts (
    id           INTEGER PRIMARY KEY,
    lab_key      TEXT,                        -- tracked-lab key, NULL for newsletters
    publisher    TEXT NOT NULL,               -- lab key or newsletter slug
    url          TEXT NOT NULL,               -- natural key (idempotent upsert)
    title        TEXT,
    category     TEXT,                        -- lab's own taxonomy -> lab-theme rollup
    published_at TEXT,                        -- raw feed/page date string
    retrieved_at TEXT NOT NULL,
    UNIQUE (url)
);

-- MAY be zero rows for a post (author-less/team posts). entity_id NULL until the
-- byline resolves to a register entity (never a false merge). byline_source records
-- HOW the name was extracted (jsonld | em | written_by | feed) — evidence tiering.
CREATE TABLE IF NOT EXISTS blog_post_authors (
    blog_post_id  INTEGER NOT NULL REFERENCES blog_posts (id),
    entity_id     INTEGER REFERENCES entities (id),
    name          TEXT NOT NULL,              -- byline as written
    position      INTEGER NOT NULL,
    byline_source TEXT NOT NULL,
    PRIMARY KEY (blog_post_id, position)
);

-- Blog article BODIES — captured separately from blog_posts (which is feed/index
-- metadata, titles only) so the recent-extraction lane has text to ground
-- against. published_iso is parsed ONCE at fetch time from the raw feed string
-- (blog_posts.published_at is RFC-822-ish) so scoring can date-join cleanly.
-- status records the honest fetch outcome; blocked/empty rows are counted, not
-- retried forever, and never silently dropped.
CREATE TABLE IF NOT EXISTS blog_bodies (
    url           TEXT PRIMARY KEY REFERENCES blog_posts (url),
    text          TEXT,                       -- extracted article text (NULL unless ok)
    published_iso TEXT,                       -- ISO date parsed from the feed string
    status        TEXT NOT NULL,              -- ok | blocked | empty | stale | undated
    fetched_at    TEXT NOT NULL
);

-- Conference talks: per-source table (virtual-site JSON of NeurIPS/ICML/ICLR —
-- one GET per venue-year, no scraping fragility). session_type IS the prominence
-- signal (oral/spotlight vs poster; spotlights hide in `decision`, not eventtype).
CREATE TABLE IF NOT EXISTS conference_talks (
    id           INTEGER PRIMARY KEY,
    conference   TEXT NOT NULL,               -- neurips | icml | iclr
    year         INTEGER NOT NULL,
    title        TEXT NOT NULL,
    session_type TEXT NOT NULL,               -- oral | spotlight | poster | keynote | other
    decision     TEXT,                        -- raw decision string (provenance)
    topic        TEXT,
    url          TEXT NOT NULL,               -- virtual-site URL (natural key)
    paper_url    TEXT,                        -- OpenReview forum link
    date         TEXT,
    retrieved_at TEXT NOT NULL,
    UNIQUE (url)
);

-- Ordered speakers with their STATED institution at the conference — a dated
-- affiliation snapshot (fresher than publication-lagged OpenAlex; feeds the moves
-- lane: same person + different lab-mapped institutions across years = transition).
-- entity_id is MATCHED against the register, never created here: conference authors
-- are academia-heavy, and minting entities for all of them would pollute the register.
CREATE TABLE IF NOT EXISTS talk_speakers (
    talk_id     INTEGER NOT NULL REFERENCES conference_talks (id),
    entity_id   INTEGER REFERENCES entities (id),
    name        TEXT NOT NULL,                -- as stated in the conference data
    affiliation TEXT,                         -- institution string as stated
    position    INTEGER NOT NULL,             -- 0-based author order
    PRIMARY KEY (talk_id, position)
);

-- Podcast episodes: per-source table. The signal is who APPEARS (episode_people
-- with a role), not "the author" — and the register-gated design means people
-- rows exist only for episodes that touch tracked people (~2% measured), which
-- is also the shortlist for the windowed LLM transcript pass (next slice).
CREATE TABLE IF NOT EXISTS podcast_episodes (
    id                   INTEGER PRIMARY KEY,
    show                 TEXT NOT NULL,       -- config key (dwarkesh, lex, …)
    title                TEXT,
    natural_key          TEXT NOT NULL,       -- guid > link > audio_url. Megaphone feeds
                                              -- REUSE one <link> across items (CogRev: 273
                                              -- of 359 episodes shared links) — the guid is
                                              -- the only per-episode identity
    url                  TEXT,                -- episode link (display; may be shared)
    published_at         TEXT,                -- ISO-8601 when parseable, else raw
    audio_url            TEXT,                -- enclosure MP3 (Whisper fallback input)
    transcript_available INTEGER NOT NULL DEFAULT 0,  -- inline in content:encoded
    retrieved_at         TEXT NOT NULL,
    UNIQUE (natural_key)
);

-- Register-matched people on an episode. MATCH-DON'T-CREATE (podcast guests are
-- mostly out-of-world): a row exists only when a register entity's canonical name
-- appears in the episode title (match_source='title', role='mentioned' — a title
-- hit is a mention, not proof of guesting). The transcript-windowed LLM pass
-- PROMOTES rows (role -> guest/host, match_source -> 'transcript') via UPDATE —
-- the PK (episode_id, name) means it must update, never double-insert.
CREATE TABLE IF NOT EXISTS episode_people (
    episode_id   INTEGER NOT NULL REFERENCES podcast_episodes (id),
    entity_id    INTEGER NOT NULL REFERENCES entities (id),
    name         TEXT NOT NULL,               -- canonical register name matched
    role         TEXT NOT NULL,               -- guest | host | mentioned
    match_source TEXT NOT NULL,               -- title | transcript
    PRIMARY KEY (episode_id, name)
);

-- Move leads: the staging table unifying "X moved to Y" claims from EVERY lane
-- (conference affiliation-transitions, podcast transcript quotes, future news/
-- agent) — deliberately SEPARATE from verified facts. A lead is a claim about the
-- world (untrusted, esp. from injectable transcript text); only status='confirmed'
-- leads feed merge_moves -> the harness -> the persona report. The cited
-- verification lane (moves agent / human) flips status; the quote gate alone is
-- NOT verification (an adversary controlling a transcript satisfies it).
CREATE TABLE IF NOT EXISTS move_leads (
    id             INTEGER PRIMARY KEY,
    source         TEXT NOT NULL,             -- conference | podcast | news | agent
    person         TEXT NOT NULL,             -- normalized name
    entity_id      INTEGER REFERENCES entities (id),  -- linked when in the register
    from_org       TEXT,
    to_org         TEXT NOT NULL,
    when_hint      TEXT,
    evidence_quote TEXT,
    evidence_url   TEXT,
    status         TEXT NOT NULL DEFAULT 'unverified',  -- unverified|confirmed|rejected
    attention      INTEGER,                   -- crowd weight (HN points+comments; rumor tier)
    first_seen     TEXT NOT NULL,
    last_seen      TEXT NOT NULL,
    UNIQUE (source, person, to_org)           -- one lead per (lane, person, dest)
);

-- X (Twitter) VISIBILITY metrics from the licensed pay-per-use API (NOT scraping).
-- Feeds the separate visibility axis, never the contribution score. entity_id links
-- to the register when the handle is known-attached; NULL for an unlinked handle.
CREATE TABLE IF NOT EXISTS x_user_metrics (
    handle        TEXT PRIMARY KEY,          -- lowercased username, no '@'
    entity_id     INTEGER REFERENCES entities (id),
    user_id       TEXT,
    name          TEXT,
    followers     INTEGER,
    following     INTEGER,
    tweets        INTEGER,
    listed        INTEGER,                    -- # public lists (curation/authority proxy)
    verified      INTEGER NOT NULL DEFAULT 0,
    retrieved_at  TEXT NOT NULL
);

-- Model & system cards — LAB-published signal (the brief names these explicitly).
-- A card is attributed to the LAB (first-class entity), not a person. Two source
-- tiers: HuggingFace model cards (structured, carry downloads/recency) and curated
-- lab-site system cards (OpenAI/Anthropic safety cards). natural_key = source URL /
-- HF id, so re-ingest is idempotent and a revised card refreshes in place.
CREATE TABLE IF NOT EXISTS model_cards (
    natural_key   TEXT PRIMARY KEY,           -- hf:<model_id> | url:<card_url>
    lab_key       TEXT NOT NULL,              -- owning lab (first-class entity)
    kind          TEXT NOT NULL,              -- 'model_card' | 'system_card'
    source        TEXT NOT NULL,              -- 'huggingface' | 'lab_site'
    model         TEXT,                       -- model / card name
    url           TEXT NOT NULL,
    downloads     INTEGER,                    -- HF adoption signal (NULL for lab-site)
    published_at  TEXT,                       -- card last-modified / publish date
    text          TEXT,                       -- card body (markdown/plain), for extraction
    gated         INTEGER NOT NULL DEFAULT 0, -- 1 = body behind a license wall (Meta)
    paper_arxiv_id TEXT,                       -- linked arXiv paper (from the card text)
    retrieved_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_model_cards_lab ON model_cards (lab_key);

-- Extracted insights — structured, attributed, quote-grounded developments (the
-- extraction layer). Attribution (lab_key, source_url) comes from the ingested
-- source's provenance, not the model; `quote` is the verbatim span that grounds
-- the summary (ungrounded insights are dropped upstream, never stored).
CREATE TABLE IF NOT EXISTS insights (
    id            INTEGER PRIMARY KEY,
    lab_key       TEXT NOT NULL,
    source_type   TEXT NOT NULL,              -- model_card | system_card | blog | ...
    source_url    TEXT NOT NULL,              -- the primary source (clean citation)
    kind          TEXT NOT NULL,              -- capability | release | benchmark | ...
    summary       TEXT NOT NULL,
    quote         TEXT NOT NULL,              -- verbatim grounding span
    confidence    TEXT NOT NULL,
    extracted_at  TEXT NOT NULL,
    UNIQUE (source_url, summary)              -- idempotent re-extraction
);
CREATE INDEX IF NOT EXISTS idx_insights_lab ON insights (lab_key);

-- Value-chain technique tag for a recent insight (Option B): maps a fresh
-- development to ONE value_chain family so the investment lead can surface the
-- NON-OBVIOUS mid-cap beneficiary (interconnect/memory/neocloud) instead of the
-- mega-cap lab proxy. LLM-classified; idempotent per (source_url, prompt_version).
CREATE TABLE IF NOT EXISTS recent_insight_techniques (
    source_url     TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    family         TEXT NOT NULL,             -- a value_chain family key, or 'other'
    confidence     TEXT,                      -- high | med | low
    rationale      TEXT,
    run_id         INTEGER REFERENCES llm_runs (id),
    created_at     TEXT NOT NULL,
    UNIQUE (source_url, prompt_version)
);

-- Per-persona materiality verdict for a recent insight (Option B judgment layer):
-- the SAME rubric cluster_materiality uses (1..5 + verdict + rationale), but pointed
-- at a single recent development (keyed by its representative source_url) and scored
-- CROSS-VENDOR — a `vendor` column so each of {sonnet, openai} records its own blind
-- verdict. Inter-model agreement (computed at read time) is the confidence signal;
-- disagreement is surfaced as "contested", never silently resolved. Idempotent per
-- (source_url, persona, vendor, prompt_version).
CREATE TABLE IF NOT EXISTS recent_materiality (
    source_url     TEXT NOT NULL,
    persona        TEXT NOT NULL,             -- investment | ai_team
    vendor         TEXT NOT NULL,             -- sonnet | openai (blind second opinion)
    prompt_version TEXT NOT NULL,
    run_id         INTEGER REFERENCES llm_runs (id),
    score          INTEGER NOT NULL,          -- 1..5 per the rubric
    verdict        TEXT NOT NULL,             -- investment: watch|thesis-relevant|actionable
                                              -- ai_team: ignore|investigate|adopt
    rationale      TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    UNIQUE (source_url, persona, vendor, prompt_version)
);

-- Model usage observations — real-world ADOPTION for open AND closed models, from
-- OpenRouter's rankings (per-model inference traffic). Unlike model_cards.downloads
-- (overwritten in place), this is APPEND-ONLY: each observation carries the data's
-- own `observed_date`, so it forms a genuine time-series for momentum (rank rising/
-- falling) with no lookahead. `observed_at` is the retrieval wall-clock (provenance).
-- For view='month' a row is the trailing-30-day cumulative total as of observed_date.
CREATE TABLE IF NOT EXISTS model_usage (
    model_slug        TEXT NOT NULL,           -- FULL OR permaslug, e.g. 'deepseek/deepseek-r1-0528'
                                               --   (variants are distinct rows; canonical_key aggregates)
    canonical_key     TEXT,                    -- crosswalk key (model_identity); NULL if unresolved
    lab_key           TEXT,                    -- mapped lab (NULL if outside our 9 tracked labs)
    observed_date     TEXT NOT NULL,           -- the row's own date (the no-lookahead key)
    view              TEXT NOT NULL,           -- day | week | month | trending
    prompt_tokens     INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    requests          INTEGER NOT NULL DEFAULT 0,
    source            TEXT NOT NULL,           -- 'live' | 'wayback_api' | 'wayback_page'
    observed_at       TEXT NOT NULL,           -- retrieval timestamp (provenance)
    PRIMARY KEY (model_slug, observed_date, view)
);
CREATE INDEX IF NOT EXISTS idx_model_usage_key ON model_usage (canonical_key, view, observed_date);

-- Org X posts — LAB-channel announcements from the official (licensed, pay-per-use)
-- X API; the brief's most-emphasized medium ("especially X" + org accounts as an
-- official lab channel). Original posts only (no retweets/replies — the paid
-- resource buys announcements, not chatter). Content for the extraction layer;
-- also the only official channel DeepSeek has (its blog is null). Append-only by
-- post id; re-ingest is a no-op, refreshes use since_id.
CREATE TABLE IF NOT EXISTS x_posts (
    post_id       TEXT PRIMARY KEY,           -- X's own id (also the since_id cursor)
    handle        TEXT NOT NULL,              -- lowercased org username, no '@'
    lab_key       TEXT NOT NULL,              -- owning lab (first-class entity)
    text          TEXT NOT NULL,
    created_at    TEXT,                       -- post time (ISO8601, from the API)
    likes         INTEGER,
    reposts       INTEGER,
    entity_id     INTEGER REFERENCES entities (id),  -- NULL = lab org post; set = a
                                              -- person's post. (Column was ALTER-added on
                                              -- existing DBs, which can't gain the FK —
                                              -- declared here so fresh DBs carry it.)
    retrieved_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_x_posts_lab ON x_posts (lab_key, created_at);

-- Scoring-validation panel: blind pairwise "who matters more?" comparisons used
-- to validate the contributor score against a 3-vendor LLM jury + a human, on
-- anonymized evidence dossiers. panel_pairs is the sampled comparison set;
-- panel_verdicts collects one row per (pair, judge). Both seeded/replayable.
CREATE TABLE IF NOT EXISTS panel_pairs (
    pair_id     TEXT PRIMARY KEY,             -- deterministic id (seed + entities)
    entity_a    INTEGER NOT NULL REFERENCES entities (id),
    entity_b    INTEGER NOT NULL REFERENCES entities (id),
    stratum     TEXT NOT NULL,                -- layer_below | adjacent | score_vs_fame | anchor
    rank_a      INTEGER,                      -- contributor-score rank at sample time
    rank_b      INTEGER,
    role_a      TEXT,                         -- lead | layer_below | unknown (gold/proxy)
    role_b      TEXT,
    seed        INTEGER NOT NULL,             -- sampling seed (replayability)
    created_at  TEXT NOT NULL,
    -- NOTE: order-sensitive — in-run sampling dedups on the sorted pair, but the
    -- constraint alone wouldn't block a swapped (b, a) from a different seed.
    UNIQUE (entity_a, entity_b)
);

CREATE TABLE IF NOT EXISTS panel_verdicts (
    pair_id     TEXT NOT NULL REFERENCES panel_pairs (pair_id),
    judge       TEXT NOT NULL,                -- claude | gemini | openai | human
    choice      TEXT NOT NULL,                -- A | B | tie  (A = entity_a, B = entity_b)
    reason      TEXT,                         -- one-line justification (evidence-based)
    model       TEXT,                         -- model id for LLM judges; NULL for human
    run_id      INTEGER REFERENCES llm_runs (id),
    presented_a INTEGER NOT NULL,             -- which entity was shown as "A" (position-bias guard)
    created_at  TEXT NOT NULL,
    UNIQUE (pair_id, judge)
);
