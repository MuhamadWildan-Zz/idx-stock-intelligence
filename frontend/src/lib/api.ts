/**
 * Centralized typed API client distinguishing unreachable server errors from missing ticker data (404).
 */

export type ApiErrorKind = "NETWORK_ERROR" | "NOT_FOUND" | "SERVER_ERROR";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;

  constructor(message: string, kind: ApiErrorKind, status?: number) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
  }
}

export function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export function getWsBaseUrl(): string {
  return process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  let response: Response;

  try {
    response = await fetch(url, options);
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      "Server backend tidak dapat dihubungi. Pastikan FastAPI berjalan di port 8000.",
      "NETWORK_ERROR"
    );
  }

  let body: Record<string, unknown> | null = null;
  try {
    body = (await response.json()) as Record<string, unknown>;
  } catch {
    body = null;
  }

  if (!response.ok) {
    const detail =
      body && typeof body.detail === "string"
        ? body.detail
        : `Permintaan gagal (HTTP ${response.status})`;

    if (response.status === 404 || response.status === 400) {
      throw new ApiError(detail, "NOT_FOUND", response.status);
    }
    throw new ApiError(detail, "SERVER_ERROR", response.status);
  }

  return body as T;
}
