"use client";

import { useState } from "react";
import { ShieldAlert } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import { RISK_LEVEL_LABELS } from "@/lib/labels";
import type { RiskResponse } from "@/lib/types";

export function RiskPanel({ compact = false }: { compact?: boolean }) {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [ingesting, setIngesting] = useState<boolean>(false);
  const enc = encodeURIComponent(selectedTicker);
  const { data, error, errorKind, loading, retry } = useApi<RiskResponse>(
    `/api/v1/risk/${enc}?_r=${refreshNonce}`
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
    <Card title="Profil Risiko 7 Dimensi" icon={<ShieldAlert className="h-4 w-4" />}>
      {loading ? (
        <PanelSkeleton rows={3} />
      ) : errorKind === "NOT_FOUND" ? (
        <EmptyState
          title="Profil risiko belum tersedia"
          description="Estimasi VaR 95%, drawdown historis, dan volatilitas membutuhkan data harga 1 tahun."
          actionLabel={ingesting ? "Mengambil..." : "Ambil Data Harga"}
          onAction={handleIngest}
          actionDisabled={ingesting}
        />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : data ? (
        <div className="space-y-2.5 text-xs text-slate-300">
          <p>
            Tingkat Risiko:{" "}
            <strong className="text-amber-300">
              {RISK_LEVEL_LABELS[data.estimated_risk_level] ?? data.estimated_risk_level}
            </strong>{" "}
            • Ketidakpastian Data:{" "}
            <strong className="text-slate-100">
              {RISK_LEVEL_LABELS[data.data_uncertainty] ?? data.data_uncertainty}
            </strong>
          </p>
          <p className="num-tabular">
            VaR 1H (95%): <strong className="text-slate-100">{data.expected_downside_95_1d_pct}%</strong> | Max Drawdown:{" "}
            <strong className="text-bearish">{data.historical_max_drawdown_pct}%</strong>
          </p>
          {!compact && (
            <p className="num-tabular">
              Rentang 1H (95% CI): [{data.confidence_interval_1d_95_pct[0]}%, +
              {data.confidence_interval_1d_95_pct[1]}%]
            </p>
          )}
          {data.warnings.slice(0, compact ? 1 : 5).map((w, i) => (
            <p
              key={i}
              className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1.5 text-xs text-amber-300"
            >
              {w}
            </p>
          ))}
        </div>
      ) : null}
    </Card>
  );
}
