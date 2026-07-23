"use client";

import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Search, Trophy, X } from "lucide-react";
import { Badge, Card } from "./ui";
import { cn } from "@/lib/cn";
import type { MoveItem, MovesData, RankedData, RankedPerson, SweepRow } from "@/lib/types";

// Match register names to move-lane persons (accent- and case-insensitive), so a
// contested/confirmed departure surfaces on the ranked row — the register's lab
// chip is the affiliation of RECORD, which a rumored move may quietly contradict.
const normName = (s: string) =>
  s.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "").trim();

// A move surfaced on a ranked row: rumor = contested (warn), verified = confirmed.
// Only flag when the move LEAVES the person's currently-registered lab (from_org ==
// lab) — that's what actually contests the affiliation on the row. This drops the
// rumor-tier noise: self-loops (already-at-that-lab) and from-unknown speculation.
function MoveFlag({ mv, lab }: { mv?: MoveItem; lab: string | null }) {
  if (!mv || !mv.from_org || !lab || normName(mv.from_org) !== normName(lab)) return null;
  const gone = ["departed", "unknown", "unknown_destination", ""].includes(
    (mv.to_org ?? "").toLowerCase(),
  );
  const dest = mv.to_name && !gone ? ` → ${mv.to_name}` : "";
  const base =
    mv.status === "verified" ? `moved${dest}` : gone ? "rumored to be leaving" : `rumored${dest}`;
  // a lead that needs manual review (e.g. LinkedIn source) is shown, but clearly
  // marked "review" and never as a confident (accent) verdict.
  const text = mv.review ? `${base} · review` : base;
  const title =
    `${mv.from_name ?? mv.from_org ?? "?"} → ${mv.to_name ?? mv.to_org ?? "?"}` +
    `${mv.when ? " · " + mv.when : ""} · ${mv.status}` +
    `${mv.n_sources > 1 ? ", " + mv.n_sources + " sources" : ""}` +
    (mv.review ? ` — ⚠ manual review: ${mv.review}` : " — see Moves for the citation");
  return (
    <span title={title}>
      <Badge tone={mv.status === "verified" && !mv.review ? "accent" : "warn"}>{text}</Badge>
    </span>
  );
}

// Signal palette (categorical; ordered by weight). Fixed hexes read well on both
// themes. MUST list every signal in scoring.WEIGHTS (registry/scoring.py) — a missing
// one (adoption was omitted) leaves the breakdown bar under-filled vs the shown score
// and hides that signal entirely.
const SIGNAL_ORDER = ["position", "frequency", "reports", "github", "adoption", "corroboration"] as const;
const SIGNAL_META: Record<string, { label: string; color: string; blurb: string }> = {
  position: {
    label: "Author position",
    color: "#1b5ce0",
    blurb: "U-shaped: first (did-the-work) + last (senior/PI), graded, alphabetical-aware",
  },
  frequency: { label: "Frequency", color: "#12875a", blurb: "recent works under the lab" },
  reports: { label: "Landmark reports", color: "#b5730e", blurb: "on the lab's flagship papers" },
  github: { label: "GitHub ownership", color: "#8b5cf6", blurb: "ships code (non-publishing engineers)" },
  adoption: { label: "Adoption", color: "#0891b2", blurb: "real-world model usage attributed to their lab" },
  corroboration: { label: "Multi-source", color: "#64748b", blurb: "found by ≥2 independent channels" },
};

function labText(lab: string | null): string {
  return lab ?? "unknown";
}

function BreakdownBar({ breakdown, max }: { breakdown: Record<string, number>; max: number }) {
  return (
    <div className="flex h-2 w-full overflow-hidden rounded-full bg-hair">
      {SIGNAL_ORDER.map((k) => {
        const v = breakdown[k] ?? 0;
        if (v <= 0) return null;
        return (
          <div
            key={k}
            title={`${SIGNAL_META[k].label}: ${v.toFixed(3)}`}
            style={{ width: `${(v / max) * 100}%`, background: SIGNAL_META[k].color }}
          />
        );
      })}
    </div>
  );
}

