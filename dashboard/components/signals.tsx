"use client";

import { useMemo, useState } from "react";
import { Activity, TrendingDown, TrendingUp } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { CompaniesProvider, TickerBadge } from "./companies";
import { FeedsReport } from "./feeds-report";
import { cn } from "@/lib/cn";
import { MOVER_NOISE_FLOOR } from "@/lib/constants";
import type { ViewKey } from "./shell";
import type { InsightItem, Mover, SignalsData } from "@/lib/types";

// plain-English reading of the value-chain direction (the demand-side effect on
// the layer where value accrues) — mirrors delivery/render.py._DIRECTION_GLOSS.
const DIRECTION_GLOSS: Record<string, string> = {
  amplifies: "demand tailwind",
  substitutes: "deflationary (does more with less)",
  shifts: "reallocates value",
};

const TIER_TONE: Record<string, "ok" | "accent" | "mut"> = {
  system_card: "ok",
  model_card: "ok",
  x_org: "accent",
  x_person: "mut",
  newsroom: "mut",
};

function InsightCard({ i, showTickers = false }: { i: InsightItem; showTickers?: boolean }) {
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="accent">{i.lab_name}</Badge>
        <span className="font-mono text-[10.5px] text-faint uppercase">{i.kind}</span>
        {i.event_date && <span className="font-mono text-[11px] text-faint">{i.event_date}</span>}
        <span className="ml-auto tnum font-mono text-[12px] text-muted">
          score {i.score.toFixed(2)}
        </span>
      </div>
      <p className="mt-2 text-[13.5px] text-inksoft">{i.summary}</p>
      {i.quote && (
        <blockquote className="mt-2 border-l-2 border-hair pl-3 text-[12.5px] text-muted italic">
          {i.quote}
        </blockquote>
      )}
      <div className="mt-2.5 flex items-center gap-2">
        <Badge tone={TIER_TONE[i.source_tier] ?? "mut"}>{i.source_tier}</Badge>
        {i.corroboration > 1 && (
          <span className="font-mono text-[11px] text-faint">{i.corroboration} sources</span>
        )}
        {i.source_url && (
          <span className="ml-auto text-[12px]">
            <SourceLink href={i.source_url}>source</SourceLink>
          </span>
        )}
      </div>
      <ValueChainLine i={i} showTickers={showTickers} />
    </Card>
  );
}

