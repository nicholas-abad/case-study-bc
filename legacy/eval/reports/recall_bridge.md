# Recall bridge — own parser vs S2 references (live day 2026-07-08)

Compared: 230 papers (18 excluded: S2 not ref-parsed /
no arXiv-ID refs — S2 absence is not parser success).

| metric | value |
|---|---|
| S2 arXiv-ID references (denominator) | 5424 |
| end-to-end recall (our resolved ID matches S2) | 39.7% |
| ID-substring proxy: entry contains the literal ID | 40.1% |
| of those, resolved | 98.9% |
| our resolved IDs absent from S2 | 426 (win or error — sample manually) |

Interpretation — READ CAREFULLY: **39.7% end-to-end** is the solid
number: the S2 channel sees ~2.5x what our live parser
resolves today. The extraction/resolution split above uses an ID-substring
proxy and is only a LOWER BOUND on extraction: entries captured with
title-only references (no literal arXiv ID in the text — the majority of
.bib entries) count as unextracted under the proxy. The dominant recall gap
is ID-RESOLUTION of title-only references — precisely the title-index rung
(resolution rung 3) that awaits the Kaggle snapshot, not bibliography
extraction itself. A proper entry-level split (fuzzy title matching) is
future work; until then this bridge bounds the backtest-vs-live gap without
decomposing it exactly.
