"use client";

import { AiPredictionPanel } from "@/components/panels/AiPredictionPanel";
import { DataSyncPanel } from "@/components/panels/DataSyncPanel";
import { ModelComparisonPanel } from "@/components/panels/ModelComparisonPanel";
import { useTickerContext } from "@/context/TickerContext";

export default function PredictionPage() {
  const { selectedTicker } = useTickerContext();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Prediksi AI — {selectedTicker}
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Probabilitas pergerakan harga 1 hari ke depan serta perbandingan performa model out-of-sample.
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <AiPredictionPanel />
        <DataSyncPanel />
      </div>

      <ModelComparisonPanel />
    </div>
  );
}
