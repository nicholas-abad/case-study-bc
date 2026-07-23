"use client";

import { ShieldCheck, Scale, SlidersHorizontal } from "lucide-react";
import { Badge, Card } from "./ui";
import { cn } from "@/lib/cn";
import type { LaneConfusion, PanelProportion, ValidationData } from "@/lib/types";

function pct(x: number | null): string {
  return x === null ? "n/a" : `${Math.round(x * 100)}%`;
}

function ConfusionTiles({ c }: { c: LaneConfusion }) {
  const tiles = [
    { label: "surfaced material", v: c.tp, tone: "text-ok" },
    { label: "leaked noise", v: c.fp, tone: c.fp > 0 ? "text-crit" : "text-faint" },
    { label: "missed material", v: c.fn, tone: c.fn > 0 ? "text-crit" : "text-faint" },
    { label: "rejected noise", v: c.tn, tone: "text-ok" },
  ];
  return (
    <div className="grid grid-cols-4 gap-2">
      {tiles.map((t) => (
        <div key={t.label} className="rounded-lg border border-hair bg-panel2 px-2.5 py-2 text-center">
          <div className={cn("tnum font-mono text-lg font-semibold", t.tone)}>{t.v}</div>
          <div className="mt-0.5 text-[10px] leading-tight text-faint">{t.label}</div>
        </div>
      ))}
    </div>
  );
}

function LaneCard({ title, c, note }: { title: string; c: LaneConfusion; note?: string }) {
  return (
    <Card className="p-4">
      <div className="flex items-center gap-2">
        <h3 className="text-[13.5px] font-semibold text-ink">{title}</h3>
        <span className="ml-auto font-mono text-[11px] text-faint">n={c.n}</span>
      </div>
      <div className="mt-2.5 flex gap-4">
        <div>
          <div className="tnum font-mono text-xl font-bold text-ink">{pct(c.precision)}</div>
          <div className="text-[10.5px] text-faint">precision</div>
        </div>
        <div>
          <div className="tnum font-mono text-xl font-bold text-ink">{pct(c.recall)}</div>
          <div className="text-[10.5px] text-faint">recall</div>
        </div>
        <div>
          <div className="tnum font-mono text-xl font-bold text-ink">{pct(c.noise_rejection)}</div>
          <div className="text-[10.5px] text-faint">noise rejection</div>
        </div>
      </div>
      <div className="mt-3">
        <ConfusionTiles c={c} />
      </div>
      {note && <p className="mt-2.5 text-[11.5px] text-muted">{note}</p>}
    </Card>
  );
}

function AgreementBar({ label, p }: { label: string; p: PanelProportion }) {
  const v = p.p ?? 0;
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="text-[12.5px] text-inksoft">{label}</span>
        <span className="tnum font-mono text-[12px] text-ink">
          {pct(p.p)}{" "}
          <span className="text-faint">
            [{pct(p.lo)}–{pct(p.hi)}] · {p.k}/{p.n}
          </span>
        </span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-hair/60">
        <div className="h-full rounded-full bg-accent" style={{ width: `${v * 100}%` }} />
      </div>
    </div>
  );
}

export function Validation({ data }: { data: ValidationData }) {
  const m = data.materiality;
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          Validation · why trust what&rsquo;s flagged
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Measured, not asserted
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          Three independent checks, each against an answer key fixed <em>before</em> the system ran:
          the recent lead&rsquo;s signal-vs-noise vs a <b className="text-inksoft">frozen, human-verified gold</b>;
          a <b className="text-inksoft">blind cross-vendor panel</b> (+ a human) judging the contributor
          score; and a <b className="text-inksoft">robustness sweep</b> over the score&rsquo;s weights. Every
          number carries its honest caveat.
        </p>
      </header>

      {/* 1 — recent lead vs frozen gold */}
      <section className="mb-8">
        <div className="mb-3 flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-accent" />
          <h2 className="text-[15px] font-semibold text-ink">
            Recent-lead signal vs. noise — scored against the frozen gold
          </h2>
          {m.frozen_at && <Badge tone="ok">frozen {m.frozen_at}</Badge>}
        </div>
        <div className="grid gap-3 lg:grid-cols-2">
          <LaneCard title="Primary lanes (X + blogs) — the headline" c={m.primary} />
          <LaneCard
            title="Secondary lane (papers) — corroboration, scored separately"
            c={m.secondary_papers}
            note="Tight gate by design: register-author AND community-vetted. Rejects all noise; accepts missing some material — never mixed into the primary number."
          />
          {Object.entries(m.primary_by_lane).map(([lane, c]) => (
            <LaneCard key={lane} title={`· ${lane} lane detail`} c={c} />
          ))}
        </div>
        <p className="mt-3 max-w-3xl text-[12px] text-muted">{m.caveat}</p>
      </section>

      {/* 2 — the blind panel */}
      <section className="mb-8">
        <div className="mb-3 flex items-center gap-2">
          <Scale className="h-4 w-4 text-accent" />
          <h2 className="text-[15px] font-semibold text-ink">
            The contributor score, judged blind (cross-vendor panel + human)
          </h2>
        </div>
        {data.panel ? (
          <Card className="max-w-2xl p-4">
            <div className="space-y-3.5">
              <AgreementBar label="Inter-model agreement (3 vendors concur)" p={data.panel.inter_model_agreement} />
              <AgreementBar label="Human ↔ jury-majority agreement" p={data.panel.human_jury_agreement} />
              <AgreementBar
                label={`Score ↔ jury concordance${data.panel.score_jury_concordance_p != null ? ` (perm-p ${data.panel.score_jury_concordance_p})` : ""}`}
                p={data.panel.score_jury_concordance}
              />
              <AgreementBar label="…within the layer-below (the mission)" p={data.panel.layer_below_concordance} />
            </div>
            <p className="mt-3.5 text-[12px] text-muted">{data.panel.caveat}</p>
          </Card>
        ) : (
          <p className="text-sm text-faint">Panel tables empty — run the scoring-validation panel first.</p>
        )}
      </section>

      {/* 3 — weights robustness */}
      <section>
        <div className="mb-3 flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-accent" />
          <h2 className="text-[15px] font-semibold text-ink">Are the weights arbitrary? (robustness sweep)</h2>
        </div>
        <Card className="max-w-2xl p-4">
          <p className="text-[13px] text-inksoft">{data.contributor_robustness.headline}</p>
          <p className="mt-2 font-mono text-[11px] text-faint">
            full write-up: {data.contributor_robustness.source}
          </p>
        </Card>
      </section>

      <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · all numbers computed by the same code paths as the CLI
        scorers — the UI displays, it never recomputes.
      </div>
    </main>
  );
}
