"use client";

import { Card } from "./ui";
import { MOVER_NOISE_FLOOR } from "@/lib/constants";
import type { MovementsData, SignalsData } from "@/lib/types";

function Funnel({
  label,
  surfaced,
  total,
  note,
}: {
  label: string;
  surfaced: number;
  total: number;
  note: string;
}) {
  const pct = total ? Math.round((100 * surfaced) / total) : 0;
  return (
    <Card className="p-4">
      <div className="flex items-baseline justify-between">
        <h3 className="text-[14px] font-semibold text-ink">{label}</h3>
        <span className="tnum font-mono text-[12px] text-muted">
          <span className="font-semibold text-ink">{surfaced}</span> of {total} surfaced
        </span>
      </div>
      <div className="mt-2.5 flex h-3 w-full overflow-hidden rounded-full bg-critbg">
        <div
          className="h-full rounded-full bg-accent"
          style={{ width: `${pct}%` }}
          title={`${surfaced} surfaced`}
        />
      </div>
      <div className="mt-1.5 flex justify-between font-mono text-[10.5px] text-faint">
        <span className="text-accent">{pct}% kept</span>
        <span>{total - surfaced} suppressed as noise</span>
      </div>
      <p className="mt-2.5 text-[12.5px] text-muted">{note}</p>
    </Card>
  );
}

export function SignalNoise({
  movements,
  signals,
}: {
  movements: MovementsData;
  signals: SignalsData;
}) {
  const maxScore = (m: (typeof movements.movements)[number]) =>
    Math.max(0, ...Object.values(m.takes).map((t) => t?.score ?? 0));
  const totalMovements = movements.total_movements || movements.movements.length;
  const materialMovements = movements.movements.filter((m) => maxScore(m) >= 3).length;

  const totalMovers = signals.movers.length;
  const movedMovers = signals.movers.filter((m) => Math.abs(m.momentum) >= MOVER_NOISE_FLOOR).length;

  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          6 · Signal vs. noise
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Surface what matters, suppress the rest
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          Most of the firehose is noise. The rule is <b className="text-inksoft">filter, don&rsquo;t
          dump</b>: only the genuinely important, novel, and actionable reaches a report — and every
          drop is a defensible threshold, not a guess.
        </p>
      </header>

      <div className="mb-7 grid gap-3 md:grid-cols-3">
        <Funnel
          label="Research movements"
          surfaced={materialMovements}
          total={totalMovements}
          note="Kept only where a persona's materiality score is ≥ 3/5. Single papers are called “signals,” never “movements” — a movement is a multi-paper cluster."
        />
        <Funnel
          label="Model adoption"
          surfaced={movedMovers}
          total={totalMovers}
          note="Of all tracked models, only those past a |Δ momentum| ≥ 0.15 noise floor are shown — a model drifting a few ranks isn't a signal."
        />
        <Funnel
          label="Lab signals (insights)"
          surfaced={signals.insights.length}
          total={signals.insights.length}
          note="Near-duplicate developments are clustered (same-lab summary overlap) so one launch isn't counted five times; the representative carries the corroboration count."
        />
      </div>

      <h2 className="mb-3 text-[15px] font-semibold text-ink">How the filter decides</h2>
      <div className="grid max-w-4xl gap-3 md:grid-cols-2">
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Materiality, per persona</h3>
          <p className="text-[13px] text-muted">
            Each movement is scored 1–5 <em>separately</em> for the investment and AI-team readers —
            what&rsquo;s actionable for one may be noise for the other. Below 3, it&rsquo;s tracked
            but withheld from the report.
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Weighted insight score</h3>
          <p className="text-[13px] text-muted">
            Insights rank on engagement (vs the handle&rsquo;s own median) · recency · source
            authority (lab card &gt; org post &gt; personal) · corroboration, times the
            extractor&rsquo;s confidence. Transparent and deterministic — you can see why anything
            ranks where it does.
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Dedup by clustering</h3>
          <p className="text-[13px] text-muted">
            The same development surfacing across several sources collapses into one clustered item
            with a corroboration count — more sources raise confidence, they don&rsquo;t multiply the
            row count.
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Rumor is labelled, not laundered</h3>
          <p className="text-[13px] text-muted">
            Unverified move leads are shown as an explicit rumor tier that decays if never
            corroborated — surfaced as WATCH items, never promoted into facts without a citation.
          </p>
        </Card>
      </div>

      <div className="mt-8 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {movements.generated_at} · thresholds shown are the live gates, not illustrative
      </div>
    </main>
  );
}
