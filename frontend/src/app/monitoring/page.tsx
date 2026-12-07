"use client";

import { Database } from "lucide-react";
import { BatchSyncPanel } from "@/components/panels/BatchSyncPanel";
import { DataSyncPanel } from "@/components/panels/DataSyncPanel";
import { MonitoringLogsPanel } from "@/components/panels/MonitoringLogsPanel";
import { Card } from "@/components/ui/Card";
import { useTickerContext } from "@/context/TickerContext";

export default function MonitoringPage() {
  const { health } = useTickerContext();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Monitoring Data &amp; Kesehatan Sistem
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Status basis data, cache, sinkronisasi universe IDX, dan log latensi/validasi provider.
        </p>
      </div>

      <BatchSyncPanel />

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Status Layanan Backend" icon={<Database className="h-4 w-4" />}>
          {health ? (
            <div className="grid grid-cols-2 gap-3 text-xs num-tabular">
              <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
                <p className="text-slate-400">Database</p>
                <p className="mt-1 font-semibold text-slate-100 uppercase">
                  {health.database.dialect} ({health.database.status})
                </p>
              </div>
              <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
                <p className="text-slate-400">Cache</p>
                <p className="mt-1 font-semibold text-slate-100 uppercase">
                  {health.cache.backend} ({health.cache.status})
                </p>
              </div>
              <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
                <p className="text-slate-400">Waktu Server</p>
                <p className="mt-1 font-semibold text-slate-100">{health.server_time}</p>
              </div>
              <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
                <p className="text-slate-400">Versi API</p>
                <p className="mt-1 font-semibold text-slate-100">v{health.version}</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400">Menunggu data kesehatan server...</p>
          )}
        </Card>

        <DataSyncPanel />
      </div>

      <MonitoringLogsPanel />
    </div>
  );
}
