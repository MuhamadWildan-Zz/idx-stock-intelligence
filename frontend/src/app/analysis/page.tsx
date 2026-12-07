"use client";

import { CandlestickPanel } from "@/components/panels/CandlestickPanel";
import { DataSyncPanel } from "@/components/panels/DataSyncPanel";
import { FundamentalPanel } from "@/components/panels/FundamentalPanel";
import { RelativeStrengthPanel } from "@/components/panels/RelativeStrengthPanel";
import { RiskPanel } from "@/components/panels/RiskPanel";
import { ScorePanel } from "@/components/panels/ScorePanel";
import { useTickerContext } from "@/context/TickerContext";

export default function AnalysisPage() {
  const { selectedTicker } = useTickerContext();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Analisis Saham — {selectedTicker}
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Grafik teknikal, kekuatan relatif vs IHSG, fundamental &amp; perbandingan sektor, skor 10 faktor, dan profil risiko.
        </p>
      </div>

      <CandlestickPanel />

      <div className="grid gap-5 lg:grid-cols-2">
        <FundamentalPanel />
        <RelativeStrengthPanel />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <ScorePanel />
        <RiskPanel />
        <DataSyncPanel />
      </div>
    </div>
  );
}
