/** Buyer view calls (#70). Server only: every call carries the fleet console's token. */
import "server-only";
import { apiBaseUrl, apiCall, RequestError } from "./client";
import { mockFleetReport } from "./fleetMock";
import type { FleetReport } from "./types";

export type FleetResult =
  | { kind: "ok"; report: FleetReport; demo: boolean }
  | { kind: "signed_out" | "not_buyer" | "unavailable" };

export function fleetDemoMode(): boolean {
  return apiBaseUrl() === null;
}

export async function loadFleet(token: string | null, from: string, to: string): Promise<FleetResult> {
  if (fleetDemoMode()) return { kind: "ok", report: mockFleetReport(from, to), demo: true };
  if (!token) return { kind: "signed_out" };
  try {
    const query = new URLSearchParams({ from, to }).toString();
    const report = await apiCall<FleetReport>("GET", `/fleet/incidents?${query}`, { token });
    return { kind: "ok", report, demo: false };
  } catch (error) {
    if (error instanceof RequestError) {
      if (error.status === 401) return { kind: "signed_out" };
      if (error.status === 403) return { kind: "not_buyer" };
      console.error("fleet API call failed", error.status, error.code);
    } else console.error("fleet API call failed", error);
    return { kind: "unavailable" };
  }
}
