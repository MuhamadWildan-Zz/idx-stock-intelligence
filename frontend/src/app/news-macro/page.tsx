"use client";

import { MacroPanel } from "@/components/panels/MacroPanel";
import { NewsPanel } from "@/components/panels/NewsPanel";
import { useTickerContext } from "@/context/TickerContext";

export default function NewsMacroPage() {
  const { selectedTicker } = useTickerContext();

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-50 sm:text-2xl">
          Berita NLP &amp; Sensitivitas Makro — {selectedTicker}
        </h1>
        <p className="mt-1 text-xs text-slate-400 sm:text-[13px]">
          Berita finansial terdeduplikasi dengan klasifikasi sentimen dwibahasa serta korelasi makroekonomi.
        </p>
      </div>

      <MacroPanel />
      <NewsPanel />
    </div>
  );
}