function Legend() {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1.5">
      {SIGNAL_ORDER.map((k) => (
        <span key={k} className="inline-flex items-center gap-1.5 text-[11.5px] text-muted">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: SIGNAL_META[k].color }} />
          {SIGNAL_META[k].label}
        </span>
      ))}
    </div>
  );
}

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card className="px-4 py-3.5">
      <div className="font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">{label}</div>
      <div className="tnum mt-1.5 font-mono text-2xl font-semibold tracking-tight text-ink">{value}</div>
      {hint && <div className="mt-0.5 text-[11px] text-faint">{hint}</div>}
    </Card>
  );
}

function SweepPanel({
  title,
  subtitle,
  rows,
  chosen,
}: {
  title: string;
  subtitle: string;
  rows: SweepRow[];
  chosen: string;
}) {
  return (
    <Card className="p-4">
      <div className="font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">{title}</div>
      <div className="mt-0.5 mb-3 text-[12px] text-muted">{subtitle}</div>
      <div className="space-y-2">
        {rows.map((r) => {
          const win = r.name === chosen; // emphasize the ADOPTED row (ties don't read as co-winners)
          return (
            <div key={r.name} className="flex items-center gap-2.5">
              <div className="w-28 shrink-0 truncate font-mono text-[12px] text-inksoft">
                {r.name}
                {r.name === chosen && <span className="ml-1 text-accent">★</span>}
              </div>
              <div className="relative h-4 flex-1 overflow-hidden rounded bg-hair">
                {/* chance baseline at 0.5 */}
                <div className="absolute inset-y-0 left-1/2 w-px bg-faint/50" />
                <div
                  className={cn("h-full rounded", win ? "bg-accent" : "bg-inksoft/35")}
                  style={{ width: `${r.auc * 100}%` }}
                />
              </div>
              <div className={cn("tnum w-10 text-right font-mono text-[12px]", win ? "font-semibold text-accent" : "text-muted")}>
                {r.auc.toFixed(2)}
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-2.5 font-mono text-[10px] text-faint">vertical line = 0.50 (chance) · ★ = adopted</div>
    </Card>
  );
}

// Each cohort carries the EXACT assignment rule (mirrors registry.recent_window.
// cohort_of) plus how to read it. `blurb` is the card one-liner; `rule`/`read`
// are shown on click. The two axes: contribution = score vs the register's 75th-
// percentile cut (ties land the split near half); recency = any activity this year.
const COHORT_META: Record<
  string,
  { label: string; tone: "ok" | "accent" | "warn" | "mut"; blurb: string; rule: string; read: string }
> = {
  active_core: {
    label: "active core",
    tone: "ok",
    blurb: "high contribution AND shipping now",
    rule: "Contributor score at or above the register's 75th-percentile cut AND activity observed this year.",
    read: "The headline names to watch now — high career weight and still shipping. These feed the recent-developments lead.",
  },
  established: {
    label: "established",
    tone: "accent",
    blurb: "high contribution, quiet lately — veterans & founders; surface on a MOVE",
    rule: "Score at or above the register's 75th-percentile cut BUT no activity observed this year (or undated).",
    read: "Veterans and founders. Low ongoing signal, so they matter most when they MOVE — leaving or founding a lab is the event that surfaces them.",
  },
  rising: {
    label: "rising",
    tone: "warn",
    blurb: "low career score, active NOW — the layer-below",
    rule: "Score below the register's 75th-percentile cut BUT activity observed this year.",
    read: "The layer-below doing current work — emerging names the career score hasn't caught up to yet. This is the gap the system is built to surface.",
  },
  dormant: {
    label: "dormant",
    tone: "mut",
    blurb: "no recent observed output",
    rule: "Score below the register's 75th-percentile cut AND no activity observed this year (or undated).",
    read: "The long tail — kept in the register for completeness, but not enriched or surfaced.",
  },
};

export function RegisterScoring({ data, moves }: { data: RankedData; moves?: MovesData }) {
  const [q, setQ] = useState("");
  const [cohort, setCohort] = useState<string | null>(null);
  const [sel, setSel] = useState<RankedPerson | null>(null);
  const maxScore = data.people[0]?.score || 1; // people are pre-sorted; guard all-zero/empty

  // normalized person -> their move (verified beats rumor if both exist), so a
  // ranked row can flag a contested/confirmed departure the lab chip doesn't show.
  const moveByPerson = useMemo(() => {
    const m: Record<string, MoveItem> = {};
    for (const mv of moves?.moves ?? []) {
      const k = normName(mv.person);
      if (!m[k] || (m[k].status === "rumor" && mv.status === "verified")) m[k] = mv;
    }
    return m;
  }, [moves]);

  useEffect(() => {
    if (!sel) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSel(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sel]);

  // When a cohort is selected, list its real members (from the full-register
  // samples), NOT the top-N `people` (which is nearly all `established`, so
  // filtering it would show 0 rising/dormant). Search narrows whichever list.
  const filtered = useMemo(() => {
    const needle = q.toLowerCase();
    const base = cohort ? (data.cohorts?.samples?.[cohort] ?? []) : data.people;
    return q
      ? base.filter((p) => `${p.name} ${labText(p.lab)}`.toLowerCase().includes(needle))
      : base;
  }, [q, cohort, data.people, data.cohorts]);

  return (
    <>
      <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
        <header className="mb-6">
          <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
            Register · contributor scoring
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">Who matters at the frontier labs</h1>
          <p className="mt-1.5 max-w-2xl text-sm text-muted">
            A cheap, deterministic, <em>explainable</em> rank over free signals — no paid data, no LLM calls.
            Each score carries its per-signal breakdown, and the model choices below were settled by measuring
            gold role-separation, not by assertion.
          </p>
        </header>

        {/* KPIs */}
        <div className="mb-7 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Kpi label="Role-sep AUC" value={data.headline_auc.toFixed(2)} hint={`leads ${data.n_lead} vs layer-below ${data.n_low} (gold)`} />
          <Kpi label="People scored" value={data.n_people.toLocaleString()} hint="8 labs, free signals" />
          <Kpi label="Transform" value={data.default_transform} hint="adopted (ties linear here)" />
          <Kpi label="Position model" value="U (senior)" hint={data.default_position_model} />
        </div>

        {/* cohorts: contribution x recency — the vintage axis */}
        {data.cohorts && (
          <div className="mb-7">
            <div className="mb-2 flex items-baseline gap-3">
              <h2 className="text-[15px] font-semibold text-ink">
                Cohorts — contribution × recency
              </h2>
              <span className="font-mono text-[11px] text-faint">
                a roster nobody leaves: veterans and active-now people coexist; slice by cohort
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
              {(["active_core", "established", "rising", "dormant"] as const).map((c) => {
                const meta = COHORT_META[c];
                const n = data.cohorts.counts[c] ?? 0;
                const active = cohort === c;
                return (
                  <button key={c} onClick={() => setCohort(active ? null : c)} className="text-left">
                    <Card
                      className={`p-3 transition-colors ${active ? "border-accent" : "hover:border-accent/40"}`}
                    >
                      <div className="flex items-center gap-2">
                        <Badge tone={meta.tone}>{meta.label}</Badge>
                        <span className="ml-auto tnum font-mono text-[15px] font-semibold text-ink">
                          {n.toLocaleString()}
                        </span>
                      </div>
                      <div className="mt-1 text-[10.5px] leading-tight text-faint">{meta.blurb}</div>
                    </Card>
                  </button>
                );
              })}
            </div>
            {/* On click: the selected cohort's EXACT rule + how to read it.
                Otherwise: how all four are decided (the 2×2 + thresholds). */}
            {cohort && COHORT_META[cohort] ? (
              <div className="mt-2 rounded-lg border border-accent/40 bg-accentsoft/30 p-3 text-[12.5px]">
                <div className="flex items-center gap-2">
                  <Badge tone={COHORT_META[cohort].tone}>{COHORT_META[cohort].label}</Badge>
                  <span className="font-mono text-[10.5px] tracking-wider text-faint uppercase">
                    how this cohort is decided
                  </span>
                </div>
                <p className="mt-1.5 text-inksoft">
                  <b>Rule.</b> {COHORT_META[cohort].rule}
                </p>
                <p className="mt-1 text-muted">
                  <b className="text-inksoft">How to read it.</b> {COHORT_META[cohort].read}
                </p>
              </div>
            ) : (
              <div className="mt-2 rounded-lg border border-hair bg-panel2/50 p-3 text-[12.5px] leading-relaxed text-muted">
                <p>
                  <b className="text-inksoft">How these are decided.</b> Every person sits in a 2×2 of
                  two axes. <b className="text-inksoft">Contribution</b> — their career contributor
                  score vs a high/low cut set at the register&rsquo;s 75th-percentile score (many
                  contributors share similar scores, so the split lands near half in practice).{" "}
                  <b className="text-inksoft">Recency</b> — whether we observed any activity from them
                  in {data.cohorts.as_of_year}. High+active = active core, high+quiet = established,
                  low+active = rising, low+quiet = dormant.{" "}
                  <span className="text-faint">Click a cohort for its exact rule.</span>
                </p>
                <p className="mt-1.5">
                  Vintage coverage: {data.cohorts.latest_year_coverage.dated.toLocaleString()} of{" "}
                  {data.cohorts.latest_year_coverage.total.toLocaleString()} people carry an observed
                  latest-activity year. The undated count as &ldquo;quiet&rdquo; by <em>absence</em>,
                  not evidence — so they land in established / dormant, never active-core / rising (we
                  don&rsquo;t claim activity we didn&rsquo;t see).
                </p>
              </div>
            )}
          </div>
        )}

        {/* how it's scored: weights + sweeps */}
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-[15px] font-semibold text-ink">How it&rsquo;s scored — measured, not asserted</h2>
        </div>
        <div className="mb-4 grid gap-3 lg:grid-cols-2">
          <SweepPanel
            title="Value transform"
            subtitle="signals are heavy-tailed — which shaping separates leads best?"
            rows={data.transform_sweep}
            chosen={data.default_transform}
          />
          <SweepPanel
            title="Author-position model"
            subtitle="binary first/last, or a graded U? (front-only proves the senior end matters)"
            rows={data.position_sweep}
            chosen={data.default_position_model}
          />
        </div>
        <Card className="mb-8 px-4 py-3">
          <div className="mb-2 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
            Signal weights
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
            {SIGNAL_ORDER.map((k) => (
              <span key={k} className="inline-flex items-center gap-1.5 text-[12.5px]">
                <span className="h-2.5 w-2.5 rounded-sm" style={{ background: SIGNAL_META[k].color }} />
                <span className="text-inksoft">{SIGNAL_META[k].label}</span>
                <span className="tnum font-mono text-muted">{(data.weights[k] ?? 0).toFixed(2)}</span>
              </span>
            ))}
          </div>
        </Card>

        {/* ranked people */}
        <div className="mb-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-[15px] font-semibold text-ink">
            {cohort ? (
              <>
                {COHORT_META[cohort]?.label ?? cohort} cohort{" "}
                <span className="font-mono text-[12px] text-faint">
                  top {filtered.length} of {data.cohorts?.counts[cohort] ?? 0}
                </span>
              </>
            ) : (
              <>
                Ranked register{" "}
                <span className="font-mono text-[12px] text-faint">top {data.people.length}</span>
              </>
            )}
          </h2>
          <Legend />
        </div>
        <div className="mb-4 relative">
          <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-faint" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search people or labs…"
            className="w-full rounded-lg border border-hair bg-panel2 py-2 pr-3 pl-9 text-sm text-ink placeholder:text-faint"
          />
        </div>

        <div className="space-y-2">
          {filtered.map((p, idx) => (
            <motion.button
              key={`${p.name}-${p.rank}`}
              initial={{ opacity: 0, y: 5 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2, delay: Math.min(idx * 0.012, 0.25) }}
              onClick={() => setSel(p)}
              className="w-full text-left"
            >
              <Card className="p-3 transition-colors hover:border-accent/50">
                <div className="flex items-center gap-3">
                  <div className="tnum w-7 shrink-0 text-center font-mono text-[13px] text-faint">{p.rank}</div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-semibold text-ink capitalize">{p.name}</span>
                      {p.lab && <Badge tone="mut">{p.lab}</Badge>}
                      <MoveFlag mv={moveByPerson[normName(p.name)]} lab={p.lab} />
                      {p.cohort && COHORT_META[p.cohort] && (
                        <Badge tone={COHORT_META[p.cohort].tone}>
                          {COHORT_META[p.cohort].label}
                          {p.latest_year ? ` · ${p.latest_year}` : ""}
                        </Badge>
                      )}
                      {p.rank === 1 && (
                        <Trophy className="h-3.5 w-3.5 text-warn" aria-label="top-ranked" />
                      )}
                    </div>
                    <div className="mt-1.5">
                      <BreakdownBar breakdown={p.breakdown} max={maxScore} />
                    </div>
                  </div>
                  <div className="tnum w-12 shrink-0 text-right font-mono text-[15px] font-semibold text-ink">
                    {p.score.toFixed(2)}
                  </div>
                </div>
              </Card>
            </motion.button>
          ))}
          {!filtered.length && (
            <div className="rounded-lg border border-dashed border-hair py-10 text-center text-sm text-faint">
              {q
                ? `No matches for “${q}”${cohort ? ` in the ${cohort} cohort` : ""}.`
                : `No people in the ${cohort} cohort sample.`}
            </div>
          )}
        </div>

        <Card className="mt-10 p-4">
          <div className="font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
            Scope &amp; source coverage
          </div>
          <p className="mt-2 text-[13px] text-muted">
            <b className="text-inksoft">Closed-world by design</b> — a curated set of frontier labs; the register
            surfaces new <em>people</em> within them, not new <em>organizations</em>. Open-world surfacing
            (attention / co-author graph / trending GitHub orgs → candidate nominations) is a documented extension,
            deliberately deferred.
          </p>
          <div className="mt-3 grid gap-1.5 text-[12.5px] text-inksoft sm:grid-cols-2">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> Papers — OpenAlex + landmark reports
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> GitHub — org members + repo ownership
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> HN / HuggingFace — attention
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> Lab blogs — ingested (feeds signals)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> X — ingested (org + people posts → moves)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ background: "var(--ok)" }} /> Conferences / podcasts — ingested
            </span>
          </div>
          <p className="mt-2.5 text-[11.5px] text-faint">
            X drives the fresh lab-to-lab / founder-exit moves that publication data
            (papers, affiliations) structurally can&rsquo;t see in time — see the People-moves view.
          </p>
        </Card>

        <div className="mt-6 border-t border-hair pt-4 font-mono text-[11px] text-faint">
          Snapshot {data.generated_at} · {data.n_people.toLocaleString()} people scored · AUC on{" "}
          {data.n_lead}×{data.n_low} = {data.n_lead * data.n_low} gold pairs (carries noise; trust the model
          ordering) · free signals only, no PDL/LLM
        </div>
      </main>

      {/* drilldown drawer */}
      <AnimatePresence>
        {sel && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setSel(null)}
              className="fixed inset-0 z-40 bg-black/30"
            />
            <motion.aside
              initial={{ x: "100%" }}
              animate={{ x: 0 }}
              exit={{ x: "100%" }}
              transition={{ type: "spring", damping: 30, stiffness: 300 }}
              className="fixed top-0 right-0 z-50 flex h-full w-full max-w-md flex-col overflow-y-auto border-l border-hair bg-panel2 p-6 shadow-2xl"
            >
              <div className="mb-4 flex items-start justify-between gap-3">
                <div>
                  <div className="text-lg font-semibold text-ink capitalize">{sel.name}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    <Badge tone="accent">#{sel.rank}</Badge>
                    {sel.lab && <Badge tone="mut">{sel.lab}</Badge>}
                    <span className="tnum font-mono text-sm text-muted">score {sel.score.toFixed(3)}</span>
                  </div>
                </div>
                <button onClick={() => setSel(null)} className="rounded-md p-1 text-faint hover:bg-hair/50">
                  <X className="h-5 w-5" />
                </button>
              </div>

              <div className="mb-4">
                <BreakdownBar breakdown={sel.breakdown} max={maxScore} />
              </div>

              <div className="mb-1 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
                Signal breakdown
              </div>
              <div className="space-y-2.5">
                {SIGNAL_ORDER.map((k) => {
                  const v = sel.breakdown[k] ?? 0;
                  return (
                    <div key={k} className="text-sm">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-inksoft">
                          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: SIGNAL_META[k].color }} />
                          {SIGNAL_META[k].label}
                        </span>
                        <span className="tnum font-mono text-muted">
                          {v.toFixed(3)} <span className="text-faint">/ {(data.weights[k] ?? 0).toFixed(2)}</span>
                        </span>
                      </div>
                      <div className="mt-0.5 pl-4 text-[11.5px] text-faint">{SIGNAL_META[k].blurb}</div>
                    </div>
                  );
                })}
              </div>

              <div className="mt-5">
                <div className="mb-1 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
                  Discovered via
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {sel.sources.length ? (
                    sel.sources.map((s) => <Badge key={s} tone="mut">{s}</Badge>)
                  ) : (
                    <span className="text-sm text-faint">—</span>
                  )}
                </div>
              </div>
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
