"use client";

import { useState } from "react";
import { Scale } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import { RS_DRIVER_LABELS } from "@/lib/labels";
import type { RelativeStrengthResponse } from "@/lib/types";

export function RelativeStrengthPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [ingesting, setIngesting] = useState<boolean>(false);
  const enc = encodeURIComponent(selectedTicker);

  const { data, error, errorKind, loading, retry } = useApi<RelativeStrengthResponse>(
    `/api/v1/analysis/relative-strength/${enc}?timeframe=1d&_r=${refreshNonce}`
  );

  const handleIngest = async () => {
    setIngesting(true);
    try {
      await apiRequest(`/api/v1/market/ingest/${enc}?timeframe=1d&period=1y`, { method: "POST" });
      await apiRequest("/api/v1/market/ingest/%5EJKSE?timeframe=1d&period=1y", { method: "POST" });
      triggerDataRefresh();
    } catch {
      retry();
    } finally {
      setIngesting(false);
    }
  };

  return (
    <Card title={`Kekuatan Relatif vs IHSG — ${selectedTicker}`} icon={<Scale className="h-4 w-4" />}>
      {loading ? (
        <PanelSkeleton rows={3} />
      ) : errorKind === "NOT_FOUND" ? (
        <EmptyState
          title="Perbandingan relatif belum tersedia"
          description={`Perhitungan alpha membutuhkan data historis ${selectedTicker} dan indeks acuan IHSG (^JKSE).`}
          actionLabel={ingesting ? "Mengambil..." : "Ambil Data Saham & IHSG"}
          onAction={handleIngest}
          actionDisabled={ingesting}
        />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : data ? (
        <div className="space-y-3 text-xs text-slate-300">
          <p className="font-semibold text-slate-100">
            {RS_DRIVER_LABELS[data.driver_assessment] ?? data.driver_assessment}
          </p>

          <div className="grid grid-cols-3 gap-2 num-tabular">
            {(["5d", "20d", "60d"] as const).map((period) => {
              const ex = data.excess_return_vs_ihsg[period];
              return (
                <div key={period} className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
                  <p className="text-slate-400">Alpha {period.toUpperCase()}</p>
                  <p
                    className={`mt-1 text-sm font-bold ${
                      (ex ?? 0) >= 0 ? "text-bullish" : "text-bearish"
                    }`}
                  >
                    {ex !== null && ex !== undefined ? `${ex >= 0 ? "+" : ""}${ex}%` : "—"}
                  </p>
                  <p className="mt-0.5 text-slate-400">
                    Saham: {data.stock_returns[period] ?? "—"}% • IHSG: {data.benchmark_returns[period] ?? "—"}%
                  </p>
                </div>
              );
            })}
          </div>

          {data.sector_peer_rank && (
            <p className="num-tabular text-slate-300">
              Peringkat Sektor 20H: mengungguli{" "}
              <strong className="text-slate-100">{data.sector_peer_rank.outperforms_peers_pct}%</strong> dari{" "}
              {data.sector_peer_rank.peers_count} emiten sejenis (rata-rata sektor{" "}
              {data.sector_peer_rank.sector_avg_20d_pct}%).
            </p>
          )}
        </div>
      ) : null}
    </Card>
  );
}
