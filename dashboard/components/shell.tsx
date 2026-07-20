"use client";

import { useSyncExternalStore } from "react";
import {
  Activity,
  Database,
  FileText,
  Moon,
  Newspaper,
  ShieldCheck,
  Sun,
  Target,
  Users,
} from "lucide-react";
import { cn } from "@/lib/cn";

export type ViewKey =
  | "gold"
  | "register"
  | "moves"
  | "signals"
  | "exposure"
  | "reports";

// The nav mirrors the pipeline's layering: a synthesis on top, the derived
// signals that feed it, and the foundation they're built + graded on.
const NAV = [
  { group: "Synthesis", items: [{ key: "reports", label: "Persona reports", icon: FileText, live: true }] },
  {
    group: "Signals",
    items: [
      { key: "exposure", label: "Exposure", icon: Target, live: true },
      { key: "moves", label: "People moves", icon: Users, live: true },
      { key: "signals", label: "Lab signals & adoption", icon: Activity, live: true },
    ],
  },
  {
    group: "Foundation",
    items: [
      { key: "register", label: "Register", icon: Database, live: true },
      { key: "gold", label: "Gold set", icon: ShieldCheck, live: true },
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
