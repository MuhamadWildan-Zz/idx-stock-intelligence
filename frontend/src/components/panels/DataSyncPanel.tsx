"use client";

import { useState } from "react";
import { Database, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { useTickerContext } from "@/context/TickerContext";
import { ApiError, type ApiErrorKind, apiRequest } from "@/lib/api";

export function DataSyncPanel() {
  const { selectedTicker, triggerDataRefresh } = useTickerContext();
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [actionError, setActionError] = useState<{ message: string; kind: ApiErrorKind } | null>(null);

  const encTicker = encodeURIComponent(selectedTicker);

  const runPost = async (label: string, path: string) => {
    setBusyAction(label);
    setActionSuccess(null);
    setActionError(null);
    try {
      await apiRequest<Record<string, unknown>>(path, { method: "POST" });
      setActionSuccess(`${label} selesai.`);
      triggerDataRefresh();
    } catch (err) {
      if (err instanceof ApiError) {
        setActionError({ message: err.message, kind: err.kind });
      } else {
        setActionError({
          message: err instanceof Error ? err.message : `${label} gagal.`,
          kind: "SERVER_ERROR",
        });
      }
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <Card title={`Sinkronisasi Data — ${selectedTicker}`} icon={<Database className="h-4 w-4" />}>
      <div className="space-y-3">
        <Button
          variant="primary"
          className="w-full"
          onClick={() =>
            runPost(
              "Perbarui Data Harga",
              `/api/v1/market/ingest/${encTicker}?timeframe=1d&period=1y`
            )
          }
          disabled={busyAction !== null}
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${busyAction === "Perbarui Data Harga" ? "animate-spin" : ""}`}
          />
          {busyAction === "Perbarui Data Harga" ? "Memperbarui Harga..." : "Perbarui Data Harga"}
        </Button>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Button
            variant="secondary"
            onClick={() => runPost("Perbarui IHSG", "/api/v1/market/ingest/%5EJKSE?timeframe=1d&period=1y")}
            disabled={busyAction !== null}
            title="Unduh data historis Indeks Harga Saham Gabungan (^JKSE)"
          >
            {busyAction === "Perbarui IHSG" ? "IHSG..." : "IHSG (^JKSE)"}
          </Button>
          <Button
            variant="secondary"
            onClick={() => runPost("Latih Model AI", `/api/v1/predictions/train/${encTicker}?horizon=1d`)}
            disabled={busyAction !== null}
          >
            {busyAction === "Latih Model AI" ? "Melatih..." : "Latih AI"}
          </Button>
          <Button
            variant="secondary"
            onClick={() => runPost("Perbarui Fundamental", `/api/v1/fundamentals/ingest/${encTicker}`)}
            disabled={busyAction !== null}
          >
            {busyAction === "Perbarui Fundamental" ? "Memuat..." : "Fundamental"}
          </Button>
          <Button
            variant="secondary"
            onClick={() => runPost("Periksa Peringatan", `/api/v1/alerts/evaluate/${encTicker}`)}
            disabled={busyAction !== null}
          >
            {busyAction === "Periksa Peringatan" ? "Cek..." : "Cek Alert"}
          </Button>
        </div>

        {actionSuccess && <p className="text-xs text-emerald-300">{actionSuccess}</p>}
        {actionError && <ErrorBanner message={actionError.message} kind={actionError.kind} />}
      </div>
    </Card>
  );
}