export function ValueChainLine({ i, showTickers }: { i: InsightItem; showTickers: boolean }) {
  const vc = i.value_chain;
  if (vc && (vc.midlarge.length || vc.near.length)) {
    const near = vc.near.filter((t) => !vc.midlarge.includes(t));
    return (
      <div className="mt-2 rounded-md border border-hair bg-panel2/50 px-2.5 py-2">
        {/* the value chain IN WORDS — for an investor this is the point, not the model */}
        {vc.thesis && (
          <p className="mb-1.5 text-[12px] leading-relaxed text-muted">
            <span className="font-semibold text-inksoft">Investment read.</span> {vc.thesis}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-mono text-[10px] text-faint uppercase">beneficiary →</span>
          {vc.midlarge.length ? (
            vc.midlarge.map((t) => <TickerBadge key={t} ticker={t} tone="ok" />)
          ) : (
            <span className="text-[11px] text-faint">no mid-cap name</span>
          )}
          <span className="ml-auto font-mono text-[10px] text-faint">
            {vc.family_name.split(" (")[0]} · {vc.confidence}
          </span>
        </div>
        <div className="mt-1 font-mono text-[10.5px] text-faint">
          value accrues to {vc.accrues} · {DIRECTION_GLOSS[vc.direction] ?? vc.direction}
          {near.length > 0 && (
            <span className="ml-1 inline-flex flex-wrap items-center gap-1">
              · large-cap:
              {near.map((t) => (
                <TickerBadge key={t} ticker={t} tone="mut" />
              ))}
            </span>
          )}
        </div>
        {/* the LINK: why THIS development maps onto that family — the step between
            the summary and the tickers, otherwise it looks like magic. */}
        {vc.rationale && (
          <details className="mt-1.5">
            <summary className="cursor-pointer text-[11px] font-medium text-accent">
              Why these names? — how this development maps to {vc.family_name.split(" (")[0]}
            </summary>
            <p className="mt-1 text-[11.5px] leading-relaxed text-muted">{vc.rationale}</p>
          </details>
        )}
      </div>
    );
  }
  if (vc) {
    return (
      <div className="mt-2 text-[11px] text-faint italic">
        Value chain: no distinct read — product/packaging, not a compute shift.
      </div>
    );
  }
  if (showTickers && (i.tickers ?? []).length > 0) {
    return (
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <span className="font-mono text-[10px] text-faint uppercase">
          lab proxies · direction unassessed
        </span>
        {i.tickers.map((t) => (
          <TickerBadge key={t} ticker={t} tone="mut" />
        ))}
      </div>
    );
  }
  return null;
}

function MoverRow({ m }: { m: Mover }) {
  const up = m.direction === "rising";
  const flat = m.direction === "flat";
  return (
    <Card className="p-3">
      <div className="flex items-center gap-3">
        <div
          className={cn(
            "flex h-7 w-7 shrink-0 items-center justify-center rounded-md",
            up ? "bg-okbg text-ok" : flat ? "bg-hair/60 text-muted" : "bg-critbg text-crit",
          )}
        >
          {up ? <TrendingUp className="h-4 w-4" /> : <TrendingDown className="h-4 w-4" />}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <span className="truncate font-mono text-[13px] text-ink">{m.canonical_key}</span>
            <Badge tone="mut">{m.lab_name}</Badge>
          </div>
          <div className="mt-0.5 text-[12px] text-muted">{m.thesis}</div>
        </div>
        <div className="shrink-0 text-right">
          <div className="tnum font-mono text-[13px] font-semibold text-ink">
            {(m.adoption_pct * 100).toFixed(0)}%
          </div>
          <div
            className={cn(
              "tnum font-mono text-[11px]",
              up ? "text-ok" : flat ? "text-faint" : "text-crit",
            )}
          >
            {m.momentum >= 0 ? "+" : ""}
            {m.momentum.toFixed(2)}
          </div>
        </div>
      </div>
      {m.tickers.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {m.tickers.map((t) => (
            <Badge key={t} tone="accent">{t}</Badge>
          ))}
        </div>
      )}
    </Card>
  );
}

function LeadTab({ data }: { data: SignalsData }) {
  const [persona, setPersona] = useState<"investment" | "ai_team">("investment");
  const lead = data.lead?.[persona] ?? [];
  // ticker line printed once per lab (mirrors the report)
  const seen = new Set<string>();
  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <div className="mb-3 flex items-center gap-3">
          <div className="inline-flex rounded-lg border border-hair p-0.5">
            {(["investment", "ai_team"] as const).map((p) => (
              <button
                key={p}
                onClick={() => setPersona(p)}
                className={cn(
                  "rounded-md px-3 py-1 text-[12.5px] font-medium",
                  persona === p ? "bg-accentsoft text-accent" : "text-muted hover:text-ink",
                )}
              >
                {p === "investment" ? "Investment" : "AI team"}
              </button>
            ))}
          </div>
          <span className="font-mono text-[11px] text-faint">
            {lead.length} shown of {data.lead_pool_size} quality-gated (dated · in-window · above
            floor) — identical to the report lead
          </span>
        </div>
        <div className="space-y-3">
          {lead.map((i, idx) => {
            const first = !seen.has(i.lab_key);
            seen.add(i.lab_key);
            return (
              <InsightCard
                key={`${i.lab_key}-${idx}`}
                i={i}
                showTickers={persona === "investment" && first}
              />
            );
          })}
        </div>
      </div>
      <div>
        <h3 className="mb-2 text-[13px] font-semibold text-ink">
          Materially recent people ({data.material_people?.length ?? 0})
        </h3>
        <p className="mb-2.5 text-[11.5px] text-muted">
          Register people with fresh grounded insights attributed to them (since{" "}
          {data.material_since}) — the deep-dive shortlist. Name-matching caveat: namesakes can
          collide until entity verification runs.
        </p>
        <div className="space-y-1.5">
          {(data.material_people ?? []).slice(0, 15).map((m) => (
            <Card key={`${m.name}-${m.lab}`} className="px-3 py-2">
              <div className="flex items-center gap-2">
                <span className="truncate text-[12.5px] font-medium text-ink">{m.name}</span>
                {m.lab && <Badge tone="mut">{m.lab}</Badge>}
                <span className="ml-auto tnum font-mono text-[11px] text-muted">
                  ×{m.n_insights} · {m.top_score.toFixed(2)}
                </span>
              </div>
              <div className="mt-0.5 truncate text-[11px] text-faint">{m.evidence}</div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}

export function Signals({ data, nav }: { data: SignalsData; nav: (v: ViewKey) => void }) {
  const [tab, setTab] = useState<"lead" | "insights" | "adoption">("lead");
  const insights = useMemo(
    () => [...data.insights].sort((a, b) => b.score - a.score),
    [data.insights],
  );
  // surface the ones that actually moved (past the shared noise floor), top by magnitude.
  const movers = useMemo(() => {
    const moved = data.movers.filter((m) => Math.abs(m.momentum) >= MOVER_NOISE_FLOOR);
    const rising = moved.filter((m) => m.momentum > 0).sort((a, b) => b.momentum - a.momentum);
    const falling = moved.filter((m) => m.momentum < 0).sort((a, b) => a.momentum - b.momentum);
    return { rising: rising.slice(0, 12), falling: falling.slice(0, 12), moved: moved.length };
  }, [data.movers]);

  return (
    <CompaniesProvider companies={data.companies}>
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <FeedsReport nav={nav} from="labs' channels & usage" />
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          Signals · what&rsquo;s happening
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Lab signals &amp; model adoption
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          These are <b className="text-inksoft">input feeds, not a final report</b> — two of the
          sources the persona reports (part 7) are built from. Both get scored, filtered, and turned
          into a ticker read for the investment team and an adopt/investigate note for the AI team.
        </p>
      </header>

      <div className="mb-5 inline-flex rounded-lg border border-hair p-0.5">
        {(["lead", "insights", "adoption"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={cn(
              "rounded-md px-3.5 py-1.5 text-sm font-medium capitalize",
              tab === t ? "bg-accentsoft text-accent" : "text-muted hover:text-ink",
            )}
          >
            {t === "lead"
              ? "Report lead — last 90 days"
              : t === "insights"
                ? `Gated pool (${insights.length})`
                : `Adoption (${movers.moved})`}
          </button>
        ))}
      </div>

      <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-hair bg-panel2 px-3.5 py-3">
        {tab === "lead" ? (
          <>
            <Activity className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <p className="max-w-3xl text-[12.5px] leading-relaxed text-muted">
              <b className="text-inksoft">Exactly what opens the persona reports</b> — the same
              selection rule (persona kind-priority + score, per-kind and per-lab diversity caps)
              over the quality-gated pool (dated, in-window, above the score floor). Toggle the
              persona to see how the lead differs; the side panel lists the people those fresh
              insights attribute to — the deep-dive shortlist.
            </p>
          </>
        ) : tab === "insights" ? (
          <>
            <Activity className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <p className="max-w-3xl text-[12.5px] leading-relaxed text-muted">
              <b className="text-inksoft">What each lab shipped or announced</b>, taken from its own
              channels (blog, org X, model/system cards). The brief&rsquo;s point: much of the
              highest-value signal is published by the <em>lab</em>, not a person — so this is how
              the system catches releases and official announcements. In the report it becomes a
              read on that lab&rsquo;s trajectory → <b className="text-inksoft">tickers</b>{" "}
              (investment) and an <b className="text-inksoft">adopt/investigate</b> note (AI team).
              Ranked by engagement · recency · source authority · corroboration; every claim carries
              its verbatim source.
            </p>
          </>
        ) : (
          <>
            <TrendingUp className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <p className="max-w-3xl text-[12.5px] leading-relaxed text-muted">
              <b className="text-inksoft">Which models are actually being used, and which way demand
              is moving</b> — real OpenRouter usage rank + momentum, including the closed models
              (GPT / Claude / Gemini / Grok) that have no download count. It separates real traction
              from hype. In the investment report, a lab&rsquo;s model{" "}
              <b className="text-inksoft">rising</b> is a demand tailwind for its tickers;{" "}
              <b className="text-inksoft">falling</b> is a “watch for softening.”
            </p>
          </>
        )}
      </div>

      {tab === "lead" ? (
        <LeadTab data={data} />
      ) : tab === "insights" ? (
        <div className="grid gap-3 lg:grid-cols-2">
          {insights.map((i, idx) => (
            <InsightCard key={`${i.lab_key}-${idx}`} i={i} />
          ))}
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          <div>
            <div className="mb-2 flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-ok" />
              <h2 className="text-[14px] font-semibold text-ink">Rising</h2>
            </div>
            <div className="space-y-2">
              {movers.rising.map((m) => (
                <MoverRow key={m.canonical_key} m={m} />
              ))}
            </div>
          </div>
          <div>
            <div className="mb-2 flex items-center gap-2">
              <TrendingDown className="h-4 w-4 text-crit" />
              <h2 className="text-[14px] font-semibold text-ink">Falling</h2>
            </div>
            <div className="space-y-2">
              {movers.falling.map((m) => (
                <MoverRow key={m.canonical_key} m={m} />
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · channel {data.channel}
        {tab === "adoption" && data.movers_as_of ? ` · adoption as-of ${data.movers_as_of}` : ""} ·
        adoption shows models past the |Δ| ≥ 0.15 noise floor (top by magnitude)
      </div>
    </main>
    </CompaniesProvider>
  );
}
