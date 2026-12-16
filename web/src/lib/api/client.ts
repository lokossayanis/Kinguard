/**
 * The door to the KinGuard API for server code: pages render on the server, so tokens
 * never go through client JavaScript. The one exception is `POST /reports` from the
 * witness's browser (reports.ts), which needs the API to allow this site's origin (CORS).
 */
import type { ApiErrorBody } from "./types";

const TIMEOUT_MS = 8000;

export class RequestError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "RequestError";
  }
}

export function apiBaseUrl(): string | null {
  const url = process.env.KINGUARD_API_URL?.trim();
  return url ? url.replace(/\/+$/, "") : null;
}

/**
 * The API address as the witness's browser must reach it (the PWA posts reports from the
 * phone itself). Defaults to KINGUARD_API_URL when the server and the browsers see the API
 * at the same address. Null: demo mode.
 */
export function publicApiBaseUrl(): string | null {
  const url = process.env.KINGUARD_PUBLIC_API_URL?.trim() || process.env.KINGUARD_API_URL?.trim();
  return url ? url.replace(/\/+$/, "") : null;
}

export async function apiGet<T>(path: string, token?: string): Promise<T> {
  return apiCall<T>("GET", path, { token });
}

/**
 * One API call from the server. `token`: a device token (dispatch console), sent as a
 * Bearer header and never logged. Throws RequestError on any failure.
 */
export async function apiCall<T>(
  method: "GET" | "POST" | "DELETE",
  path: string,
  { token, body }: { token?: string; body?: unknown } = {},
): Promise<T> {
  const base = apiBaseUrl();
  if (!base) throw new RequestError(0, "NOT_CONFIGURED", "KINGUARD_API_URL is not set");
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      // An incident changes by the minute; a cached copy would show a stale state.
      cache: "no-store",
      // On a slow link a hung request would keep the page blank: fail and say so.
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (cause) {
    const timeout = cause instanceof DOMException && cause.name === "TimeoutError";
    throw new RequestError(0, timeout ? "TIMEOUT" : "NETWORK_ERROR", String(cause));
  }
  // Branch on the status first: a gateway 502 or a framework 404 has no error envelope.
  if (!response.ok) {
    throw new RequestError(response.status, await errorCode(response), response.statusText);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

async function errorCode(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiErrorBody;
    return body.error?.code ?? `HTTP_${response.status}`;
  } catch {
    return `HTTP_${response.status}`;
  }
}
