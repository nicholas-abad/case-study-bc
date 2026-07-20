"use client";

import { ArrowUp } from "lucide-react";
import type { ViewKey } from "./shell";

// A signal view is a layer BENEATH the persona report — this upward link makes
// that structure visible (and navigable) rather than treating views as siblings.
export function FeedsReport({ nav }: { nav: (v: ViewKey) => void }) {
  return (
    <button
      onClick={() => nav("reports")}
      className="mb-3 inline-flex items-center gap-1 font-mono text-[10.5px] tracking-wide text-faint uppercase hover:text-accent"
    >
      <ArrowUp className="h-3 w-3" /> feeds the Persona report
    </button>
  );
}
