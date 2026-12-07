"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, ApiErrorKind, apiRequest } from "@/lib/api";

export interface UseApiResult<T> {
  data: T | null;
  error: string | null;
  errorKind: ApiErrorKind | null;
  loading: boolean;
  retry: () => void;
}

export function useApi<T>(path: string | null): UseApiResult<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [errorKind, setErrorKind] = useState<ApiErrorKind | null>(null);
  const [loading, setLoading] = useState<boolean>(Boolean(path));
  const [reloadNonce, setReloadNonce] = useState<number>(0);

  const retry = useCallback(() => {
    setReloadNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!path) {
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setErrorKind(null);

    apiRequest<T>(path, { signal: controller.signal })
      .then((res) => {
        if (!controller.signal.aborted) {
          setData(res);
          setError(null);
          setErrorKind(null);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        if (!controller.signal.aborted) {
          setData(null);
          if (err instanceof ApiError) {
            setError(err.message);
            setErrorKind(err.kind);
          } else {
            setError(err instanceof Error ? err.message : "Terjadi kesalahan tidak terduga.");
            setErrorKind("SERVER_ERROR");
          }
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => {
      controller.abort();
    };
  }, [path, reloadNonce]);

  return { data, error, errorKind, loading, retry };
}
