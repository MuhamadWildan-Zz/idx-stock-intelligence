"use client";

import { useState } from "react";
import { Bell } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import type { AlertsListResponse } from "@/lib/types";

export function AlertsPanel({ limit = 8 }: { limit?: number }) {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const { data, error, errorKind, loading, retry } = useApi<AlertsListResponse>(
    `/api/v1/alerts?limit=${limit}&_r=${refreshNonce}`
  );
  const alerts = data?.alerts ?? [];

  const handleEvaluate = async () => {
    setEvaluating(true);
    try {
      await apiRequest(`/api/v1/alerts/evaluate/${encodeURIComponent(selectedTicker)}`, {
        method: "POST",
      });
      triggerDataRefresh();
    } catch {
      retry();
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <Card title="Peringatan Otomatis (Alerts)" icon={<Bell className="h-4 w-4" />}>
      {loading ? (
        <PanelSkeleton rows={3} />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : alerts.length > 0 ? (
        <div className="space-y-2">
          {alerts.map((a) => (
            <div key={a.id} className="rounded-lg border border-borderSubtle bg-elevated p-2.5 text-xs">
              <div className="flex justify-between text-xs text-slate-400">
                <span className="font-semibold text-amber-300">
                  {a.ticker} • {a.alert_type}
                </span>
                <span>{a.severity}</span>
              </div>
              <p className="mt-1 text-slate-200">{a.message}</p>
            </div>
          ))}
        </div>
      ) : (
        <EmptyState
          title="Belum ada peringatan aktif"
          description={`Sistem belum mencatat pemicu lonjakan harga, volume abnormal, atau breakout untuk ${selectedTicker}.`}
          actionLabel={evaluating ? "Memeriksa..." : `Evaluasi ${selectedTicker} Sekarang`}
          onAction={handleEvaluate}
          actionDisabled={evaluating}
        />
      )}
    </Card>
  );
}
