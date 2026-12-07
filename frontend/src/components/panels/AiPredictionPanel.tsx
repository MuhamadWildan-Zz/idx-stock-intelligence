"use client";

import { useState } from "react";
import { Cpu } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { ApiError, apiRequest } from "@/lib/api";
import { SIGNAL_LABELS } from "@/lib/labels";
import type { PredictionResponse } from "@/lib/types";

export function AiPredictionPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [training, setTraining] = useState<boolean>(false);
  const [trainErr, setTrainErr] = useState<string | null>(null);
  const enc = encodeURIComponent(selectedTicker);
  const { data, error, errorKind, loading, retry } = useApi<PredictionResponse>(
    `/api/v1/predictions/${enc}?horizon=1d&_r=${refreshNonce}`
  );

  const needsHistoryFirst = Boolean(error && error.includes("55 bar"));

  const handleAction = async () => {
    setTraining(true);
    setTrainErr(null);
    try {
      if (needsHistoryFirst) {
        await apiRequest(`/api/v1/market/ingest/${enc}?timeframe=1d&period=1y`, { method: "POST" });
      }
      await apiRequest(`/api/v1/predictions/train/${enc}?horizon=1d`, { method: "POST" });
      triggerDataRefresh();
    } catch (err) {
      setTrainErr(err instanceof ApiError ? err.message : "Gagal melatih model AI.");
    } finally {
      setTraining(false);
    }
  };

  return (
    <Card title="Prediksi Ensemble AI (1 Hari)" icon={<Cpu className="h-4 w-4" />}>
      {loading ? (
        <PanelSkeleton rows={3} />
      ) : errorKind === "NOT_FOUND" ? (
        <div className="space-y-2">
          <EmptyState
            title={needsHistoryFirst ? "Data historis belum mencukupi" : `Model AI ${selectedTicker} belum dilatih`}
            description={
              needsHistoryFirst
                ? "Pelatihan walk-forward membutuhkan minimal 55 hari data perdagangan."
                : "Model multi-algoritma perlu dilatih secara kronologis terlebih dahulu sebelum menghasilkan probabilitas."
            }
            actionLabel={
              training
                ? "Memproses..."
                : needsHistoryFirst
                ? "Ambil Data & Latih AI"
                : "Latih Model AI Sekarang"
            }
            onAction={handleAction}
            actionDisabled={training}
          />
          {trainErr && <ErrorBanner message={trainErr} kind="SERVER_ERROR" />}
        </div>
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : data ? (
        <div className="space-y-3 text-xs text-slate-300">
          <div className="flex items-center justify-between">
            <span>
              Sinyal:{" "}
              <strong
                className={
                  data.signal_label === "BULLISH"
                    ? "text-bullish"
                    : data.signal_label === "BEARISH"
                    ? "text-bearish"
                    : "text-slate-100"
                }
              >
                {SIGNAL_LABELS[data.signal_label] ?? data.signal_label}
              </strong>
            </span>
            <span className="num-tabular text-slate-300">
              Keyakinan: <strong>{(data.confidence * 100).toFixed(1)}%</strong>
            </span>
          </div>

          <div className="space-y-1.5 num-tabular">
            <div className="flex justify-between">
              <span className="text-bullish">Probabilitas Naik</span>
              <span>{(data.prob_bullish * 100).toFixed(1)}%</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-elevated">
              <div className="h-full bg-bullish" style={{ width: `${data.prob_bullish * 100}%` }} />
            </div>
            <div className="flex justify-between">
              <span className="text-slate-300">Probabilitas Netral</span>
              <span>{(data.prob_neutral * 100).toFixed(1)}%</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-elevated">
              <div className="h-full bg-slate-500" style={{ width: `${data.prob_neutral * 100}%` }} />
            </div>
            <div className="flex justify-between">
              <span className="text-bearish">Probabilitas Turun</span>
              <span>{(data.prob_bearish * 100).toFixed(1)}%</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-elevated">
              <div className="h-full bg-bearish" style={{ width: `${data.prob_bearish * 100}%` }} />
            </div>
          </div>

          <p className="num-tabular border-t border-borderSubtle pt-2">
            Ekspektasi Return: <strong>{(data.expected_return * 100).toFixed(2)}%</strong> • Prediksi Volatilitas:{" "}
            <strong>{(data.predicted_volatility * 100).toFixed(1)}%</strong>
          </p>

          {data.top_factors && data.top_factors.length > 0 && (
            <div className="border-t border-borderSubtle pt-2">
              <p className="mb-1.5 text-xs font-medium text-slate-400">Faktor Penggerak Utama:</p>
              <div className="flex flex-wrap gap-1.5">
                {data.top_factors.map((f, i) => (
                  <span
                    key={i}
                    className="rounded-md border border-borderSubtle bg-elevated px-2 py-0.5 text-xs text-sky-300 num-tabular"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : null}
    </Card>
  );
}
