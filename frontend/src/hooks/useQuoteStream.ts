"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getWsBaseUrl } from "@/lib/api";
import type { QuoteTick } from "@/lib/types";

export type StreamConnectionStatus = "LIVE" | "RECONNECTING" | "OFFLINE";

interface UseQuoteStreamResult {
  quote: QuoteTick | null;
  status: StreamConnectionStatus;
  reconnectAttempt: number;
  manualReconnect: () => void;
}

const MAX_BACKOFF_MS = 30_000;

export function useQuoteStream(
  ticker: string,
  mode: "simulated" | "delayed"
): UseQuoteStreamResult {
  const [quote, setQuote] = useState<QuoteTick | null>(null);
  const [status, setStatus] = useState<StreamConnectionStatus>("RECONNECTING");
  const [reconnectAttempt, setReconnectAttempt] = useState<number>(0);
  const [manualNonce, setManualNonce] = useState<number>(0);

  const attemptRef = useRef<number>(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const manualReconnect = useCallback(() => {
    attemptRef.current = 0;
    setReconnectAttempt(0);
    setManualNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    let isDisposed = false;
    let activeWs: WebSocket | null = null;
    setQuote(null);
    setStatus("RECONNECTING");

    const connect = () => {
      if (isDisposed) return;

      const url = `${getWsBaseUrl()}/ws/market/${encodeURIComponent(ticker)}?mode=${mode}`;
      const ws = new WebSocket(url);
      activeWs = ws;

      ws.onopen = () => {
        if (isDisposed) {
          ws.close();
          return;
        }
        attemptRef.current = 0;
        setReconnectAttempt(0);
        setStatus("LIVE");
      };

      ws.onmessage = (event) => {
        if (isDisposed) return;
        try {
          const parsed = JSON.parse(event.data) as QuoteTick;
          setQuote(parsed);
          setStatus("LIVE");
        } catch {
          // Abaikan pesan yang tidak valid
        }
      };

      ws.onerror = () => {
        if (!isDisposed && ws.readyState === WebSocket.OPEN) {
          ws.close();
        }
      };

      ws.onclose = () => {
        if (isDisposed) return;
        const nextAttempt = attemptRef.current + 1;
        attemptRef.current = nextAttempt;
        setReconnectAttempt(nextAttempt);
        setStatus(nextAttempt >= 3 ? "OFFLINE" : "RECONNECTING");

        const delayMs = Math.min(1000 * Math.pow(2, nextAttempt - 1), MAX_BACKOFF_MS);
        timerRef.current = setTimeout(() => {
          if (!isDisposed) {
            setStatus("RECONNECTING");
            connect();
          }
        }, delayMs);
      };
    };

    connect();

    return () => {
      isDisposed = true;
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (activeWs) {
        activeWs.onopen = null;
        activeWs.onmessage = null;
        activeWs.onerror = null;
        activeWs.onclose = null;
        activeWs.close();
      }
    };
  }, [ticker, mode, manualNonce]);

  return { quote, status, reconnectAttempt, manualReconnect };
}
