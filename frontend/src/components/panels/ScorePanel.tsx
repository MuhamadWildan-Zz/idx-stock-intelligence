"use client";

import { useState } from "react";
import { BarChart3 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import { SCORE_CATEGORY_LABELS } from "@/lib/labels";
import type { ScoreResponse } from "@/lib/types";

export function ScorePanel({ compact = false }: { compact?: boolean }) {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [ingesting, setIngesting] = useState<boolean>(false);
  const enc = encodeURIComponent(selectedTicker);
  const { data, error, errorKind, loading, retry } = useApi<ScoreResponse>(
    `/api/v1/scores/${enc}?_r=${refreshNonce}`
  );

  const handleIngest = async () => {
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

  return (
    <Card title="Skor Analisis 10 Faktor" icon={<BarChart3 className="h-4 w-4" />}>
      {loading ? (
        <PanelSkeleton rows={compact ? 3 : 5} />
      ) : errorKind === "NOT_FOUND" ? (
        <EmptyState
          title="Skor belum dapat dihitung"
          description={`Penilaian 10 faktor untuk ${selectedTicker} memerlukan minimal 20 hari data perdagangan.`}
          actionLabel={ingesting ? "Mengambil..." : "Ambil Data Harga"}
          onAction={handleIngest}
          actionDisabled={ingesting}
        />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : data ? (
        <div className="space-y-3 text-xs">
          <div>
            <div className="mb-1.5 flex items-baseline justify-between num-tabular">
              <span className="text-slate-300">
                Skor Total: <strong className="text-lg text-sky-400">{data.total_score}/100</strong>
              </span>
              <span className="text-slate-400">
                Kualitas Data: <strong className="text-slate-100">{data.data_quality_score}/100</strong>
              </span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-elevated">
              <div
                className="h-full rounded-full bg-accent transition-all"
                style={{ width: `${Math.min(100, Math.max(0, data.total_score))}%` }}
              />
            </div>
          </div>

          {!compact && (
            <div className="grid grid-cols-2 gap-1.5 text-xs text-slate-300">
              {Object.entries(data.category_scores).map(([k, v]) => (
                <div
                  key={k}
                  className="flex justify-between rounded-md border border-borderSubtle/60 bg-elevated px-2.5 py-1.5"
                >
                  <span className="truncate pr-1 text-slate-300">
                    {SCORE_CATEGORY_LABELS[k] ?? k}
                  </span>
                  <span className="font-semibold text-slate-50 num-tabular">
                    {v !== null ? v : "N/A"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}
    </Card>
  );
}
