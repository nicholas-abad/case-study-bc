"use client";

import { useEffect, useState } from "react";
import { Check, Swords, X } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { FeedsReport } from "./feeds-report";
import { cn } from "@/lib/cn";
import type { ViewKey } from "./shell";
import type {
  Comparison,
  CorroborationCheck,
  ExposureCandidate,
  ExposureData,
  ExposureFamily,
} from "@/lib/types";

const FAMILY_LABEL: Record<string, string> = {
  moe_sparsity: "Mixture-of-experts & sparsity",
  test_time_compute: "Test-time compute",
};

const CORROBORATION_QUORUM = 2; // mirrors exposure/agent.py: >=2 cited pages must confirm

// Quorum, not all(): a candidate's citations "check out" when >= QUORUM of its
// cited pages both load and name the company — robust to one blocked IR/JS page.
function corroborated(checks: Record<string, CorroborationCheck> | undefined): boolean {
  const vals = checks ? Object.values(checks) : [];
  return vals.filter((v) => v.fetched && v.names_company).length >= CORROBORATION_QUORUM;
}

function CompareBlock({ cmp }: { cmp: Comparison }) {
  return (
    <div className="mt-3 rounded-lg border border-hair bg-panel/50 p-3">
      <div className="mb-2 flex items-center gap-1.5 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
        <Swords className="h-3.5 w-3.5" /> Compare agent · rivals + edge
      </div>
      {cmp.competitors.length > 0 && (
        <ul className="mb-2 space-y-1">
          {cmp.competitors.map((c, i) => (
            <li key={i} className="text-[12.5px] text-muted">
              <span className="font-medium text-inksoft">{c.name}</span>
              {c.ticker && <span className="font-mono text-faint"> ({c.ticker})</span>} — {c.competes_on}{" "}
              <SourceLink href={c.source_url}>·</SourceLink>
            </li>
          ))}
        </ul>
      )}
      {cmp.edge ? (
        <div className="text-[12.5px] text-inksoft">
          <span className="font-semibold text-ink">Edge:</span> {cmp.edge}{" "}
          {cmp.edge_source_url && <SourceLink href={cmp.edge_source_url}>·</SourceLink>}
        </div>
      ) : (
        <div className="text-[12.5px] text-muted italic">
          No clear edge found over its rivals (an honest negative).
        </div>
      )}
    </div>
  );
}

