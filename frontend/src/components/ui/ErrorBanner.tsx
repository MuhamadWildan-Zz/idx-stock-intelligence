"use client";

import { AlertTriangle, RefreshCw, WifiOff } from "lucide-react";
import { Button } from "@/components/ui/Button";
import type { ApiErrorKind } from "@/lib/api";

interface ErrorBannerProps {
  message: string;
  kind?: ApiErrorKind | null;
  onRetry?: () => void;
  actionLabel?: string;
}

export function ErrorBanner({
  message,
  kind = "SERVER_ERROR",
  onRetry,
  actionLabel = "Coba Lagi",
}: ErrorBannerProps) {
  const isNetwork = kind === "NETWORK_ERROR";
  const isNotFound = kind === "NOT_FOUND";

  const toneClasses = isNotFound
    ? "border-borderSubtle bg-elevated text-slate-300"
    : "border-rose-500/40 bg-rose-500/10 text-rose-200";

  return (
    <div
      role="alert"
      className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-xs ${toneClasses}`}
    >
      <div className="flex items-start gap-2">
        {isNetwork ? (
          <WifiOff className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
        ) : (
          <AlertTriangle
            className={`mt-0.5 h-4 w-4 shrink-0 ${isNotFound ? "text-amber-400" : "text-rose-400"}`}
            aria-hidden="true"
          />
        )}
        <div>
          <p className="font-medium">
            {isNetwork
              ? "Server backend tidak dapat dihubungi"
              : isNotFound
              ? "Data belum tersedia untuk saham ini"
              : "Gagal memuat data"}
          </p>
          <p className="mt-0.5 text-slate-300">{message}</p>
        </div>
      </div>

      {onRetry && (
        <Button variant="secondary" onClick={onRetry} className="h-8 px-3">
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
