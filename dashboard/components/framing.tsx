"use client";

import { ArrowRight } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { cn } from "@/lib/cn";
import type { ViewKey } from "./shell";
import type { GoldData } from "@/lib/types";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mb-7">
      <h2 className="mb-2 text-[15px] font-semibold text-ink">{title}</h2>
      <div className="max-w-2xl space-y-2 text-[13.5px] leading-relaxed text-muted">{children}</div>
    </section>
  );
}

function FNode({
  label,
  view,
  nav,
  accent,
}: {
  label: string;
  view: ViewKey;
  nav: (v: ViewKey) => void;
  accent?: boolean;
}) {
  return (
    <button
      onClick={() => nav(view)}
      className={cn(
        "rounded-lg border px-2.5 py-1.5 text-[12px] whitespace-nowrap transition-colors hover:border-accent",
        accent
          ? "border-accent/40 bg-accentsoft font-medium text-accent"
          : "border-hair bg-panel2 text-inksoft",
      )}
    >
      {label}
    </button>
  );
}

const Arrow = () => <ArrowRight className="h-4 w-4 shrink-0 text-faint" />;
const MiniArrow = () => <ArrowRight className="h-3.5 w-3.5 shrink-0 text-faint/70" />;

function Track({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-12 shrink-0 text-right font-mono text-[9px] tracking-wider text-faint uppercase">
        {label}
      </span>
      {children}
    </div>
  );
}

function FlowMap({ nav }: { nav: (v: ViewKey) => void }) {
  return (
    <Card className="mb-7 overflow-x-auto p-5">
      <div className="mb-4 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
        How the parts connect — one map, two tracks, one deliverable
      </div>
      <div className="flex min-w-[860px] items-center gap-3">
        <FNode label="2 · Ingestion" view="ingestion" nav={nav} />
        <Arrow />
        <FNode label="3 · Register" view="register" nav={nav} accent />
        <Arrow />
        <div className="rounded-xl border border-dashed border-hair bg-panel/40 px-3 py-2.5">
          <div className="mb-2 font-mono text-[9px] tracking-wider text-faint uppercase">
            two parallel tracks
          </div>
          <div className="flex flex-col gap-2">
            <Track label="people">
              <FNode label="5 · Scoring" view="scoring" nav={nav} />
              <MiniArrow />
              <FNode label="4 · Moves" view="moves" nav={nav} />
            </Track>
            <Track label="models">
              <FNode label="4 · Lab signals" view="signals" nav={nav} />
              <MiniArrow />
              <FNode label="4 · Adoption" view="signals" nav={nav} />
            </Track>
          </div>
        </div>
        <Arrow />
        <FNode label="6 · Signal vs. noise" view="signalnoise" nav={nav} />
        <Arrow />
        <FNode label="7 · Reports" view="reports" nav={nav} accent />
      </div>
      <p className="mt-4 max-w-3xl text-[12.5px] leading-relaxed text-muted">
        Read it left to right. The <b className="text-inksoft">register</b> of labs &amp; people is
        the foundation; from it run <b className="text-inksoft">two parallel tracks</b> — one about{" "}
        <b className="text-inksoft">people</b> (rank them, detect their moves), one about{" "}
        <b className="text-inksoft">models</b> (what labs ship, how their models get used). The two
        only meet at the end, where the noise is filtered out and everything becomes the{" "}
        <b className="text-inksoft">two persona reports</b>. Every box is a screen below — click to
        jump there.
      </p>
    </Card>
  );
}

export function Framing({ data, nav }: { data: GoldData; nav: (v: ViewKey) => void }) {
  const labs = data.labs ?? [];
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          1 · Frame the problem
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Who &amp; what to track — and why
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          The foundation: everything downstream is only as good as who and what we choose to
          follow, and how we keep it current as people move.
        </p>
      </header>

      <FlowMap nav={nav} />

      <Section title="Which labs">
        <p>
          A curated set of <b className="text-inksoft">{labs.length} frontier labs</b> — the ones
          whose people and releases move markets. Each is tracked as a{" "}
          <b className="text-inksoft">first-class entity</b> via its own official channels, because
          a lot of the highest-value signal (releases, system cards, announcements) is published by
          the lab, not a named person.
        </p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {labs.map((l) => (
            <Card key={l.key} className="p-3">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-ink">{l.name}</span>
                <Badge tone={l.status === "private" ? "warn" : "mut"}>
                  {l.status === "private" ? "private" : "public parent"}
                </Badge>
              </div>
              <div className="mt-1.5 flex flex-wrap gap-2 text-[11.5px]">
                {l.channels?.blog && <SourceLink href={l.channels.blog}>blog</SourceLink>}
                {l.channels?.x && <SourceLink href={`https://x.com/${l.channels.x}`}>X</SourceLink>}
                {l.channels?.github && (
                  <SourceLink href={`https://github.com/${l.channels.github}`}>github</SourceLink>
                )}
              </div>
            </Card>
          ))}
        </div>
      </Section>

      <Section title="How we define “key”">
        <p>
          Founders and research leads are the obvious names — but the real signal is often{" "}
          <b className="text-inksoft">one layer down</b>: the ICs who actually did the work on a
          flagship paper. So the register deliberately includes the layer below the leads, and the
          scoring (part 5) is tuned to surface them rather than only the famous names.
        </p>
      </Section>

      <Section title="Two kinds of entity">
        <p>
          <b className="text-inksoft">Labs</b> — via research blog, org X, publication index, GitHub
          org, model/system cards, newsroom. <b className="text-inksoft">Individuals</b> — the leads
          and the layer below. Entity resolution links a person&rsquo;s arXiv name, GitHub, and X
          handle into one identity, while keeping same-named strangers apart — and distinguishes a
          personal post from an official lab post.
        </p>
      </Section>

      <Section title="Closed-world, kept current">
        <p>
          Scope is <b className="text-inksoft">closed-world by design</b>: the system finds new{" "}
          <em>people</em> inside the curated labs, not new <em>organizations</em> — a deliberate
          precision choice (open-world org surfacing has a far worse false-positive profile and no
          ground truth to score against). The list stays current through the moves lane (part 4):
          when someone leaves for a new lab or founds a company, that&rsquo;s detected and the
          register updates.
        </p>
      </Section>
    </main>
  );
}
