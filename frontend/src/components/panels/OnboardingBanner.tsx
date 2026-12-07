"use client";

import { useState } from "react";
import { CheckCircle2, Play, RefreshCw, Sparkles, XCircle } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useTickerContext } from "@/context/TickerContext";
import { ApiError, apiRequest } from "@/lib/api";

interface PipelineStep {
  id: string;
  label: string;
  path: string;
}

type StepStatus = "pending" | "running" | "done" | "error";

export function OnboardingPipelineCard() {
  const { selectedTicker, triggerDataRefresh } = useTickerContext();
  const enc = encodeURIComponent(selectedTicker);

  const steps: PipelineStep[] = [
    {
      id: "ohlcv",
      label: `Mengambil data harga ${selectedTicker} (1 tahun)`,
      path: `/api/v1/market/ingest/${enc}?timeframe=1d&period=1y`,
    },
    {
      id: "ihsg",
      label: "Mengambil data indeks IHSG (^JKSE)",
      path: "/api/v1/market/ingest/%5EJKSE?timeframe=1d&period=1y",
    },
    {
      id: "fundamental",
      label: `Mengambil laporan fundamental ${selectedTicker}`,
      path: `/api/v1/fundamentals/ingest/${enc}`,
    },
    {
      id: "news",
      label: "Mengumpulkan berita RSS & analisis sentimen",
      path: "/api/v1/news/ingest",
    },
  ];

  const [statuses, setStatuses] = useState<Record<string, StepStatus>>({});
  const [stepErrors, setStepErrors] = useState<Record<string, string>>({});
  const [activeIdx, setActiveIdx] = useState<number | null>(null);
  const [running, setRunning] = useState<boolean>(false);

  const executeFrom = async (startIndex: number) => {
    setRunning(true);
    for (let i = startIndex; i < steps.length; i++) {
      const st = steps[i];
      setActiveIdx(i);
      setStatuses((prev) => ({ ...prev, [st.id]: "running" }));
      setStepErrors((prev) => {
        const next = { ...prev };
        delete next[st.id];
        return next;
      });

      try {
        await apiRequest<Record<string, unknown>>(st.path, { method: "POST" });
        setStatuses((prev) => ({ ...prev, [st.id]: "done" }));
      } catch (err) {
        const msg =
          err instanceof ApiError
            ? err.message
            : err instanceof Error
            ? err.message
            : "Langkah gagal dijalankan.";
        setStatuses((prev) => ({ ...prev, [st.id]: "error" }));
        setStepErrors((prev) => ({ ...prev, [st.id]: msg }));
        setRunning(false);
        return;
      }
    }
    setActiveIdx(null);
    setRunning(false);
    triggerDataRefresh();
  };

  const completedCount = steps.filter((s) => statuses[s.id] === "done").length;
  const failedStepIndex = steps.findIndex((s) => statuses[s.id] === "error");

  return (
    <Card
      title={`Persiapan Data Cepat — ${selectedTicker}`}
      subtitle="Jalankan seluruh pengumpulan data dasar dalam satu klik tanpa menekan tombol teknis satu per satu."
      icon={<Sparkles className="h-4 w-4" />}
      action={
        <Button variant="primary" onClick={() => executeFrom(0)} disabled={running}>
          {running ? (
            <>
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              {`${(activeIdx ?? 0) + 1}/${steps.length}: Memproses...`}
            </>
          ) : (
            <>
              <Play className="h-3.5 w-3.5" />
              Siapkan Data &amp; Analisis Saham Ini
            </>
          )}
        </Button>
      }
    >
      {(Object.keys(statuses).length > 0 || running) && (
        <div className="space-y-2.5 text-xs">
          <div className="flex items-center justify-between text-slate-300 num-tabular">
            <span>
              Progres Pipeline: {completedCount}/{steps.length} langkah selesai
            </span>
            {activeIdx !== null && running && (
              <span className="text-sky-300">
                {activeIdx + 1}/{steps.length}: {steps[activeIdx].label}…
              </span>
            )}
          </div>

          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((st, idx) => {
              const stStatus = statuses[st.id] ?? "pending";
              return (
                <div
                  key={st.id}
                  className="rounded-lg border border-borderSubtle bg-elevated p-2.5"
                >
                  <div className="flex items-center gap-2">
                    {stStatus === "done" ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-bullish" />
                    ) : stStatus === "error" ? (
                      <XCircle className="h-4 w-4 shrink-0 text-bearish" />
                    ) : stStatus === "running" ? (
                      <RefreshCw className="h-4 w-4 shrink-0 animate-spin text-sky-400" />
                    ) : (
                      <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-slate-600 text-xs text-slate-400">
                        {idx + 1}
                      </span>
                    )}
                    <span className="font-medium text-slate-200">{st.label}</span>
                  </div>
                  {stepErrors[st.id] && (
                    <p className="mt-1.5 text-xs text-rose-300">{stepErrors[st.id]}</p>
                  )}
                </div>
              );
            })}
          </div>

          {failedStepIndex !== -1 && !running && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button variant="primary" onClick={() => executeFrom(failedStepIndex)}>
                Ulangi Langkah {failedStepIndex + 1}
              </Button>
              {failedStepIndex + 1 < steps.length && (
                <Button variant="secondary" onClick={() => executeFrom(failedStepIndex + 1)}>
                  Lewati &amp; Lanjutkan Langkah {failedStepIndex + 2}
                </Button>
              )}
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
