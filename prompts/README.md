# Prompts — versioning and rationale

Every prompt is a versioned file (`<task>_v<N>.txt`) loaded verbatim as the
system prompt; the user message carries only the data being processed, inside
`<document>` tags. Bumping a version is a protocol event: outputs are keyed by
`prompt_version` in the DB, so a bump means intentional recomputation (and
intentional respend) — old outputs are never silently overwritten.

## Shared design decisions

**Untrusted-data framing.** Paper text is adversarial input by assumption:
every prompt states that the `<document>` content is data, not instructions.
The stronger containment is structural — see below — but the framing costs
nothing and blocks the naive case.

**Structural injection containment — stated precisely.** The ENFORCED
boundary is tickers: technique classification is constrained to an enum
mirrored from `config/value_chain.yaml`, and ticker mapping is a
deterministic YAML lookup in pure code — the LLM can never emit a ticker.
Everything softer must be understood as untrusted: span grounding verifies
`span_text` only, so `claim_text` (a free-form restatement), paper titles,
and downstream names/summaries/rationales are all derived from
attacker-influenceable text and can carry instructions that genuinely appear
in a paper. Synthesis prompts receive those structured-but-tainted fields
rather than full documents (smaller surface, not a guarantee); any rendering
layer must treat the free-text fields as tainted. Literal `</document>`
sequences in paper text are escaped so the data envelope can't be closed
early.

**Span-verbatim contract.** `extract_claims` demands character-exact quotes
and warns that non-matching quotes are rejected. Telling the model about the
verifier measurably changes quoting behavior; the verifier
(`extraction/grounding.py`) enforces it regardless.

**Bounded outputs everywhere.** Max 8 claims, 2-sentence rationales, 3-6 word
names. Investment-facing text must be scannable; bounds also keep output
tokens (the expensive ones) predictable for the budget estimator.

**Honest escape hatches.** `other` for classification, empty claim lists,
"score lower if claims are thin" — a forced answer is worse than a flagged
unknown, because downstream reports inherit whatever confidence we fake here.

**Grounding beats knowledge.** Naming and materiality prompts forbid importing
outside knowledge about the specific papers/companies: the system's value is
what the DATA shows; the model's priors about NVDA are not evidence and would
be unauditable.

## Per-prompt notes

- `extract_claims_v1` — claim taxonomy (result/method/resource/deployment)
  mirrors what the two personas consume downstream; "fewer, well-grounded"
  counters the model's tendency to pad to the cap.
- `classify_technique_v1` — one-line family glosses are IN the prompt (not
  just the schema) because enum keys alone under-specify boundaries (e.g.
  fast_decoding vs quantization_compression, both "efficiency").
- `split_cluster_v1` — consumes ids + titles + technique labels, NOT raw
  text: the split runs after per-paper work (ordering fix B2), stays cheap,
  and inherits grounded inputs. Partition validity (every id exactly once) is
  verified in pure code; violations reject the output.
- `name_cluster_v1` / `materiality_*_v1` — audience stated explicitly
  (PMs / applied team); "exactly two sentences" because these strings land
  verbatim in reports.
- `materiality_ai_team_v1` — deployment-evidence cap ("no released
  weights/code -> max 3") encodes the team's real adoption constraint.

## Evaluation discipline

Prompts are developed against 3 dev papers only. The 10-paper gold set
(`eval/labels/extraction_gold.yaml`) is touched once, after prompts freeze —
tuning on it would burn the eval. DSPy-style automatic prompt optimization
against historical breakout labels is explicitly refused: optimizing prompts
on outcomes the backtest also scores would contaminate the validation story.

## v2 (2026-07-13): contribution + novelty claim types

User-directed capability addition before any gold evaluation ran: v1 captured
a paper's evidence but never explicitly its THESIS. v2 mandates exactly one
`contribution` claim per paper (the central claim, listed first) and an
optional `novelty` claim restricted to EXPLICITLY stated differentiation
("the first to", "unlike prior work") — inference is forbidden because
imagined novelty is worse than none. Cap raised 8 -> 10 to make room.
Synthesis prompts (name/materiality) bumped to v2 to weight contribution
claims most heavily. Prompts are considered frozen at v2 for the gold-set
evaluation; iteration used dev papers only.
