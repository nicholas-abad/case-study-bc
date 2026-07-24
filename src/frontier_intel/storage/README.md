# The database, explained

Everything the system knows lives in **one SQLite file**: `data/frontier.sqlite`
(~107 MB, **not in Git** — it's derived data, rebuildable by re-running ingestion, and
committing a large binary would bloat the repository forever). The full table
definitions live next to this file in [`schema.sql`](schema.sql); this document is the
plain-language guide to them.

**You don't need the database to view results** — the dashboard reads committed JSON
snapshots. You need it only to *re-run the pipeline* (see the root README's Quickstart,
or restore a shared copy via `unzip dist/frontier-sqlite.zip`).

## The mental model: five layers

Data flows in one direction — raw material comes in at the top, finished judgments
come out at the bottom:

```mermaid
flowchart TD
    A["1 · RAW MATERIAL<br/>papers, blog posts, X posts, model cards,<br/>usage rankings, talks, podcasts"]
    B["2 · THE REGISTER<br/>who exists: labs + people,<br/>their linked identities"]
    C["3 · SCORES & SIGNALS<br/>who matters (contributor score),<br/>what shipped (insights), what's used (adoption)"]
    D["4 · JUDGMENTS<br/>per-persona materiality verdicts,<br/>value-chain reads, move leads"]
    E["5 · VALIDATION<br/>the blind jury's verdicts<br/>vs. the frozen answer keys"]
    L["LLM SPEND LEDGER<br/>llm_runs — every AI call:<br/>model, tokens, cost"]
    A --> B --> C --> D --> E
    L -.every LLM-produced row points back here.-> D
```

Two "spines" hold it together:

- **`entities.id`** — every person-shaped fact (an identity, a score, a paper
  authorship, a byline, a move lead, a jury pairing) points back to one row in
  `entities`, so "Daya Guo" is a single thing across all sources.
- **`llm_runs.id`** — every row an AI model produced (a claim, a verdict, a
  classification) points back to the exact ledger entry that paid for it, so any AI
  output can be traced to *which model said it, when, and at what cost*.

```mermaid
erDiagram
    entities ||--o{ identities : "has linked accounts"
    entities ||--|| contributor_signals : "has one score row"
    entities ||--o{ report_authorships : "authored landmark reports"
    entities ||--o{ move_leads : "may be moving"
    entities ||--o{ panel_pairs : "compared by the jury"
    llm_runs ||--o{ recent_materiality : "paid for verdict"
    llm_runs ||--o{ recent_insight_techniques : "paid for classification"
    llm_runs ||--o{ panel_verdicts : "paid for jury vote"
    insights ||--o{ recent_materiality : "judged per persona"
    insights ||--o{ recent_insight_techniques : "mapped to value chain"
    panel_pairs ||--o{ panel_verdicts : "voted on"
```

## Table guide, by layer

*(A table marked **[v1-frozen]** was filled by the archived first architecture
(`legacy/` — citation-burst detection, since abandoned). It is kept because the
delivered reports still read it for the 2023-24 backtest appendix; nothing live
writes to it.)*

### 1 · Raw material (ingestion)

| Table | What it stores, in one sentence |
|---|---|
| `raw_items` | Every fetched payload's fingerprint (source, natural key, hash) — the immutable "what did we download, when" record. |
| `papers` + `paper_authors` | arXiv papers with their **ordered** author lists (author position drives the contributor score). |
| `signals` | Attention events — a Hacker News story or HuggingFace feature pointing at a paper. |
| `blog_posts` + `blog_post_authors` + `blog_bodies` | Lab blog/newsroom posts, their bylines (linked to people), and fetched article text for grounded extraction. |
| `conference_talks` + `talk_speakers` | Conference program entries and who's speaking. |
| `podcast_episodes` + `episode_people` | Podcast episodes and the register people mentioned in them. |
| `x_posts` | X/Twitter posts from lab + researcher accounts (official paid API only), with like counts for the engagement gate. |
| `x_user_metrics` | Follower/authority metrics per X handle. |
| `model_cards` | Model/system cards from release pages — the highest-authority source tier. |
| `model_usage` | Daily OpenRouter usage rankings (~3 years, Wayback-backfilled) — real-world model adoption over time. |
| `acknowledgements` | Raw paper acknowledgements, stored for later use (not yet processed). |
| `citation_edges`, `title_index`, `backtest_citations`, `backtest_papers` | **[v1-frozen]** citation graphs and lookup indexes the archived burst detector used. |

