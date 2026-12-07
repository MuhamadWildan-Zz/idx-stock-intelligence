"use client";

import { useState } from "react";
import { TrendingUp } from "lucide-react";
import CandlestickChart from "@/components/CandlestickChart";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { Skeleton } from "@/components/ui/Skeleton";
import { StatusPill } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import { SIGNAL_LABELS } from "@/lib/labels";
import type { TechnicalAnalysisResponse } from "@/lib/types";

export function CandlestickPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [ingesting, setIngesting] = useState<boolean>(false);
  const enc = encodeURIComponent(selectedTicker);
  const { data, error, errorKind, loading, retry } = useApi<TechnicalAnalysisResponse>(
    `/api/v1/analysis/technical/${enc}?timeframe=1d&_r=${refreshNonce}`
  );

  const handleQuickIngest = async () => {
    setIngesting(true);
    try {
      await apiRequest(`/api/v1/market/ingest/${enc}?timeframe=1d&period=1y`, { method: "POST" });
      triggerDataRefresh();
    } catch {
      retry();
    } finally {
      setIngesting(false);
    }
  };

  const signalTone =
    data?.consensus.signal === "BULLISH"
      ? "bullish"
      : data?.consensus.signal === "BEARISH"
      ? "bearish"
      : "neutral";

  return (
    <Card
      title={`Grafik Harga & Indikator Teknikal — ${selectedTicker}`}
      subtitle="Candlestick harian dengan SMA 20, SMA 50, Bollinger Bands, serta level Support & Resistance"
      icon={<TrendingUp className="h-4 w-4" />}
      action={
        data ? (
          <StatusPill tone={signalTone}>
            <span className="num-tabular">
              {SIGNAL_LABELS[data.consensus.signal] ?? data.consensus.signal} ({data.consensus.score}/100)
            </span>
          </StatusPill>
        ) : null
      }
    >
      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : errorKind === "NOT_FOUND" ? (
        <EmptyState
          title={`Data harga historis ${selectedTicker} belum tersedia`}
          description="Grafik candlestick dan indikator teknikal membutuhkan data harian tersimpan di basis data lokal."
          actionLabel={ingesting ? "Mengambil Data..." : `Ambil Data Harga ${selectedTicker}`}
          onAction={handleQuickIngest}
          actionDisabled={ingesting}
        />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : (
        <CandlestickChart
          data={data?.series ?? []}
          support={data?.price_action.support}
          resistance={data?.price_action.resistance}
        />
      )}
    </Card>
  );
}
