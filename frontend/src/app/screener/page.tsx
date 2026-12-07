"use client";

import { AlertsPanel } from "@/components/panels/AlertsPanel";
import { ScreenerPanel } from "@/components/panels/ScreenerPanel";

export default function ScreenerPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Pemindai Saham &amp; Peringatan
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Peringkat emiten likuid IDX berdasarkan 13 kategori teknikal, momentum, volume, dan skor gabungan.
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <ScreenerPanel limit={30} />
        </div>
        <AlertsPanel limit={12} />
      </div>
    </div>
  );
}
