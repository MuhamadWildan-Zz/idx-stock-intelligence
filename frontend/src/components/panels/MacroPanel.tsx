"use client";

import { useState } from "react";
import { Globe, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { StatusPill } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { ApiError, apiRequest } from "@/lib/api";
import type { MacroIndicatorsResponse, MacroSensitivityResponse } from "@/lib/types";

export function MacroPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [ingesting, setIngesting] = useState<boolean>(false);
  const [ingestErr, setIngestErr] = useState<string | null>(null);
  const enc = encodeURIComponent(selectedTicker);

  const indApi = useApi<MacroIndicatorsResponse>(`/api/v1/macro/indicators?_r=${refreshNonce}`);
  const sensApi = useApi<MacroSensitivityResponse>(
    `/api/v1/macro/sensitivity/${enc}?_r=${refreshNonce}`
  );

  const handleIngestMacro = async () => {
    setIngesting(true);
    setIngestErr(null);
    try {
      await apiRequest("/api/v1/macro/ingest?period=6mo", { method: "POST" });
      triggerDataRefresh();
    } catch (err) {
      setIngestErr(err instanceof ApiError ? err.message : "Gagal mengambil data makroekonomi.");
    } finally {
      setIngesting(false);
    }
  };

  const indicators = indApi.data?.indicators ?? [];
  const sensitivities = sensApi.data?.sensitivities ?? [];

  return (
    <Card
      title={`Indikator Makroekonomi & Sensitivitas — ${selectedTicker}`}
      subtitle="Menggunakan tanggal publikasi resmi (published_at) untuk mencegah kebocoran data"
      icon={<Globe className="h-4 w-4" />}
      action={
        <Button variant="primary" onClick={handleIngestMacro} disabled={ingesting}>
          <RefreshCw className={`h-3.5 w-3.5 ${ingesting ? "animate-spin" : ""}`} />
          {ingesting ? "Memperbarui..." : "Perbarui Data Makro"}
        </Button>
      }
    >
      <div className="space-y-4">
        {ingestErr && <ErrorBanner message={ingestErr} kind="SERVER_ERROR" />}

        {indApi.loading ? (
          <PanelSkeleton rows={2} />
        ) : indApi.error ? (
          <ErrorBanner message={indApi.error} kind={indApi.errorKind} onRetry={indApi.retry} />
        ) : indicators.length === 0 ? (
          <EmptyState
            title="Belum ada data makroekonomi tersimpan"
            description="Unduh seri historis USD/IDR, Minyak Brent, Emas, Tembaga, VIX, US 10Y Yield, dan S&P 500."
            actionLabel={ingesting ? "Mengambil..." : "Perbarui Data Makro"}
            onAction={handleIngestMacro}
            actionDisabled={ingesting}
          />
        ) : (
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7 num-tabular">
            {indicators.map((ind) => (
              <div key={ind.indicator_code} className="rounded-lg border border-borderSubtle bg-elevated p-2.5 text-xs">
                <p className="text-slate-400">{ind.indicator_code}</p>
                <p className="mt-1 text-sm font-bold text-slate-50">
                  {ind.value.toLocaleString("id-ID", { maximumFractionDigits: 2 })}
                </p>
              </div>
            ))}
          </div>
        )}

        <div className="border-t border-borderSubtle pt-3">
          <h3 className="mb-2 text-xs font-semibold text-slate-200">
            Korelasi &amp; Beta Saham terhadap Faktor Makro
          </h3>
          {sensApi.loading ? (
            <PanelSkeleton rows={3} />
          ) : sensApi.error ? (
            <ErrorBanner message={sensApi.error} kind={sensApi.errorKind} onRetry={sensApi.retry} />
          ) : sensApi.data?.available && sensitivities.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="border-b border-borderSubtle text-xs text-slate-400">
                  <tr>
                    <th className="py-2 pr-3 font-medium">Indikator</th>
                    <th className="py-2 pr-3 font-medium">Nilai Terkini</th>
                    <th className="py-2 pr-3 font-medium">Korelasi</th>
                    <th className="py-2 pr-3 font-medium">Beta</th>
                    <th className="py-2 font-medium">Arah</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-borderSubtle/60 num-tabular">
                  {sensitivities.map((s) => (
                    <tr key={s.indicator}>
                      <td className="py-2 pr-3 font-semibold text-slate-50">{s.indicator}</td>
                      <td className="py-2 pr-3 text-slate-200">
                        {s.latest_value.toLocaleString("id-ID", { maximumFractionDigits: 2 })}
                      </td>
                      <td className={`py-2 pr-3 font-medium ${s.correlation >= 0 ? "text-bullish" : "text-bearish"}`}>
                        {s.correlation.toFixed(3)}
                      </td>
                      <td className="py-2 pr-3 text-slate-200">{s.beta.toFixed(3)}</td>
                      <td className="py-2">
                        <StatusPill
                          tone={
                            s.direction === "POSITIVE"
                              ? "bullish"
                              : s.direction === "NEGATIVE"
                              ? "bearish"
                              : "neutral"
                          }
                          showDot={false}
                        >
                          {s.direction}
                        </StatusPill>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-xs text-slate-400">
              {sensApi.data?.note ??
                `Faktor penggerak utama sektor ini: ${(sensApi.data?.sector_key_drivers ?? []).join(", ")}.`}
            </p>
          )}
        </div>
      </div>
    </Card>
  );
}
