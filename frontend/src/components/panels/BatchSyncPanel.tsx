"use client";

import { useRef, useState } from "react";
import { DownloadCloud, Square } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useTickerContext } from "@/context/TickerContext";
import { ApiError, apiRequest } from "@/lib/api";

const CONCURRENCY_LIMIT = 2;

export function BatchSyncPanel() {
  const { stocks, triggerDataRefresh } = useTickerContext();
  const [running, setRunning] = useState<boolean>(false);
  const [completed, setCompleted] = useState<number>(0);
  const [total, setTotal] = useState<number>(0);
  const [failedTickers, setFailedTickers] = useState<string[]>([]);
  const [cancelled, setCancelled] = useState<boolean>(false);

  const cancelRef = useRef<boolean>(false);
  const abortControllersRef = useRef<AbortController[]>([]);

  const handleSyncAll = async () => {
    if (stocks.length === 0) return;
    cancelRef.current = false;
    abortControllersRef.current = [];
    setCancelled(false);
    setRunning(true);
    setCompleted(0);
    setTotal(stocks.length);
    setFailedTickers([]);

    const queue = [...stocks];
    let doneCount = 0;

    const worker = async () => {
      while (queue.length > 0 && !cancelRef.current) {
        const item = queue.shift();
        if (!item) break;

        const controller = new AbortController();
        abortControllersRef.current.push(controller);
        try {
          await apiRequest<Record<string, unknown>>(
            `/api/v1/market/ingest/${encodeURIComponent(item.ticker)}?timeframe=1d&period=1y`,
            { method: "POST", signal: controller.signal }
          );
        } catch (err) {
          if (!(err instanceof DOMException && err.name === "AbortError")) {
            const label =
              err instanceof ApiError ? `${item.ticker} (${err.message})` : item.ticker;
            setFailedTickers((prev) => [...prev, label]);
          }
        } finally {
          doneCount += 1;
          setCompleted(doneCount);
        }
      }
    };

    const workers = Array.from({ length: Math.min(CONCURRENCY_LIMIT, stocks.length) }, () =>
      worker()
    );
    await Promise.all(workers);

    setRunning(false);
    triggerDataRefresh();
  };

  const handleCancel = () => {
    cancelRef.current = true;
    setCancelled(true);
    abortControllersRef.current.forEach((c) => c.abort());
  };

  const pct = total > 0 ? Math.round((completed / total) * 100) : 0;

  return (
    <Card
      title="Sinkronisasi Massal Saham Pilihan (LQ45 / Universe IDX)"
      subtitle={`Mengunduh data harga 1 tahun seluruh daftar saham secara bertahap (maks. ${CONCURRENCY_LIMIT} paralel).`}
      icon={<DownloadCloud className="h-4 w-4" />}
      action={
        running ? (
          <Button variant="danger" onClick={handleCancel}>
            <Square className="h-3.5 w-3.5" />
            Batalkan
          </Button>
        ) : (
          <Button variant="primary" onClick={handleSyncAll} disabled={stocks.length === 0}>
            <DownloadCloud className="h-3.5 w-3.5" />
            Sync Semua Saham ({stocks.length})
          </Button>
        )
      }
    >
      <div className="space-y-3 text-xs">
        {total > 0 ? (
          <>
            <div className="flex justify-between text-slate-300 num-tabular">
              <span>
                {completed}/{total} saham selesai ({pct}%)
                {cancelled ? " — Dibatalkan" : ""}
              </span>
              {failedTickers.length > 0 && (
                <span className="text-rose-300">{failedTickers.length} gagal</span>
              )}
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-elevated">
              <div
                className="h-full rounded-full bg-accent transition-all"
                style={{ width: `${pct}%` }}
              />
            </div>
            {failedTickers.length > 0 && (
              <p className="text-rose-300">
                Gagal pada: {failedTickers.slice(0, 5).join(", ")}
                {failedTickers.length > 5 ? ` (+${failedTickers.length - 5} lainnya)` : ""}
              </p>
            )}
          </>
        ) : (
          <p className="text-slate-400">
            Gunakan fitur ini agar Pemindai Saham (Screener) dan Keluasan Pasar langsung terisi untuk seluruh emiten terdaftar.
          </p>
        )}
      </div>
    </Card>
  );
}
