"use client";

import { useState } from "react";
import { Building2, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { StatusPill } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import { HEALTH_RATING_LABELS } from "@/lib/labels";
import type { FundamentalResponse } from "@/lib/types";

export function FundamentalPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [ingesting, setIngesting] = useState<boolean>(false);
  const enc = encodeURIComponent(selectedTicker);

  const { data, error, errorKind, loading, retry } = useApi<FundamentalResponse>(
    `/api/v1/fundamentals/${enc}?_r=${refreshNonce}`
  );

  const handleIngest = async () => {
    setIngesting(true);
    try {
      await apiRequest(`/api/v1/fundamentals/ingest/${enc}`, { method: "POST" });
      triggerDataRefresh();
    } catch {
      retry();
    } finally {
      setIngesting(false);
    }
  };

  const ratingTone =
    data?.health_rating === "STRONG" || data?.health_rating === "HEALTHY"
      ? "bullish"
      : data?.health_rating === "WEAK"
      ? "bearish"
      : "warning";

  return (
    <Card
      title={`Fundamental & Perbandingan Sektor — ${selectedTicker}`}
      subtitle={data?.sector ? `Sektor: ${data.sector}` : undefined}
      icon={<Building2 className="h-4 w-4" />}
      action={
        <div className="flex items-center gap-2">
          {data?.available && (
            <StatusPill tone={ratingTone}>
              <span className="num-tabular">
                {HEALTH_RATING_LABELS[data.health_rating] ?? data.health_rating} ({data.fundamental_score}/100)
              </span>
            </StatusPill>
          )}
          <Button variant="secondary" onClick={handleIngest} disabled={ingesting}>
            <RefreshCw className={`h-3.5 w-3.5 ${ingesting ? "animate-spin" : ""}`} />
            {ingesting ? "Memuat..." : "Perbarui"}
          </Button>
        </div>
      }
    >
      {loading ? (
        <PanelSkeleton rows={4} />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : !data?.available || !data.latest ? (
        <EmptyState
          title={`Laporan fundamental ${selectedTicker} belum tersedia`}
          description="Ambil laporan keuangan tahunan, rasio valuasi (PER/PBV/ROE), serta riwayat dividen & stock split."
          actionLabel={ingesting ? "Mengambil..." : "Ambil Data Fundamental"}
          onAction={handleIngest}
          actionDisabled={ingesting}
        />
      ) : (
        <div className="space-y-4 text-xs text-slate-300">
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 num-tabular">
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-slate-400">PER / PBV</p>
              <p className="mt-1 text-sm font-bold text-slate-50">
                {data.latest.per?.toFixed(2) ?? "—"} / {data.latest.pbv?.toFixed(2) ?? "—"}
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-slate-400">ROE / DER</p>
              <p className="mt-1 text-sm font-bold text-slate-50">
                {data.latest.roe !== null ? `${(data.latest.roe * 100).toFixed(1)}%` : "—"} /{" "}
                {data.latest.der !== null ? `${data.latest.der.toFixed(2)}x` : "—"}
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-slate-400">Margin Laba Bersih</p>
              <p className="mt-1 text-sm font-bold text-slate-50">
                {data.margins.net_margin_pct !== null ? `${data.margins.net_margin_pct}%` : "—"}
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-slate-400">Pertumbuhan Laba YoY</p>
              <p
                className={`mt-1 text-sm font-bold ${
                  (data.growth.net_income_yoy_pct ?? 0) >= 0 ? "text-bullish" : "text-bearish"
                }`}
              >
                {data.growth.net_income_yoy_pct !== null
                  ? `${data.growth.net_income_yoy_pct >= 0 ? "+" : ""}${data.growth.net_income_yoy_pct}%`
                  : "—"}
              </p>
            </div>
          </div>

          {data.peer_comparison && (
            <div className="rounded-lg border border-borderSubtle bg-elevated/60 p-3 num-tabular">
              <p className="mb-1.5 font-semibold text-slate-200">
                Perbandingan Median Sektor ({data.peer_comparison.peers_count} emiten pembanding)
              </p>
              <div className="flex flex-wrap gap-4 text-slate-300">
                <span>
                  Median ROE:{" "}
                  <strong className="text-slate-50">
                    {data.peer_comparison.sector_median_roe !== null
                      ? `${(data.peer_comparison.sector_median_roe * 100).toFixed(1)}%`
                      : "—"}
                  </strong>
                </span>
                <span>
                  Median PER:{" "}
                  <strong className="text-slate-50">
                    {data.peer_comparison.sector_median_per ?? "—"}
                  </strong>
                </span>
                <span>
                  Median PBV:{" "}
                  <strong className="text-slate-50">
                    {data.peer_comparison.sector_median_pbv ?? "—"}
                  </strong>
                </span>
              </div>
            </div>
          )}

          {data.corporate_actions.length > 0 && (
            <div>
              <p className="mb-1.5 font-semibold text-slate-200">Aksi Korporasi Terbaru</p>
              <div className="flex flex-wrap gap-2 num-tabular">
                {data.corporate_actions.slice(0, 5).map((ca, idx) => (
                  <span
                    key={`${ca.action_type}-${ca.ex_date}-${idx}`}
                    className="rounded-md border border-borderSubtle bg-elevated px-2.5 py-1 text-xs text-slate-300"
                  >
                    {ca.action_type} • {ca.ex_date} ({ca.ratio_or_amount.toLocaleString("id-ID")})
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
