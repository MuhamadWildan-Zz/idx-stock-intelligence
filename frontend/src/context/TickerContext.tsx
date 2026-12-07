"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useApi } from "@/hooks/useApi";
import { type StreamConnectionStatus, useQuoteStream } from "@/hooks/useQuoteStream";
import type { ApiErrorKind } from "@/lib/api";
import type {
  HealthResponse,
  OverviewResponse,
  QuoteTick,
  StockItem,
  StocksListResponse,
} from "@/lib/types";

interface TickerContextValue {
  selectedTicker: string;
  setSelectedTicker: (ticker: string) => void;
  wsMode: "simulated" | "delayed";
  setWsMode: (mode: "simulated" | "delayed") => void;
  stocks: StockItem[];
  stocksLoading: boolean;
  stocksError: string | null;
  stocksErrorKind: ApiErrorKind | null;
  retryStocks: () => void;
  health: HealthResponse | null;
  healthLoading: boolean;
  healthError: string | null;
  healthErrorKind: ApiErrorKind | null;
  retryHealth: () => void;
  overview: OverviewResponse | null;
  overviewLoading: boolean;
  overviewError: string | null;
  retryOverview: () => void;
  liveQuote: QuoteTick | null;
  wsStatus: StreamConnectionStatus;
  reconnectAttempt: number;
  manualReconnect: () => void;
  refreshNonce: number;
  triggerDataRefresh: () => void;
}

const TickerContext = createContext<TickerContextValue | null>(null);

const STORAGE_KEY = "idx_selected_ticker";

export function TickerProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const urlTicker = searchParams.get("ticker")?.trim().toUpperCase();
  const [selectedTicker, setSelectedTickerState] = useState<string>(urlTicker || "BBCA");
  const [wsMode, setWsMode] = useState<"simulated" | "delayed">("simulated");
  const [refreshNonce, setRefreshNonce] = useState<number>(0);

  // Sync from URL ?ticker= or localStorage on initial load / navigation
  useEffect(() => {
    if (urlTicker) {
      setSelectedTickerState(urlTicker);
      try {
        localStorage.setItem(STORAGE_KEY, urlTicker);
      } catch {
        // Ignore storage unavailable
      }
      return;
    }
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved && saved !== selectedTicker) {
        setSelectedTickerState(saved);
      }
    } catch {
      // Ignore storage unavailable
    }
  }, [urlTicker, selectedTicker]);

  const setSelectedTicker = useCallback(
    (nextTicker: string) => {
      const clean = nextTicker.trim().toUpperCase();
      if (!clean) return;
      setSelectedTickerState(clean);
      try {
        localStorage.setItem(STORAGE_KEY, clean);
      } catch {
        // Ignore storage unavailable
      }
      const params = new URLSearchParams(searchParams.toString());
      params.set("ticker", clean);
      router.replace(`${pathname}?${params.toString()}`, { scroll: false });
    },
    [pathname, router, searchParams]
  );

  const healthApi = useApi<HealthResponse>("/health");
  const stocksApi = useApi<StocksListResponse>("/api/v1/market/stocks");
  const overviewApi = useApi<OverviewResponse>("/api/v1/market/overview");

  const {
    quote: liveQuote,
    status: wsStatus,
    reconnectAttempt,
    manualReconnect,
  } = useQuoteStream(selectedTicker, wsMode);

  const triggerDataRefresh = useCallback(() => {
    setRefreshNonce((n) => n + 1);
    overviewApi.retry();
  }, [overviewApi]);

  return (
    <TickerContext.Provider
      value={{
        selectedTicker,
        setSelectedTicker,
        wsMode,
        setWsMode,
        stocks: stocksApi.data?.stocks ?? [],
        stocksLoading: stocksApi.loading,
        stocksError: stocksApi.error,
        stocksErrorKind: stocksApi.errorKind,
        retryStocks: stocksApi.retry,
        health: healthApi.data,
        healthLoading: healthApi.loading,
        healthError: healthApi.error,
        healthErrorKind: healthApi.errorKind,
        retryHealth: healthApi.retry,
        overview: overviewApi.data,
        overviewLoading: overviewApi.loading,
        overviewError: overviewApi.error,
        retryOverview: overviewApi.retry,
        liveQuote,
        wsStatus,
        reconnectAttempt,
        manualReconnect,
        refreshNonce,
        triggerDataRefresh,
      }}
    >
      {children}
    </TickerContext.Provider>
  );
}

export function useTickerContext(): TickerContextValue {
  const ctx = useContext(TickerContext);
  if (!ctx) {
    throw new Error("useTickerContext must be used inside TickerProvider");
  }
  return ctx;
}