### 2 · The register (who exists)

| Table | What it stores |
|---|---|
| `entities` | The master list: one row per lab or person, with how they were discovered (`origin`). |
| `identities` | A person's linked accounts — arXiv name, GitHub login, X handle — each with evidence and a confidence tier. |
| `entity_promotions` | The audit trail of *why* each entity entered the register. |

### 3 · Scores & signals (who/what matters)

| Table | What it stores |
|---|---|
| `contributor_signals` | One row per person: the raw numbers (works, reports, GitHub, adoption credit, latest activity year) the contributor score is computed from. |
| `report_authorships` | Who authored which landmark report, at which author position. |
| `insights` | Quote-grounded developments extracted from lab channels ("Qwen3.8 launched with 2.4T parameters" + the verbatim source sentence). |
| `bursts`, `burst_clusters`, `cluster_runs`, `cluster_names` | **[v1-frozen]** the archived detector's citation bursts and their clustering into named "movements". |
| `claims`, `paper_techniques`, `canonical_docs` | **[v1-frozen]** span-grounded claims extracted from backtest papers, their technique labels, and the exact text the LLM saw. |

### 4 · Judgments (what to do about it)

| Table | What it stores |
|---|---|
| `recent_materiality` | The cross-vendor verdict per development × persona: two AI judges' 1–5 scores + verdicts + reasoning (agreement = confidence; disagreement = "contested"). |
| `recent_insight_techniques` | Each development's value-chain classification — which technique family it drives, hence which suppliers benefit. |
| `move_leads` | Staged personnel-move leads (person → destination, evidence URL, status: unverified / confirmed / rejected). |
| `cluster_materiality` | **[v1-frozen]** the same per-persona verdict idea, applied to the backtest's paper clusters. |
| `dossiers` | Audit archive of the deep-dive agent's backtest outputs (persisted for provenance; nothing reads it back). |

### 5 · Validation + the ledger

| Table | What it stores |
|---|---|
| `panel_pairs` + `panel_verdicts` | The blind scoring jury: sampled "who matters more?" pairs and each vendor's (and the human's) votes. |
| `llm_runs` | **The spend ledger** — every LLM call ever made: task, model, tokens, cost, status. The budget ceiling is enforced against this table *before* each call. |

## Conventions (why the schema looks the way it does)

- **Natural keys = idempotency.** Every table's UNIQUE constraint is a real-world key
  (an arXiv ID, a post ID, a URL + version). Re-running any ingest hits
  `INSERT OR IGNORE` and is a no-op — never a duplicate, never a surprise.
- **`observed_at` = no lookahead.** Rows record when *we first saw* a fact, so any
  backtest can honestly answer "what did we know on day X?".
- **The raw layer is immutable.** `raw_items` rows are never edited (one carve-out:
  a podcast transcript re-fetch may update its own payload pointer).
- **Additive migrations only.** New columns are added by `db.py:_migrate()` with
  `ALTER TABLE ... ADD COLUMN`; nothing is ever dropped or rewritten in place.

## Exploring it yourself

```bash
sqlite3 data/frontier.sqlite '.tables'                          # list all tables
sqlite3 data/frontier.sqlite '.schema insights'                 # one table's definition
sqlite3 -header -column data/frontier.sqlite \
  'SELECT model, COUNT(*), ROUND(SUM(cost_usd),2) FROM llm_runs GROUP BY model'
```
