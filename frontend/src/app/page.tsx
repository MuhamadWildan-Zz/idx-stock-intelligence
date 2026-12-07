"use client";

import { Activity } from "lucide-react";
import { AiPredictionPanel } from "@/components/panels/AiPredictionPanel";
import { AlertsPanel } from "@/components/panels/AlertsPanel";
import { CandlestickPanel } from "@/components/panels/CandlestickPanel";
import { DataSyncPanel } from "@/components/panels/DataSyncPanel";
import { OnboardingPipelineCard } from "@/components/panels/OnboardingBanner";
import { RiskPanel } from "@/components/panels/RiskPanel";
import { ScorePanel } from "@/components/panels/ScorePanel";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useTickerContext } from "@/context/TickerContext";
import { DATA_MODE_LABELS } from "@/lib/labels";

export default function OverviewPage() {
  const { overview, overviewLoading, wsMode, liveQuote } = useTickerContext();

  const rawMode = liveQuote ? liveQuote.data_mode : wsMode.toUpperCase();
  const modeLabel = DATA_MODE_LABELS[rawMode]?.label ?? rawMode;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Ringkasan Pasar &amp; Saham Aktif
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Gambaran indeks IHSG, keluasan pasar BEI, grafik harga, skor multi-faktor, risiko, dan sinyal AI.
        </p>
      </div>

      {/* Market Strip */}
      <Card title="Strip Pasar IDX" icon={<Activity className="h-4 w-4" />}>
        {overviewLoading && !overview ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Skeleton className="h-12" />
            <Skeleton className="h-12" />
            <Skeleton className="h-12" />
            <Skeleton className="h-12" />
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 num-tabular">
            <div>
              <p className="text-xs text-slate-400">IHSG</p>
              <p className="mt-1 text-lg font-bold text-slate-50">
                {overview?.ihsg ? overview.ihsg.last_price.toLocaleString("id-ID") : "Belum tersedia"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-400">Keluasan Pasar</p>
              <p className="mt-1 text-lg font-bold text-slate-50">
                <span className="text-bullish">{overview?.market_breadth.advancing ?? 0} Naik</span>
                {" / "}
                <span className="text-bearish">{overview?.market_breadth.declining ?? 0} Turun</span>
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-400">Status Bursa</p>
              <p className="mt-1 text-sm font-semibold text-slate-200">
                {overview?.market_status ?? "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-400">Mode Sumber Data</p>
              <p className="mt-1 text-sm font-semibold text-amber-300">{modeLabel}</p>
            </div>
          </div>
        )}
      </Card>

      {/* 1-Click Onboarding Pipeline */}
      <OnboardingPipelineCard />

      {/* 2-Column Layout (~70% / ~30%) */}
      <div className="grid gap-5 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-8">
          <CandlestickPanel />
          <DataSyncPanel />
        </div>
        <div className="space-y-5 lg:col-span-4">
          <ScorePanel compact />
          <RiskPanel compact />
          <AiPredictionPanel />
          <AlertsPanel limit={4} />
        </div>
      </div>
    </div>
  );
}
