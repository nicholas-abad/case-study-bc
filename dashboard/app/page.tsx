"use client";

import { useState } from "react";
import { Exposure } from "@/components/exposure";
import { Framing } from "@/components/framing";
import { GoldDashboard } from "@/components/gold-dashboard";
import { Ingestion } from "@/components/ingestion";
import { Moves } from "@/components/moves";
import { RegisterScoring } from "@/components/register-scoring";
import { Reports } from "@/components/reports";
import { Sidebar, useTheme, type ViewKey } from "@/components/shell";
import { SignalNoise } from "@/components/signal-noise";
import { Signals } from "@/components/signals";
import { Tracked } from "@/components/tracked";
import { Validation } from "@/components/validation";
import { Walkthrough } from "@/components/walkthrough";
import type {
  ConfigData,
  ExposureData,
  GoldData,
  IngestionData,
  MovementsData,
  MovesData,
  RankedData,
  SignalsData,
  ValidationData,
} from "@/lib/types";
import config from "@/public/data/config.json";
import exposure from "@/public/data/exposure.json";
import gold from "@/public/data/gold.json";
import ingestion from "@/public/data/ingestion.json";
import movements from "@/public/data/movements.json";
import moves from "@/public/data/moves.json";
import ranked from "@/public/data/ranked.json";
import signals from "@/public/data/signals.json";
import validation from "@/public/data/validation.json";

export default function Home() {
  const [view, setView] = useState<ViewKey>("walkthrough");
  const { dark, toggle } = useTheme();
  return (
    <div className="flex min-h-full">
      <Sidebar view={view} onView={setView} dark={dark} onToggle={toggle} />
      {view === "walkthrough" ? (
        <Walkthrough />
      ) : view === "frame" ? (
        <Framing data={gold as GoldData} nav={setView} />
      ) : view === "ingestion" ? (
        <Ingestion data={ingestion as IngestionData} />
      ) : view === "register" ? (
        <GoldDashboard data={gold as GoldData} />
      ) : view === "signals" ? (
        <Signals data={signals as unknown as SignalsData} nav={setView} />
      ) : view === "moves" ? (
        <Moves data={moves as unknown as MovesData} nav={setView} />
      ) : view === "scoring" ? (
        <RegisterScoring data={ranked as RankedData} moves={moves as unknown as MovesData} />
      ) : view === "signalnoise" ? (
        <SignalNoise
          movements={movements as unknown as MovementsData}
          signals={signals as unknown as SignalsData}
        />
      ) : view === "validation" ? (
        <Validation data={validation as unknown as ValidationData} />
      ) : view === "tracked" ? (
        <Tracked data={config as unknown as ConfigData} />
      ) : view === "exposure" ? (
        <Exposure data={exposure as unknown as ExposureData} nav={setView} />
      ) : (
        <Reports
          data={movements as unknown as MovementsData}
          moves={moves as unknown as MovesData}
          signals={signals as unknown as SignalsData}
          exposure={exposure as unknown as ExposureData}
          nav={setView}
        />
      )}
    </div>
  );
}
