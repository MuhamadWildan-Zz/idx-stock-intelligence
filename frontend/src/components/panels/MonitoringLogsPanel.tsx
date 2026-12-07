"use client";

import { Activity } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { StatusPill } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import type { MonitoringLogsResponse } from "@/lib/types";

export function MonitoringLogsPanel() {
  const { refreshNonce } = useTickerContext();
  const { data, error, errorKind, loading, retry } = useApi<MonitoringLogsResponse>(
    `/api/v1/monitoring/logs?limit=30&_r=${refreshNonce}`
  );
  const logs = data?.logs ?? [];

  return (
    <Card title="Riwayat Log Ingestion & Kualitas Feed" icon={<Activity className="h-4 w-4" />}>
      {loading ? (
        <PanelSkeleton rows={5} />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : logs.length === 0 ? (
        <p className="text-xs text-slate-400">
          Belum ada catatan ingestion. Jalankan pembaruan data atau Sync Semua Saham untuk melihat log latensi &amp; validasi.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-borderSubtle text-xs text-slate-400">
              <tr>
                <th className="py-2 pr-3 font-medium">Waktu</th>
                <th className="py-2 pr-3 font-medium">Layanan</th>
                <th className="py-2 pr-3 font-medium">Provider</th>
                <th className="py-2 pr-3 font-medium">Status</th>
                <th className="py-2 pr-3 font-medium">Latensi</th>
                <th className="py-2 pr-3 font-medium">Invalid / Duplikat</th>
                <th className="py-2 font-medium">Catatan</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/60 num-tabular">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-elevated/60">
                  <td className="py-2 pr-3 text-xs text-slate-300">
                    {log.logged_at.slice(0, 19).replace("T", " ")}
                  </td>
                  <td className="py-2 pr-3 font-medium text-slate-100">{log.service_name}</td>
                  <td className="py-2 pr-3 text-slate-300">{log.provider_name}</td>
                  <td className="py-2 pr-3">
                    <StatusPill
                      tone={log.status === "OK" ? "bullish" : log.status === "ERROR" ? "bearish" : "warning"}
                      showDot={false}
                    >
                      {log.status}
                    </StatusPill>
                  </td>
                  <td className="py-2 pr-3 text-slate-200">
                    {log.latency_ms !== null ? `${log.latency_ms.toFixed(0)} ms` : "—"}
                  </td>
                  <td className="py-2 pr-3 text-slate-300">
                    {log.missing_count} / {log.duplicate_count}
                  </td>
                  <td className="py-2 text-xs text-rose-300">{log.error_message ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
