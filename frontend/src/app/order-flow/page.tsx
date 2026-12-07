"use client";

import { Layers } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { StatusPill } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import type { OrderFlowResponse } from "@/lib/types";

function OrderFlowPageContent() {
  const { selectedTicker, refreshNonce } = useTickerContext();
  const enc = encodeURIComponent(selectedTicker);
  const { data, error, errorKind, loading, retry } = useApi<OrderFlowResponse>(
    `/api/v1/analysis/orderflow/${enc}?_r=${refreshNonce}`
  );

  return (
    <Card
      title={`Status & Metrik Order Flow L2 — ${selectedTicker}`}
      icon={<Layers className="h-4 w-4" />}
      action={
        data ? (
          <StatusPill tone={data.available ? "bullish" : "warning"}>
            {data.available ? "Feed L2 Aktif" : "Feed L2 Tidak Tersedia"}
          </StatusPill>
        ) : null
      }
    >
      {loading ? (
        <PanelSkeleton rows={3} />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : !data?.available || !data.metrics ? (
        <div className="space-y-2 rounded-lg border border-borderSubtle bg-elevated p-4 text-xs text-slate-300">
          <p className="font-semibold text-amber-300">Keterbatasan Sumber Data Gratis</p>
          <p className="leading-relaxed">
            {data?.reason ??
              "Kedalaman Order Book (Level 2) tidak disediakan oleh sumber gratis. Sistem tidak membuat angka simulasi palsu untuk antrean Bid/Ask maupun identitas pelaku transaksi."}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4 num-tabular">
          <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
            <p className="text-slate-400">Best Bid / Ask</p>
            <p className="mt-1 font-bold text-slate-50">
              {data.metrics.best_bid} / {data.metrics.best_ask}
            </p>
          </div>
          <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
            <p className="text-slate-400">Spread (bps)</p>
            <p className="mt-1 font-bold text-slate-50">
              {data.metrics.spread} ({data.metrics.spread_bps} bps)
            </p>
          </div>
          <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
            <p className="text-slate-400">Order Book Imbalance</p>
            <p className="mt-1 font-bold text-sky-300">{data.metrics.order_book_imbalance}</p>
          </div>
          <div className="rounded-lg border border-borderSubtle bg-elevated p-3">
            <p className="text-slate-400">Microprice / Tekanan</p>
            <p className="mt-1 font-bold text-slate-50">
              {data.metrics.microprice} ({data.metrics.pressure_label})
            </p>
          </div>
        </div>
      )}
    </Card>
  );
}

export default function OrderFlowPage() {
  const { selectedTicker } = useTickerContext();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Order Flow &amp; Mikrostruktur — {selectedTicker}
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Pemantauan kedalaman order book (Level 2), tekanan beli/jual, spread, dan microprice.
        </p>
      </div>

      <OrderFlowPageContent />
    </div>
  );
}
