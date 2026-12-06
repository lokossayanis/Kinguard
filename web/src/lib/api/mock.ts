/**
 * Mock cases, used when KINGUARD_API_URL is not set (local work, the video, the demo
 * without a backend). The fixtures come from the real case engine run on the eval
 * scenarios (web/scripts/make_fixture.py), so they have the exact API shape.
 */
import type { ShareResult } from "./share";
import type { CaseDetail } from "./types";
import sendItBack from "./fixtures/send-it-back.json";
import taskScam from "./fixtures/task-scam.json";

const HOUR_MS = 3_600_000;

const CASES: Record<string, CaseDetail> = {
  demo: taskScam,
  "demo-send-back": sendItBack,
};

export function mockSharedCase(token: string): ShareResult {
  if (token === "demo-expired") return { kind: "expired" };
  const found = CASES[token];
  if (!found) return { kind: "not_found" };
  // As if the alert left two hours ago: 70 h remain of the 72 h validity.
  const expiresAt = new Date(Date.now() + 70 * HOUR_MS).toISOString();
  return {
    kind: "ok",
    share: { case: found, expires_at: expiresAt, time_zone: "Africa/Porto-Novo" },
  };
}