function CitationsModal({
  company,
  checks,
  onClose,
}: {
  company: string;
  checks: Record<string, CorroborationCheck>;
  onClose: () => void;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const entries = Object.entries(checks);
  const confirmed = entries.filter(([, v]) => v.fetched && v.names_company).length;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onClose}
    >
      <div
        className="max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-xl border border-hair bg-panel2 p-5 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-1 flex items-start justify-between gap-3">
          <h3 className="text-[15px] font-semibold text-ink">Citation check — {company}</h3>
          <button onClick={onClose} className="rounded-md p-1 text-faint hover:bg-hair/50">
            <X className="h-4 w-4" />
          </button>
        </div>
        <p className="mb-3.5 text-[12px] text-muted">
          Each cited source is re-fetched and checked out-of-band (no LLM). A candidate needs{" "}
          <b className="text-inksoft">≥2 sources that load AND name the company</b>. Here{" "}
          <b className="text-inksoft">{confirmed} of {entries.length}</b> confirm. A failure usually
          means the page blocked the fetch (IR/JS) or 404&rsquo;d — <em>not</em> that the claim is
          false; it means verify before promoting.
        </p>
        <div className="space-y-2">
          {entries.map(([url, v]) => {
            const conf = v.fetched && v.names_company;
            return (
              <div
                key={url}
                className={cn(
                  "rounded-lg border px-3 py-2",
                  conf ? "border-hair bg-panel/50" : "border-crit/40 bg-critbg/40",
                )}
              >
                <div className="flex items-center gap-2">
                  {conf ? (
                    <Check className="h-3.5 w-3.5 shrink-0 text-ok" />
                  ) : (
                    <X className="h-3.5 w-3.5 shrink-0 text-crit" />
                  )}
                  <SourceLink href={url}>
                    <span className="font-mono text-[11.5px] break-all">{url}</span>
                  </SourceLink>
                </div>
                <div className="mt-1 flex flex-wrap gap-1.5 pl-6">
                  <Badge tone={v.fetched ? "ok" : "crit"}>
                    {v.fetched ? "fetched" : "did not load"}
                  </Badge>
                  <Badge tone={v.names_company ? "ok" : "warn"}>
                    {v.names_company ? "names company" : "company not found"}
                  </Badge>
                  <Badge tone={v.quote_found ? "ok" : "mut"}>
                    {v.quote_found ? "quote on page" : "quote not matched"}
                  </Badge>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function CandidateCard({
  c,
  checks,
  cmp,
}: {
  c: ExposureCandidate;
  checks?: Record<string, CorroborationCheck>;
  cmp?: Comparison | null;
}) {
  const ok = corroborated(checks);
  const [showCites, setShowCites] = useState(false);
  const hasChecks = checks && Object.keys(checks).length > 0;
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-ink">{c.company}</span>
        <Badge tone="accent">{c.ticker}</Badge>
        <span className="font-mono text-[11px] text-faint">{c.exchange}</span>
        <span className="ml-auto tnum font-mono text-[13px] font-semibold text-ink">
          ${c.market_cap_usd_bn.toFixed(1)}bn
        </span>
      </div>
      <div className="mt-2 text-[13px] text-inksoft">
        <span className="font-medium">Segment:</span> {c.exposed_segment}{" "}
        <SourceLink href={c.segment_source_url}>·</SourceLink>
      </div>
      <p className="mt-1.5 text-[13px] text-muted">{c.thesis}</p>
      {c.quotes.length > 0 && (
        <blockquote className="mt-2 border-l-2 border-hair pl-3 text-[12px] text-muted italic">
          {c.quotes[0]}
        </blockquote>
      )}
      <div className="mt-2.5 flex flex-wrap items-center gap-2">
        {hasChecks ? (
          <button
            onClick={() => setShowCites(true)}
            className="rounded-full outline-offset-2 hover:opacity-80 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
            title="Show which sources confirmed"
          >
            <Badge tone={ok ? "ok" : "warn"}>
              {ok ? "citations verified" : "weak citations — review"} ⓘ
            </Badge>
          </button>
        ) : (
          <Badge tone={ok ? "ok" : "warn"}>
            {ok ? "citations verified" : "weak citations — review"}
          </Badge>
        )}
        <span className="font-mono text-[11px] text-faint">
          cap as of {c.cap_as_of} · <SourceLink href={c.cap_source_url}>cap source</SourceLink>
        </span>
      </div>
      {cmp && <CompareBlock cmp={cmp} />}
      {showCites && hasChecks && (
        <CitationsModal company={c.company} checks={checks} onClose={() => setShowCites(false)} />
      )}
    </Card>
  );
}

function FamilyPanel({ fam }: { fam: ExposureFamily }) {
  const hasCompare = Object.values(fam.comparisons).some(Boolean);
  return (
    <section className="mb-8">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h2 className="text-[15px] font-semibold text-ink">
          {FAMILY_LABEL[fam.family] ?? fam.family}
        </h2>
        <Badge tone="mut">{fam.candidates.length} candidates</Badge>
        {hasCompare && <Badge tone="accent">compare run</Badge>}
        {fam.run_at && (
          <span className="font-mono text-[11px] text-faint">discovered {fam.run_at.slice(0, 10)}</span>
        )}
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        {fam.candidates.map((c) => (
          <CandidateCard
            key={c.ticker}
            c={c}
            checks={fam.corroborations[c.ticker]}
            cmp={fam.comparisons[c.ticker]}
          />
        ))}
      </div>
    </section>
  );
}

export function Exposure({ data, nav }: { data: ExposureData; nav: (v: ViewKey) => void }) {
  const totalCands = data.families.reduce((n, f) => n + f.candidates.length, 0);
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <FeedsReport nav={nav} from="a surging technique" />
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          Exposure · evidence-driven discovery
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Companies the pipeline surfaced
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          From a heating-up technique&rsquo;s own evidence, a <b className="text-inksoft">blind agent</b>{" "}
          finds mid/large-growth companies ($2&ndash;100bn) exposed to it; citations are checked
          client-side; a <b className="text-inksoft">compare</b> pass maps rivals and the cited
          edge. These are <b className="text-inksoft">staged research leads</b> — a human promotes
          survivors into the ticker map, so no model ever writes a ticker into a delivered report.
        </p>
      </header>

      {data.families.map((f) => (
        <FamilyPanel key={f.family} fam={f} />
      ))}

      <div className="mt-4 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · {totalCands} candidates across {data.families.length}{" "}
        families · &ldquo;weak citations&rdquo; = the IR/SEC page blocked the client-side fetch, not
        that the claim is false — verify before promoting
      </div>
    </main>
  );
}
