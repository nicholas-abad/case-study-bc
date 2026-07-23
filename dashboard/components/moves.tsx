"use client";

import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { FeedsReport } from "./feeds-report";
import type { ViewKey } from "./shell";
import type { MoveItem, MovesData } from "@/lib/types";

const RUMOR_DEFAULT = 6; // shown before "show all"

function title(s: string) {
  return s.replace(/\b\w/g, (c) => c.toUpperCase());
}

function MoveCard({ m }: { m: MoveItem }) {
  const from = m.from_name || m.from_org;
  const to = m.to_name || m.to_org;
  const rumor = m.status === "rumor";
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-ink capitalize">{title(m.person)}</span>
        <Badge tone={rumor ? "warn" : "ok"}>{rumor ? "rumor" : "verified"}</Badge>
        {m.when && <span className="font-mono text-[11px] text-faint">{m.when}</span>}
        {m.n_sources > 1 && (
          <span className="font-mono text-[11px] text-faint">{m.n_sources} sources</span>
        )}
        {m.attention > 0 && (
          <span className="font-mono text-[11px] text-faint">attention {m.attention}</span>
        )}
        {rumor && (m.subject_score ?? 0) > 0 && (
          <span
            className="font-mono text-[11px] text-faint"
            title="the subject's contributor score — the who-matters weight in rumor ranking"
          >
            contributor {m.subject_score!.toFixed(2)}
          </span>
        )}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-inksoft">
        {from ? <span className="capitalize">{title(from)}</span> : <span className="text-faint">—</span>}
        <ArrowRight className="h-3.5 w-3.5 text-faint" />
        <span className="font-medium capitalize">{title(to)}</span>
      </div>
      {m.tickers.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {m.tickers.map((t) => (
            <Badge key={t} tone="accent">{t}</Badge>
          ))}
        </div>
      )}
      <p className="mt-2.5 text-[13px] text-muted">{m.note}</p>
      {(m.alt_destinations?.length ?? 0) > 0 && (
        <p className="mt-1 text-[12px] text-faint">
          also reported → {m.alt_destinations!.join(", ")} <span className="italic">(unconfirmed)</span>
        </p>
      )}
      {m.evidence_url && (
        <div className="mt-2 text-[12px]">
          <SourceLink href={m.evidence_url}>source</SourceLink>
        </div>
      )}
      {m.review && (
        <div className="mt-2 rounded-md border border-warn/40 bg-warnbg px-2.5 py-2 text-[12px] text-warn">
          <span className="font-semibold">⚠ Needs manual review.</span> {m.review}
        </div>
      )}
    </Card>
  );
}

export function Moves({ data, nav }: { data: MovesData; nav: (v: ViewKey) => void }) {
  const verified = data.moves.filter((m) => m.status === "verified");
  const rumor = data.moves.filter((m) => m.status === "rumor");
  const [showAllRumor, setShowAllRumor] = useState(false);
  const shownRumor = showAllRumor ? rumor : rumor.slice(0, RUMOR_DEFAULT);
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <FeedsReport nav={nav} from="the Register" />
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          People moves · citation-gated
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Who is moving between the labs
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          The flagship people signal — who left, where to, when. A claim is staged{" "}
          <b className="text-inksoft">unverified</b> and only becomes a fact through a public
          citation that fetches and names the person. Rumor-tier leads are labelled, never
          laundered into facts.
        </p>
      </header>

      <div className="mb-3 flex items-center gap-2">
        <h2 className="text-[15px] font-semibold text-ink">Verified</h2>
        <Badge tone="ok">{verified.length}</Badge>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {verified.map((m, i) => (
          <MoveCard key={`v-${m.person}-${i}`} m={m} />
        ))}
      </div>

      {rumor.length > 0 && (
        <>
          <div className="mt-8 mb-3 flex items-center gap-2">
            <h2 className="text-[15px] font-semibold text-ink">Unconfirmed — watch, not fact</h2>
            <Badge tone="warn">{rumor.length}</Badge>
            <span className="font-mono text-[11px] text-faint">ranked by materiality</span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {shownRumor.map((m, i) => (
              <MoveCard key={`r-${m.person}-${i}`} m={m} />
            ))}
          </div>
          {rumor.length > RUMOR_DEFAULT && (
            <button
              onClick={() => setShowAllRumor((v) => !v)}
              className="mt-3 rounded-lg border border-hair px-3.5 py-2 text-[13px] font-medium text-accent hover:bg-accentsoft"
            >
              {showAllRumor
                ? `Show fewer`
                : `Show all ${rumor.length} watch-list leads`}
            </button>
          )}
        </>
      )}

      <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · channel {data.channel} · {verified.length} verified,{" "}
        {rumor.length} rumor-tier · tickers are the destination lab&rsquo;s public proxies
      </div>
    </main>
  );
}
