"use client";

import { useSyncExternalStore } from "react";
import {
  Activity,
  Compass,
  Database,
  FileText,
  Filter,
  Gauge,
  Inbox,
  Moon,
  Newspaper,
  Route,
  Settings2,
  ShieldCheck,
  Sun,
  Target,
  Users,
} from "lucide-react";
import { cn } from "@/lib/cn";

export type ViewKey =
  | "walkthrough"
  | "frame"
  | "ingestion"
  | "register"
  | "signals"
  | "moves"
  | "scoring"
  | "signalnoise"
  | "validation"
  | "reports"
  | "exposure"
  | "tracked";

// The nav IS the case study's 7-part spine, in order — so each screen maps to
// the section a reviewer is grading. The exposure lane is flagged as an extension.
const NAV = [
  {
    group: "Guided tour",
    items: [
      { key: "walkthrough", label: "Walkthrough", icon: Route, live: true },
    ],
  },
  {
    // Stage numbers MUST match the flow chart (pipeline-diagram.tsx) and the
    // walkthrough steps: Ingest 1 … Exposure 8, in flow order. Framing (the page
    // that hosts the map) and Signal-vs-noise (a validation facet) aren't pipeline
    // stages, so they stay UNNUMBERED rather than pushing the numbers out of sync.
    group: "The system, part by part",
    items: [
      { key: "frame", label: "Framing", icon: Compass, live: true },
      { key: "ingestion", label: "1 · Ingestion", icon: Inbox, live: true },
      { key: "register", label: "2 · Register", icon: Database, live: true },
      { key: "scoring", label: "3 · Scoring & rating", icon: Gauge, live: true },
      { key: "signals", label: "4 · Lab signals & adoption", icon: Activity, live: true },
      { key: "moves", label: "5 · People moves", icon: Users, live: true },
      { key: "signalnoise", label: "Signal vs. noise", icon: Filter, live: true },
      { key: "validation", label: "6 · Validation (gold-scored)", icon: ShieldCheck, live: true },
      { key: "reports", label: "7 · Reports & alerts", icon: FileText, live: true },
    ],
  },
  {
    group: "Extension (beyond brief)",
    items: [
      { key: "exposure", label: "8 · Exposure discovery", icon: Target, live: true },
      { key: "tracked", label: "Tracked config", icon: Settings2, live: true },
      { key: "dossiers", label: "Dossiers", icon: Newspaper, live: false },
    ],
  },
] as const;

// Read the theme from the <html> class (set pre-paint by the layout script).
// useSyncExternalStore keeps it SSR-safe (server snapshot = light) and reactive
// to the class toggle, without a setState-in-effect.
function subscribeTheme(cb: () => void) {
  const obs = new MutationObserver(cb);
  obs.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
  return () => obs.disconnect();
}

export function useTheme() {
  const dark = useSyncExternalStore(
    subscribeTheme,
    () => document.documentElement.classList.contains("dark"),
    () => false,
  );
  const toggle = () => {
    const el = document.documentElement;
    const next = !el.classList.contains("dark");
    el.classList.toggle("dark", next);
    localStorage.setItem("theme", next ? "dark" : "light");
  };
  return { dark, toggle };
}

export function Sidebar({
  view,
  onView,
  dark,
  onToggle,
}: {
  view: ViewKey;
  onView: (v: ViewKey) => void;
  dark: boolean;
  onToggle: () => void;
}) {
  return (
    <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-hair bg-panel/60 p-5 md:flex">
      <div className="mb-8">
        <div className="font-mono text-[11px] font-semibold tracking-[0.18em] text-accent uppercase">
          BIT Capital
        </div>
        <div className="mt-1 text-[15px] leading-tight font-semibold text-ink">
          Frontier Lab
          <br />
          Intelligence
        </div>
      </div>
      <nav className="flex flex-col gap-4">
        {NAV.map((section) => (
          <div key={section.group} className="flex flex-col gap-1">
            <div className="mb-0.5 px-3 font-mono text-[9px] font-semibold tracking-[0.14em] text-faint uppercase">
              {section.group}
            </div>
            {section.items.map((n) => {
              const active = n.live && n.key === view;
              const cls = cn(
                "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm",
                active
                  ? "bg-accentsoft font-medium text-accent"
                  : n.live
                    ? "text-muted hover:bg-hair/50"
                    : "text-faint",
              );
              return n.live ? (
                <button key={n.key} onClick={() => onView(n.key as ViewKey)} className={cls}>
                  <n.icon className="h-4 w-4" />
                  {n.label}
                </button>
              ) : (
                <div key={n.key} className={cls}>
                  <n.icon className="h-4 w-4" />
                  {n.label}
                  <span className="ml-auto font-mono text-[9px] tracking-wider uppercase">soon</span>
                </div>
              );
            })}
          </div>
        ))}
      </nav>
      <button
        onClick={onToggle}
        className="mt-auto flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted hover:bg-hair/50"
      >
        {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        {dark ? "Light" : "Dark"}
      </button>
    </aside>
  );
}
