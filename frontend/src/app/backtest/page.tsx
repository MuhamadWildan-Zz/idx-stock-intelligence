"use client";

import { BacktestPanel } from "@/components/panels/BacktestPanel";
import { useTickerContext } from "@/context/TickerContext";

export default function BacktestPage() {
  const { selectedTicker } = useTickerContext();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Backtesting &amp; Uji Overfitting — {selectedTicker}
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Simulasi strategi kronologis dengan biaya transaksi BEI dan evaluasi CSCV PBO.
        </p>
      </div>

      <BacktestPanel />
    </div>
  );
}
