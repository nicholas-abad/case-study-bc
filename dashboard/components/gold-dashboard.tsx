"use client";

import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import * as Tabs from "@radix-ui/react-tabs";
import {
  Building2, Users, ArrowLeftRight, FileText, Route, Moon, Sun, Search, X,
  ShieldCheck, Database, Newspaper, FolderKanban,
} from "lucide-react";
import { Badge, Card, Progress, SourceLink } from "./ui";
import { cn } from "@/lib/cn";
import { type GoldData, type Confidence, type Verified, isVerified } from "@/lib/types";

function vBadge(v?: Verified) {
  return isVerified(v) ? (
    <Badge tone="ok">verified{typeof v === "string" ? ` · ${v}` : ""}</Badge>
  ) : (
    <Badge tone="warn">needs review</Badge>
  );
}
function cBadge(c?: Confidence) {
  if (!c) return null;
  const tone = c === "high" ? "ok" : c === "med" ? "warn" : "crit";
  return <Badge tone={tone}>conf {c}</Badge>;
}

interface Item {
  id: string;
  title: React.ReactNode;
  subtitle: React.ReactNode;
  badges: React.ReactNode;
  body: React.ReactNode;
  detail: React.ReactNode;
  search: string;
  verified: boolean;
}

function labInfo(g: GoldData): Item[] {
  return g.labs.map((l) => {
    const ch = l.channels || {};
    const chLinks = (["blog", "x", "github"] as const)
      .filter((k) => ch[k])
      .map((k) => (
        <SourceLink key={k} href={ch[k]!}>
          {k}
        </SourceLink>
      ));
    const proxies = l.public_proxies || [];
    return {
      id: l.key,
      title: l.name,
      subtitle: (
        <span className="flex items-center gap-1.5">
          <Badge tone="mut">{l.status}</Badge>
          <span className="text-faint">{proxies.length ? `${proxies.length} proxy` : "no proxy"}</span>
        </span>
      ),
      badges: vBadge(l.manually_verified),
      body: (
        <div className="space-y-1.5 text-[13px]">
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-muted">channels: {chLinks}</div>
          {proxies.length ? (
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              {proxies.map((p) => (
                <span key={p.ticker} className="inline-flex items-center gap-1">
                  <b className="font-mono">{p.ticker}</b>
                  <Badge tone={p.strength === "med" ? "warn" : "ok"}>{p.strength}</Badge>
                </span>
              ))}
            </div>
          ) : (
            <div className="text-faint italic">routes via value chain (no public proxy)</div>
          )}
        </div>
      ),
      detail: (
        <div className="space-y-4 text-sm">
          <Field label="Channels">
            <div className="flex flex-col gap-1">{chLinks}</div>
          </Field>
          <Field label="Public proxies">
            {proxies.length ? (
              <div className="space-y-2">
                {proxies.map((p) => (
                  <div key={p.ticker} className="rounded-lg border border-hair p-2.5">
                    <div className="flex items-center gap-2">
                      <b className="font-mono">{p.ticker}</b>
                      <Badge tone={p.strength === "med" ? "warn" : "ok"}>{p.strength}</Badge>
                    </div>
                    <div className="mt-1 text-muted">{p.via}</div>
                    {p.source && (
                      <div className="mt-1">
                        <SourceLink href={p.source}>source</SourceLink>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <span className="text-faint">
                Deliberately empty — signal reads only through the value chain (semis / cloud) &
                competitive pressure.
              </span>
            )}
          </Field>
        </div>
      ),
      search: `${l.name} ${l.key} ${l.status} ${proxies.map((p) => p.ticker).join(" ")}`.toLowerCase(),
      verified: isVerified(l.manually_verified),
    };
  });
}

function rosterInfo(g: GoldData): Item[] {
  return g.rosters.map((r) => ({
    id: r.arxiv,
    title: <SourceLink href={`https://arxiv.org/abs/${r.arxiv}`}>arXiv:{r.arxiv}</SourceLink>,
    subtitle: <Badge tone="mut">{r.lab}</Badge>,
    badges: vBadge(r.manually_verified),
    body: <div className="text-[13px] text-muted">check: id maps to the named report; full author list fetchable</div>,
    detail: (
      <div className="space-y-3 text-sm">
        <Field label="Report">
          <SourceLink href={`https://arxiv.org/abs/${r.arxiv}`}>arXiv:{r.arxiv}</SourceLink>
        </Field>
        <Field label="Lab">{r.lab}</Field>
        <Field label="What to verify">The arXiv id maps to the named report and its full author list is retrievable (roster-recall ground truth).</Field>
      </div>
    ),
    search: `${r.arxiv} ${r.lab}`.toLowerCase(),
    verified: isVerified(r.manually_verified),
  }));
}

function peopleInfo(g: GoldData): Item[] {
  return g.held_out_people.map((p) => {
    const ids = p.identities || {};
    const urls = p.urls || {};
    const idNodes = (["arxiv", "github", "x"] as const)
      .filter((k) => ids[k])
      .map((k) => (
        <span key={k} className="text-muted">
          {k}: {urls[k] ? <SourceLink href={urls[k]!}>{ids[k]}</SourceLink> : <span className="text-ink">{ids[k]}</span>}
        </span>
      ));
    return {
      id: p.name,
      title: p.name,
      subtitle: (
        <span className="flex items-center gap-1.5">
          <Badge tone="mut">{p.lab}</Badge>
          <Badge tone={p.role === "lead" ? "accent" : "mut"}>{p.role}</Badge>
        </span>
      ),
      badges: (
        <>
          {vBadge(p.manually_verified)} {cBadge(p.confidence)}
        </>
      ),
      body: <div className="flex flex-wrap gap-x-3 gap-y-1 text-[13px]">{idNodes.length ? idNodes : <span className="text-faint">arXiv name only</span>}</div>,
      detail: (
        <div className="space-y-3 text-sm">
          <Field label="Affiliation">{p.lab} · {p.role}</Field>
          <Field label="Identities">
            <div className="flex flex-col gap-1">{idNodes.length ? idNodes : <span className="text-faint">arXiv name only</span>}</div>
          </Field>
          <Field label="What to verify">Affiliation is current (drifts!) and each handle really belongs to this person.</Field>
        </div>
      ),
      search: `${p.name} ${p.lab} ${p.role}`.toLowerCase(),
      verified: isVerified(p.manually_verified),
    };
  });
}

function erInfo(g: GoldData): Item[] {
  return g.er_pairs.map((pr, i) => {
    const a = pr.a, b = pr.b;
    const idn = (x: typeof a) => (x.url ? <SourceLink href={x.url}>{x.source}:{x.id}</SourceLink> : <span>{x.source}:{x.id}</span>);
    return {
      id: `er-${i}`,
      title: (
        <span className="font-mono text-[13.5px]">
          {idn(a)} <span className="text-faint">↔</span> {idn(b)}
        </span>
      ),
      subtitle: <Badge tone={pr.same ? "ok" : "crit"}>{pr.same ? "SAME" : "DIFFERENT"}</Badge>,
      badges: (
        <>
          {vBadge(pr.manually_verified)} {cBadge(pr.confidence)}
        </>
      ),
      body: pr.note ? <div className="text-[13px] text-muted italic">{pr.note}</div> : <div className="text-[13px] text-faint">is this really {pr.same ? "one person" : "two different people"}?</div>,
      detail: (
        <div className="space-y-3 text-sm">
          <Field label="A">{idn(a)}</Field>
          <Field label="B">{idn(b)}</Field>
          <Field label="Label">
            <Badge tone={pr.same ? "ok" : "crit"}>{pr.same ? "SAME person" : "DIFFERENT people"}</Badge>
          </Field>
          {pr.note && <Field label="Note">{pr.note}</Field>}
        </div>
      ),
      search: `${a.source} ${a.id} ${b.source} ${b.id} ${pr.same ? "same" : "different"}`.toLowerCase(),
      verified: isVerified(pr.manually_verified),
    };
  });
}

function moveInfo(g: GoldData): Item[] {
  return g.known_moves.map((m, i) => ({
    id: `mv-${i}`,
    title: m.person,
    subtitle: (
      <span className="flex items-center gap-1.5">
        <Badge tone={m.type === "founder_exit" ? "warn" : "mut"}>{m.type}</Badge>
        {m.connecting_field && <Badge tone="accent">→ {m.connecting_field}</Badge>}
      </span>
    ),
    badges: (
      <>
        {vBadge(m.manually_verified)} {cBadge(m.confidence)}
      </>
    ),
    body: (
      <div className="text-[13px]">
        <span className="text-muted">{m.from_lab}</span> <span className="text-faint">→</span>{" "}
        <b>{m.to}</b> <span className="tnum text-faint">· {m.date}</span>
      </div>
    ),
    detail: (
      <div className="space-y-3 text-sm">
        <Field label="Move">
          {m.from_lab} → <b>{m.to}</b>
        </Field>
        <Field label="Date">{m.date}</Field>
        <Field label="Type">{m.type}{m.connecting_field ? ` · connecting field: ${m.connecting_field}` : ""}</Field>
        <Field label="What to verify">The move happened and the date is right (measured on recall + time-to-detect).</Field>
      </div>
    ),
    search: `${m.person} ${m.from_lab} ${m.to} ${m.type}`.toLowerCase(),
    verified: isVerified(m.manually_verified),
  }));
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="mb-1 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">{label}</div>
      <div className="text-inksoft">{children}</div>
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

const NAV = [
  { key: "gold", label: "Gold set", icon: ShieldCheck, active: true },
  { key: "register", label: "Register", icon: Database, active: false },
  { key: "insights", label: "Insights", icon: Newspaper, active: false },
  { key: "dossiers", label: "Dossiers", icon: FolderKanban, active: false },
];

export function GoldDashboard({ data }: { data: GoldData }) {
  const [tab, setTab] = useState("labs");
  const [q, setQ] = useState("");
  const [sel, setSel] = useState<Item | null>(null);
  const [dark, setDark] = useState(false);
  useEffect(() => setDark(document.documentElement.classList.contains("dark")), []);
  function toggleTheme() {
    const el = document.documentElement;
    const next = !el.classList.contains("dark");
    el.classList.toggle("dark", next);
    localStorage.setItem("theme", next ? "dark" : "light");
    setDark(next);
  }

  const sections = useMemo(
    () => [
      { key: "labs", label: "Labs", icon: Building2, sub: "channels + proxies", items: labInfo(data) },
      { key: "rosters", label: "Rosters", icon: FileText, sub: "roster recall", items: rosterInfo(data) },
      { key: "people", label: "Held-out people", icon: Users, sub: "rediscovery", items: peopleInfo(data) },
      { key: "er", label: "ER pairs", icon: ArrowLeftRight, sub: "entity resolution", items: erInfo(data) },
      { key: "moves", label: "Moves", icon: Route, sub: "currency", items: moveInfo(data) },
    ],
    [data],
  );
  const all = sections.flatMap((s) => s.items);
  const totalVerified = all.filter((i) => i.verified).length;

  return (
    <div className="flex min-h-full">
      {/* sidebar */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-hair bg-panel/60 p-5 md:flex">
        <div className="mb-8">
          <div className="font-mono text-[11px] font-semibold tracking-[0.18em] text-accent uppercase">BIT Capital</div>
          <div className="mt-1 text-[15px] leading-tight font-semibold text-ink">Frontier Lab<br />Intelligence</div>
        </div>
        <nav className="flex flex-col gap-1">
          {NAV.map((n) => (
            <div
              key={n.key}
              className={cn(
                "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm",
                n.active ? "bg-accentsoft font-medium text-accent" : "text-faint",
              )}
            >
              <n.icon className="h-4 w-4" />
              {n.label}
              {!n.active && <span className="ml-auto font-mono text-[9px] tracking-wider uppercase">soon</span>}
            </div>
          ))}
        </nav>
        <button
          onClick={toggleTheme}
          className="mt-auto flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted hover:bg-hair/50"
        >
          {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          {dark ? "Light" : "Dark"}
        </button>
      </aside>

      {/* main */}
      <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
        <header className="mb-6">
          <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
            Register gold set · curation
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">Curating the ground truth</h1>
          <p className="mt-1.5 max-w-2xl text-sm text-muted">
            Read-only review of the pre-registered eval set. Verify against the sources (open in a new tab); edits
            flow through the gold YAML + git, so a pre-registration file changes deliberately.
          </p>
        </header>

        {/* KPIs */}
        <div className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          <Kpi label="Entries" value={String(all.length)} hint="across 5 sections" />
          <Kpi label="Verified" value={`${totalVerified}/${all.length}`} hint="manually_verified" />
          <Kpi label="People" value={String(data.held_out_people.length)} hint="rediscovery targets" />
          <Kpi label="ER pairs" value={String(data.er_pairs.length)} hint="over/under-merge" />
          <Kpi label="Moves" value={String(data.known_moves.length)} hint="currency" />
        </div>

        {/* tabs */}
        <Tabs.Root value={tab} onValueChange={setTab}>
          <Tabs.List className="mb-5 flex flex-wrap gap-1 border-b border-hair">
            {sections.map((s) => (
              <Tabs.Trigger
                key={s.key}
                value={s.key}
                className={cn(
                  "flex items-center gap-2 border-b-2 px-3 py-2.5 text-sm whitespace-nowrap -mb-px",
                  "border-transparent text-muted data-[state=active]:border-accent data-[state=active]:font-medium data-[state=active]:text-ink",
                )}
              >
                <s.icon className="h-4 w-4" />
                {s.label}
                <span className="tnum font-mono text-[11px] text-faint">{s.items.length}</span>
              </Tabs.Trigger>
            ))}
          </Tabs.List>

          {sections.map((s) => {
            const done = s.items.filter((i) => i.verified).length;
            const filtered = q
              ? s.items.filter((i) => i.search.includes(q.toLowerCase()))
              : s.items;
            return (
              <Tabs.Content key={s.key} value={s.key} className="focus:outline-none">
                <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
                  <div className="relative flex-1">
                    <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-faint" />
                    <input
                      value={q}
                      onChange={(e) => setQ(e.target.value)}
                      placeholder={`Search ${s.label.toLowerCase()}…`}
                      className="w-full rounded-lg border border-hair bg-panel2 py-2 pr-3 pl-9 text-sm text-ink placeholder:text-faint"
                    />
                  </div>
                  <div className="w-full sm:w-52">
                    <Progress done={done} total={s.items.length} />
                  </div>
                </div>

                <div className="grid gap-2.5 md:grid-cols-2">
                  {filtered.map((it, idx) => (
                    <motion.button
                      key={it.id}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.25, delay: Math.min(idx * 0.02, 0.3) }}
                      onClick={() => setSel(it)}
                      className="text-left"
                    >
                      <Card className="h-full p-3.5 transition-colors hover:border-accent/50">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="truncate font-semibold text-ink">{it.title}</div>
                            <div className="mt-0.5 text-[12px]">{it.subtitle}</div>
                          </div>
                          <div className="flex shrink-0 flex-col items-end gap-1">{it.badges}</div>
                        </div>
                        <div className="mt-2.5">{it.body}</div>
                      </Card>
                    </motion.button>
                  ))}
                  {!filtered.length && (
                    <div className="col-span-full rounded-lg border border-dashed border-hair py-10 text-center text-sm text-faint">
                      No matches for “{q}”.
                    </div>
                  )}
                </div>
              </Tabs.Content>
            );
          })}
        </Tabs.Root>

        <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
          Snapshot {data.generated_at} · pre-registered {data.pre_registered_at} · green = verified, amber = needs
          review · read-only view of eval/labels/register_gold.yaml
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
                  <div className="text-lg font-semibold text-ink">{sel.title}</div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">{sel.subtitle}{sel.badges}</div>
                </div>
                <button onClick={() => setSel(null)} className="rounded-md p-1 text-faint hover:bg-hair/50">
                  <X className="h-5 w-5" />
                </button>
              </div>
              {sel.detail}
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
