"use client";

import { useState } from "react";
import Link from "next/link";
import { Search } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { PanelSkeleton } from "@/components/ui/Skeleton";
import { Tooltip } from "@/components/ui/Tooltip";
import { useTickerContext } from "@/context/TickerContext";
import { useApi } from "@/hooks/useApi";
import { SCREENER_CATEGORY_LABELS, SIGNAL_LABELS } from "@/lib/labels";
import type { ScreenerResponse } from "@/lib/types";

const SCANNER_CATS = Object.keys(SCREENER_CATEGORY_LABELS);

export function ScreenerPanel({ limit = 20 }: { limit?: number }) {
  const { selectedTicker, setSelectedTicker, refreshNonce } = useTickerContext();
  const [screenerCat, setScreenerCat] = useState<string>("COMPOSITE_RANKING");

  const { data, error, errorKind, loading, retry } = useApi<ScreenerResponse>(
    `/api/v1/screener?category=${encodeURIComponent(screenerCat)}&exclude_illiquid=true&limit=${limit}&_r=${refreshNonce}`
  );

  const rows = data?.results ?? [];

  return (
    <Card
      title="Pemindai Saham (Saham Tidak Likuid Dikecualikan)"
      icon={<Search className="h-4 w-4" />}
      action={
        <div className="flex items-center gap-2">
          <label htmlFor="screener-cat" className="sr-only">
            Kategori Pemindai Saham
          </label>
          <select
            id="screener-cat"
            value={screenerCat}
            onChange={(e) => setScreenerCat(e.target.value)}
            className="h-8 rounded-lg border border-borderSubtle bg-elevated px-2.5 text-xs text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            {SCANNER_CATS.map((c) => (
              <option key={c} value={c}>
                {SCREENER_CATEGORY_LABELS[c]?.label ?? c}
              </option>
            ))}
          </select>
          <Tooltip
            text={SCREENER_CATEGORY_LABELS[screenerCat]?.description ?? ""}
            label="Keterangan kategori screener"
          />
        </div>
      }
    >
      {loading ? (
        <PanelSkeleton rows={5} />
      ) : error ? (
        <ErrorBanner message={error} kind={errorKind} onRetry={retry} />
      ) : rows.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-borderSubtle text-xs text-slate-400">
              <tr>
                <th className="py-2 pr-3 font-medium">Emiten</th>
                <th className="py-2 pr-3 font-medium">Harga</th>
                <th className="py-2 pr-3 font-medium">Perubahan</th>
                <th className="py-2 pr-3 font-medium">RVOL</th>
                <th className="py-2 pr-3 font-medium">Skor</th>
                <th className="py-2 font-medium">Sinyal</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderSubtle/60 num-tabular">
              {rows.map((r) => {
                const isActive = r.ticker === selectedTicker;
                return (
                  <tr
                    key={r.ticker}
                    onClick={() => setSelectedTicker(r.ticker)}
                    className={`cursor-pointer transition-colors ${
                      isActive ? "bg-accent/15" : "hover:bg-elevated/80"
                    }`}
                  >
                    <td className="py-2 pr-3 font-semibold text-slate-50">{r.ticker}</td>
                    <td className="py-2 pr-3 text-slate-200">{r.last_price.toLocaleString("id-ID")}</td>
                    <td className={`py-2 pr-3 font-medium ${r.change_pct >= 0 ? "text-bullish" : "text-bearish"}`}>
                      {r.change_pct >= 0 ? "+" : ""}
                      {r.change_pct}%
                    </td>
                    <td className="py-2 pr-3 text-slate-300">{r.rvol}x</td>
                    <td className="py-2 pr-3 font-semibold text-sky-300">{r.total_score}</td>
                    <td className="py-2 text-xs text-slate-200">
                      {SIGNAL_LABELS[r.technical_signal] ?? r.technical_signal}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="space-y-3">
          <EmptyState
            title="Belum ada saham yang memenuhi filter pemindai"
            description="Pemindai membutuhkan data harga historis minimal 25 hari perdagangan dan nilai transaksi likuid untuk memeringkat saham."
          />
          <Link href={`/monitoring?ticker=${encodeURIComponent(selectedTicker)}`}>
            <Button variant="primary">Buka Monitoring Data untuk Sync Semua Saham</Button>
          </Link>
        </div>
      )}
    </Card>
  );
}
