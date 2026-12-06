/**
 * The only door to the KinGuard API. Server-side only: the case page renders on the
 * server, so the token never goes through client JavaScript and the API origin never
 * needs CORS for this site.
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

export async function apiGet<T>(path: string): Promise<T> {
  const base = apiBaseUrl();
  if (!base) throw new RequestError(0, "NOT_CONFIGURED", "KINGUARD_API_URL is not set");
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      headers: { Accept: "application/json" },
      // A case changes while the scam goes on; a cached copy would show a stale stage.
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
