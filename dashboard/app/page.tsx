"use client";

import { useState } from "react";
import { Exposure } from "@/components/exposure";
import { GoldDashboard } from "@/components/gold-dashboard";
import { Moves } from "@/components/moves";
import { RegisterScoring } from "@/components/register-scoring";
import { Reports } from "@/components/reports";
import { Sidebar, useTheme, type ViewKey } from "@/components/shell";
import { Signals } from "@/components/signals";
import type {
  ExposureData,
  GoldData,
  MovesData,
  RankedData,
  ReportsData,
  SignalsData,
} from "@/lib/types";
import exposure from "@/public/data/exposure.json";
import gold from "@/public/data/gold.json";
import moves from "@/public/data/moves.json";
import ranked from "@/public/data/ranked.json";
import reports from "@/public/data/reports.json";
import signals from "@/public/data/signals.json";

export default function Home() {
  const [view, setView] = useState<ViewKey>("reports");
  const { dark, toggle } = useTheme();
  return (
    <div className="flex min-h-full">
      <Sidebar view={view} onView={setView} dark={dark} onToggle={toggle} />
      {view === "reports" ? (
        <Reports data={reports as ReportsData} />
      ) : view === "exposure" ? (
        <Exposure data={exposure as unknown as ExposureData} />
      ) : view === "moves" ? (
        <Moves data={moves as unknown as MovesData} />
      ) : view === "signals" ? (
        <Signals data={signals as unknown as SignalsData} />
      ) : view === "register" ? (
        <RegisterScoring data={ranked as RankedData} />
      ) : (
        <GoldDashboard data={gold as GoldData} />
      )}
    </div>
  );
}
