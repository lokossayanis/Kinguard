/**
 * `POST /reports` from the witness's browser (#67). This is the one call made from client
 * code: it must go straight from the witness's phone to the API, so the per-IP rate limit
 * sees each witness, not this web server (backend/README.md, "Known limits").
 *
 * The report waits in local storage until the API accepts it: a witness on a bad 3G link
 * must never lose a report because the page reloaded. `client_report_id` makes every retry
 * safe; the server answers 200 instead of 201 for a report it already has.
 */
import type { ApiErrorBody, ReportIn, ReportOut } from "./types";

const TIMEOUT_MS = 12_000;
const CLIENT_ID_KEY = "kinguard.client_id";
const PENDING_KEY = "kinguard.pending_report";

export type SendResult =
  | { kind: "ok"; out: ReportOut }
  /** Not sent: no network, timeout or server error. Kept for a retry. */
  | { kind: "offline" }
  /** 429: too many reports from this phone or this network. Kept for a retry. */
  | { kind: "rate_limited"; retryAfterS: number | null }
  /** 4xx: the API will never accept this report as it is. Dropped. */
  | { kind: "rejected"; code: string };

/**
 * One random id per browser, drawn once (backend `client_id`, 16 to 64 of [A-Za-z0-9_-]).
 * The server only stores a keyed hash of it. Clearing site data makes a new witness: the
 * backend weighs web witnesses accordingly.
 */
export function clientId(): string {
  try {
    const known = localStorage.getItem(CLIENT_ID_KEY);
    if (known && /^[A-Za-z0-9_-]{16,64}$/.test(known)) return known;
    const fresh = randomToken(24);
    localStorage.setItem(CLIENT_ID_KEY, fresh);
    return fresh;
  } catch {
    // Private mode with storage blocked: a per-page id still prevents double counting
    // of retries, which is what matters most.
    return randomToken(24);
  }
}

export function newReportId(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  // randomUUID needs a secure context; geolocation does too, but keep the fallback cheap.
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6]! & 0x0f) | 0x40;
  b[8] = (b[8]! & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

function randomToken(bytes: number): string {
  const raw = crypto.getRandomValues(new Uint8Array(bytes));
  return btoa(String.fromCharCode(...raw)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function savePending(report: ReportIn): void {
  try {
    localStorage.setItem(PENDING_KEY, JSON.stringify({ report, savedAt: Date.now() }));
  } catch {
    /* storage full or blocked: the report stays in memory while the page is open */
  }
}

/** A report that left this page but was never accepted. Older than 1 h: dropped, stale. */
export function loadPending(): ReportIn | null {
  try {
    const raw = localStorage.getItem(PENDING_KEY);
    if (!raw) return null;
    const { report, savedAt } = JSON.parse(raw) as { report: ReportIn; savedAt: number };
    if (Date.now() - savedAt > 3_600_000) {
      clearPending();
      return null;
    }
    return report;
  } catch {
    return null;
  }
}

export function clearPending(): void {
  try {
    localStorage.removeItem(PENDING_KEY);
  } catch {
    /* nothing to clear */
  }
}

/**
 * Sends a report. `apiBase` null means demo mode (no API configured): the answer is
 * simulated so the page can be shown without a backend, and says so on screen.
 */
export async function sendReport(apiBase: string | null, report: ReportIn): Promise<SendResult> {
  if (!apiBase) return demoAnswer(report);
  let response: Response;
  try {
    response = await fetch(`${apiBase}/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(report),
      // Nothing of this page is sent along: no cookie, no referrer with a path.
      credentials: "omit",
      referrerPolicy: "no-referrer",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    return { kind: "offline" };
  }
  if (response.ok) return { kind: "ok", out: (await response.json()) as ReportOut };
  if (response.status === 429) {
    const after = Number(response.headers.get("Retry-After"));
    return { kind: "rate_limited", retryAfterS: Number.isFinite(after) && after > 0 ? after : null };
  }
  if (response.status >= 500 || response.status === 408) return { kind: "offline" };
  let code = `HTTP_${response.status}`;
  try {
    code = ((await response.json()) as ApiErrorBody).error?.code ?? code;
  } catch {
    /* no envelope (proxy page): keep the status */
  }
  return { kind: "rejected", code };
}

function demoAnswer(report: ReportIn): SendResult {
  return {
    kind: "ok",
    out: {
      report_id: `demo_${report.client_report_id.slice(0, 8)}`,
      incident_id: "inc_demo",
      incident_state: "reported",
      confirmations: 1,
    },
  };
}
