"use client";

import { useState } from "react";
import { Play } from "lucide-react";
import EquityCurveChart from "@/components/EquityCurveChart";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { Skeleton } from "@/components/ui/Skeleton";
import { Tooltip } from "@/components/ui/Tooltip";
import { useTickerContext } from "@/context/TickerContext";
import { ApiError, type ApiErrorKind, apiRequest } from "@/lib/api";
import { BACKTEST_STRATEGY_LABELS, PBO_TOOLTIP, RISK_LEVEL_LABELS } from "@/lib/labels";
import type { BacktestResponse } from "@/lib/types";

const STRATEGY_KEYS = Object.keys(BACKTEST_STRATEGY_LABELS);

export function BacktestPanel() {
  const { selectedTicker } = useTickerContext();
  const [btStrategy, setBtStrategy] = useState<string>("TECHNICAL_CONSENSUS");
  const [backtest, setBacktest] = useState<BacktestResponse | null>(null);
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<{ message: string; kind: ApiErrorKind } | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const runBacktestUi = async () => {
    setRunning(true);
    setError(null);
    setStatusMsg(null);
    try {
      const data = await apiRequest<BacktestResponse>("/api/v1/backtest/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ticker: selectedTicker,
          strategy_name: btStrategy,
          compute_pbo: true,
        }),
      });
      setBacktest(data);
      const stratName = BACKTEST_STRATEGY_LABELS[btStrategy]?.label ?? btStrategy;
      setStatusMsg(`Simulasi ${stratName} selesai (${data.metrics.num_trades} transaksi).`);
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ message: err.message, kind: err.kind });
      } else {
        setError({
          message: err instanceof Error ? err.message : "Simulasi strategi gagal.",
          kind: "SERVER_ERROR",
        });
      }
    } finally {
      setRunning(false);
    }
  };

  return (
    <Card
      title={`Simulasi Strategi & Uji Overfitting — ${selectedTicker}`}
      subtitle="Termasuk fee beli 0,15%, fee+pajak jual 0,25%, spread, slippage, lot 100, dan fraksi tick BEI"
      icon={<Play className="h-4 w-4" />}
      action={
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="bt-strategy" className="sr-only">
            Pilih Strategi Simulasi
          </label>
          <select
            id="bt-strategy"
            value={btStrategy}
            onChange={(e) => setBtStrategy(e.target.value)}
            className="h-9 rounded-lg border border-borderSubtle bg-elevated px-2.5 text-xs text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-400"
          >
            {STRATEGY_KEYS.map((key) => (
              <option key={key} value={key}>
                {BACKTEST_STRATEGY_LABELS[key]?.label ?? key}
              </option>
            ))}
          </select>
          <Tooltip
            text={BACKTEST_STRATEGY_LABELS[btStrategy]?.description ?? ""}
            label="Penjelasan strategi simulasi"
          />
          <Button variant="primary" onClick={runBacktestUi} disabled={running}>
            <Play className="h-3.5 w-3.5" />
            {running ? "Menjalankan..." : "Jalankan Simulasi"}
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        {statusMsg && <p className="text-xs text-emerald-300">{statusMsg}</p>}
        {error && <ErrorBanner message={error.message} kind={error.kind} onRetry={runBacktestUi} />}

        {running ? (
          <Skeleton className="h-48 w-full" />
        ) : (
          <EquityCurveChart data={backtest?.equity_curve ?? []} />
        )}

        {backtest && (
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4 lg:grid-cols-8">
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">Total Return</p>
              <p
                className={`mt-1 text-sm font-bold num-tabular ${
                  backtest.metrics.total_return_pct >= 0 ? "text-bullish" : "text-bearish"
                }`}
              >
                {backtest.metrics.total_return_pct}%
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">CAGR</p>
              <p className="mt-1 text-sm font-bold text-slate-50 num-tabular">
                {backtest.metrics.cagr_pct}%
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">Max Drawdown</p>
              <p className="mt-1 text-sm font-bold text-bearish num-tabular">
                {backtest.metrics.max_drawdown_pct}%
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">Sharpe / Sortino</p>
              <p className="mt-1 text-sm font-bold text-slate-50 num-tabular">
                {backtest.metrics.sharpe_ratio} / {backtest.metrics.sortino_ratio}
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">Win Rate</p>
              <p className="mt-1 text-sm font-bold text-slate-50 num-tabular">
                {backtest.metrics.win_rate_pct}%
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">Transaksi</p>
              <p className="mt-1 text-sm font-bold text-slate-50 num-tabular">
                {backtest.metrics.num_trades}
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <p className="text-xs text-slate-400">Total Biaya</p>
              <p className="mt-1 text-sm font-bold text-amber-300 num-tabular">
                Rp {Math.round(backtest.metrics.total_tx_cost_idr).toLocaleString("id-ID")}
              </p>
            </div>
            <div className="rounded-lg border border-borderSubtle bg-elevated p-2.5">
              <div className="flex items-center gap-1">
                <p className="text-xs text-slate-400">Risiko Overfit</p>
                <Tooltip text={PBO_TOOLTIP} label="Penjelasan PBO" />
              </div>
              <p className="mt-1 text-sm font-bold text-sky-300 num-tabular">
                {RISK_LEVEL_LABELS[backtest.overfitting_analysis.overfitting_risk] ??
                  backtest.overfitting_analysis.overfitting_risk}
                {backtest.overfitting_analysis.pbo_score !== null
                  ? ` (${(backtest.overfitting_analysis.pbo_score * 100).toFixed(0)}%)`
                  : ""}
              </p>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
