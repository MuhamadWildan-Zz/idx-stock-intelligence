"use client";

import { useState } from "react";
import { Cpu } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { StatusPill } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { apiRequest } from "@/lib/api";
import type { ModelEvaluationsResponse } from "@/lib/types";

export function ModelComparisonPanel() {
  const { selectedTicker, refreshNonce, triggerDataRefresh } = useTickerContext();
  const [training, setTraining] = useState<boolean>(false);
  const enc = encodeURIComponent(selectedTicker);

  const { data, error, errorKind, loading, retry } = useApi<ModelEvaluationsResponse>(
    `/api/v1/predictions/models/${enc}?horizon=1d&_r=${refreshNonce}`
  );

  const handleTrain = async () => {
    setTraining(true);
    try {
      await apiRequest(`/api/v1/predictions/train/${enc}?horizon=1d`, { method: "POST" });
      triggerDataRefresh();
    } catch {
      retry();
    } finally {
      setTraining(false);
    }
  };

  const evals = data?.evaluations ?? [];

  return (
    <Card
      title={`Perbandingan Model Walk-Forward (Out-of-Sample) — ${selectedTicker}`}
      subtitle={data?.model_version ? `Versi aktif: ${data.model_version}` : "Evaluasi ketat pada data di luar sampel pelatihan"}
      icon={<Cpu className="h-4 w-4" />}
    >
      {loading ? (
        <PanelSkeleton rows={5} />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : evals.length === 0 ? (
        <EmptyState
          title="Belum ada hasil evaluasi model"
          description={`Latih model AI untuk ${selectedTicker} agar perbandingan akurasi, F1-Score, Brier Score, dan bobot ensemble tampil di sini.`}
          actionLabel={training ? "Melatih Model..." : "Latih Model AI Sekarang"}
          onAction={handleTrain}
          actionDisabled={training}
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-borderSubtle text-xs text-slate-400">
              <tr>
                <th className="py-2 pr-3 font-medium">Algoritma</th>
                <th className="py-2 pr-3 font-medium">Akurasi</th>
                <th className="py-2 pr-3 font-medium">F1 Macro</th>
                <th className="py-2 pr-3 font-medium">ROC-AUC</th>
                <th className="py-2 pr-3 font-medium">Brier</th>
                <th className="py-2 pr-3 font-medium">Arah Benar</th>
                <th className="py-2 pr-3 font-medium">Bobot</th>
                <th className="py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/60 num-tabular">
              {evals.map((m) => (
                <tr key={m.model_name} className="hover:bg-elevated/60">
                  <td className="py-2 pr-3 font-semibold text-slate-50">{m.model_name}</td>
                  <td className="py-2 pr-3 text-slate-200">{(m.accuracy * 100).toFixed(1)}%</td>
                  <td className="py-2 pr-3 text-slate-200">{m.f1_macro.toFixed(3)}</td>
                  <td className="py-2 pr-3 text-slate-300">
                    {m.roc_auc_ovr !== null ? m.roc_auc_ovr.toFixed(3) : "—"}
                  </td>
                  <td className="py-2 pr-3 text-slate-200">{m.brier_score.toFixed(3)}</td>
                  <td className="py-2 pr-3 text-slate-200">
                    {(m.directional_accuracy * 100).toFixed(1)}%
                  </td>
                  <td className="py-2 pr-3 font-semibold text-sky-300">
                    {(m.ensemble_weight * 100).toFixed(1)}%
                  </td>
                  <td className="py-2">
                    <StatusPill tone={m.is_eligible ? "bullish" : "neutral"} showDot={false}>
                      {m.is_eligible ? "Aktif" : "Tersaring"}
                    </StatusPill>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
