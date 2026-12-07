"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import {
  Activity,
  BarChart2,
  Cpu,
  Database,
  Layers,
  LayoutDashboard,
  Newspaper,
  Play,
  RefreshCw,
  Search,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { StatusPill, type PillTone } from "@/components/ui/StatusPill";
import { useTickerContext } from "@/context/TickerContext";
import { DATA_MODE_LABELS } from "@/lib/labels";

interface NavItem {
  href: string;
  label: string;
  shortLabel: string;
  icon: ReactNode;
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Overview", shortLabel: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
  { href: "/analysis", label: "Analisis Saham", shortLabel: "Analisis", icon: <BarChart2 className="h-4 w-4" /> },
  { href: "/prediction", label: "Prediksi AI", shortLabel: "Prediksi", icon: <Cpu className="h-4 w-4" /> },
  { href: "/order-flow", label: "Order Flow", shortLabel: "OrderFlow", icon: <Layers className="h-4 w-4" /> },
  { href: "/news-macro", label: "Berita & Makro", shortLabel: "Berita", icon: <Newspaper className="h-4 w-4" /> },
  { href: "/screener", label: "Screener", shortLabel: "Screener", icon: <Search className="h-4 w-4" /> },
  { href: "/backtest", label: "Backtesting", shortLabel: "Simulasi", icon: <Play className="h-4 w-4" /> },
  { href: "/monitoring", label: "Monitoring Data", shortLabel: "Monitor", icon: <Database className="h-4 w-4" /> },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const {
    selectedTicker,
    setSelectedTicker,
    wsMode,
    setWsMode,
    stocks,
    health,
    healthLoading,
    healthError,
    healthErrorKind,
    retryHealth,
    retryStocks,
    overview,
    liveQuote,
    wsStatus,
    reconnectAttempt,
    manualReconnect,
  } = useTickerContext();

  const rawStreamMode = liveQuote ? liveQuote.data_mode : wsMode.toUpperCase();
  const streamMeta = DATA_MODE_LABELS[rawStreamMode] ?? {
    label: rawStreamMode,
    description: "Status aliran kuotasi aktif.",
  };

  const wsTone: PillTone =
    wsStatus === "LIVE" ? "bullish" : wsStatus === "RECONNECTING" ? "warning" : "bearish";

  const withTicker = (href: string) =>
    `${href}?ticker=${encodeURIComponent(selectedTicker)}`;

  return (
    <div className="min-h-screen bg-canvas text-slate-50 md:flex">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col border-r border-borderSubtle bg-surface/90 md:flex">
        <div className="border-b border-borderSubtle px-5 py-4">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <span className="text-sm font-semibold tracking-tight text-slate-50">
              IDX Intelligence
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-400">Analitik Saham BEI • IDR</p>
        </div>

        <nav aria-label="Navigasi Utama" className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={withTicker(item.href)}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                  active
                    ? "bg-accent text-white"
                    : "text-slate-300 hover:bg-elevated hover:text-slate-50"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-borderSubtle p-4 text-xs text-slate-400">
          <p className="font-medium text-slate-300">Zona Waktu</p>
          <p className="num-tabular">{health?.timezone ?? "Asia/Jakarta"}</p>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col pb-20 md:pb-0">
        {/* Sticky Ticker Bar */}
        <header className="sticky top-0 z-20 border-b border-borderSubtle bg-canvas/95 backdrop-blur">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex flex-wrap items-center gap-3">
              <div>
                <label htmlFor="sticky-ticker-select" className="sr-only">
                  Pilih Emiten IDX
                </label>
                <select
                  id="sticky-ticker-select"
                  value={selectedTicker}
                  onChange={(e) => setSelectedTicker(e.target.value)}
                  className="h-9 rounded-lg border border-borderSubtle bg-elevated px-3 text-[13px] font-semibold text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-400"
                >
                  {stocks.length > 0 ? (
                    stocks.map((s) => (
                      <option key={s.ticker} value={s.ticker}>
                        {s.ticker} — {s.company_name}
                      </option>
                    ))
                  ) : (
                    <option value={selectedTicker}>{selectedTicker}</option>
                  )}
                </select>
              </div>

              {liveQuote ? (
                <div className="flex items-baseline gap-2.5 num-tabular">
                  <span className="text-lg font-bold text-slate-50">
                    Rp {liveQuote.last_price.toLocaleString("id-ID")}
                  </span>
                  <span
                    className={`text-xs font-semibold ${
                      (liveQuote.change_pct ?? 0) >= 0 ? "text-bullish" : "text-bearish"
                    }`}
                  >
                    {(liveQuote.change_pct ?? 0) >= 0 ? "+" : ""}
                    {(liveQuote.change_pct ?? 0).toFixed(2)}%
                  </span>
                </div>
              ) : (
                <span className="text-xs text-slate-400">Memuat kuotasi...</span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {overview?.ihsg && (
                <StatusPill tone={overview.ihsg.change_pct >= 0 ? "bullish" : "bearish"}>
                  <span className="num-tabular">
                    IHSG {overview.ihsg.last_price.toLocaleString("id-ID")} (
                    {overview.ihsg.change_pct >= 0 ? "+" : ""}
                    {overview.ihsg.change_pct}%)
                  </span>
                </StatusPill>
              )}
              <StatusPill
                tone={
                  healthError ? "bearish" : health?.status === "ok" ? "bullish" : "neutral"
                }
              >
                {healthLoading
                  ? "Server: ..."
                  : healthError
                  ? "Server: Offline"
                  : "Server: Sehat"}
              </StatusPill>
              <StatusPill tone="warning" title={streamMeta.description}>
                Stream: {streamMeta.label}
              </StatusPill>
              <StatusPill
                tone={wsTone}
                title={`WebSocket ${wsStatus} (percobaan ke-${reconnectAttempt})`}
              >
                WS: {wsStatus}
              </StatusPill>

              <div className="hidden items-center gap-1 rounded-lg border border-borderSubtle bg-elevated p-0.5 sm:flex">
                <Button
                  variant={wsMode === "simulated" ? "primary" : "ghost"}
                  className="h-7 px-2"
                  onClick={() => setWsMode("simulated")}
                >
                  Simulasi
                </Button>
                <Button
                  variant={wsMode === "delayed" ? "primary" : "ghost"}
                  className="h-7 px-2"
                  onClick={() => setWsMode("delayed")}
                >
                  Tertunda
                </Button>
              </div>
            </div>
          </div>
        </header>

        {/* Global Backend Error */}
        <main className="mx-auto w-full max-w-7xl flex-1 space-y-5 px-4 py-5 sm:px-6 sm:py-6">
          {healthError && (
            <ErrorBanner
              message={healthError}
              kind={healthErrorKind}
              onRetry={() => {
                retryHealth();
                retryStocks();
                manualReconnect();
              }}
              actionLabel="Hubungkan Ulang"
            />
          )}
          {children}
        </main>
      </div>

      {/* Mobile Bottom Navigation (< 768px) */}
      <nav
        aria-label="Navigasi Mobile"
        className="fixed bottom-0 left-0 right-0 z-30 flex overflow-x-auto border-t border-borderSubtle bg-surface/95 px-2 py-1.5 backdrop-blur md:hidden"
      >
        {NAV_ITEMS.map((item) => {
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={withTicker(item.href)}
              className={`flex min-w-[68px] flex-1 flex-col items-center justify-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium ${
                active ? "text-sky-400" : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {item.icon}
              <span className="truncate">{item.shortLabel}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
