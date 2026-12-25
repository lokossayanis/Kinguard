/** Dispatch console calls (#66). Server only: every call carries the console's token. */
import "server-only";
import { apiCall, RequestError } from "./client";
import type { CrewState, DismissReason, Incident, PairOut, Unit } from "./types";

export interface Board {
  incidents: Incident[];
  units: Unit[];
  /** When this web server received it (ms since epoch): "updated 4 s ago". */
  fetchedAt: number;
}

/** Why the console cannot show the board, in the words the page needs. */
export type BoardProblem = "signed_out" | "not_dispatcher" | "unavailable";

export type BoardResult = { kind: "ok"; board: Board } | { kind: BoardProblem };

export async function loadBoard(token: string): Promise<BoardResult> {
  try {
    const [incidents, units] = await Promise.all([
      apiCall<{ incidents: Incident[] }>("GET", "/incidents?state=open", { token }),
      apiCall<{ units: Unit[] }>("GET", "/units", { token }),
    ]);
    return { kind: "ok", board: { incidents: incidents.incidents, units: units.units, fetchedAt: Date.now() } };
  } catch (error) {
    return { kind: problemOf(error) };
  }
}

export type Action =
  | { kind: "confirm" }
  | { kind: "dismiss"; reason: DismissReason }
  | { kind: "assign"; unitId: string }
  | { kind: "state"; state: CrewState };

export type ActionResult =
  | { kind: "ok"; incident: Incident }
  /** 409: the incident moved on (another dispatcher, a crew); the board refreshes. */
  | { kind: "conflict" }
  | { kind: BoardProblem };

const INCIDENT_ID = /^inc_[0-9a-f]{16}$/;
const UNIT_ID = /^[a-z0-9_-]{1,40}$/;

export async function act(token: string, incidentId: string, action: Action): Promise<ActionResult> {
  // Ids come from the browser: check their shape before they reach a URL.
  if (!INCIDENT_ID.test(incidentId)) return { kind: "conflict" };
  if (action.kind === "assign" && !UNIT_ID.test(action.unitId)) return { kind: "conflict" };
  const path = `/incidents/${incidentId}`;
  try {
    const incident = await (action.kind === "confirm"
      ? apiCall<Incident>("POST", `${path}/confirm`, { token })
      : action.kind === "dismiss"
        ? apiCall<Incident>("POST", `${path}/dismiss`, { token, body: { reason: action.reason } })
        : action.kind === "assign"
          ? apiCall<Incident>("POST", `${path}/assign`, { token, body: { unit_id: action.unitId } })
          : apiCall<Incident>("POST", `${path}/state`, { token, body: { state: action.state } }));
    return { kind: "ok", incident };
  } catch (error) {
    if (error instanceof RequestError && (error.status === 409 || error.status === 404 || error.status === 422)) {
      return { kind: "conflict" };
    }
    return { kind: problemOf(error) };
  }
}

export type FacilityLinkResult = { kind: "ok"; path: string; expiresAt: string } | { kind: "conflict" } | { kind: BoardProblem };

/** Signed, read-only pre-alert sheet for the receiving facility (#68), valid 72 h. */
export async function facilityLink(token: string, incidentId: string): Promise<FacilityLinkResult> {
  if (!INCIDENT_ID.test(incidentId)) return { kind: "conflict" };
  try {
    const link = await apiCall<{ path: string; expires_at: string }>("POST", `/incidents/${incidentId}/share`, {
      token,
      body: { audience: "facility" },
    });
    return { kind: "ok", path: link.path, expiresAt: link.expires_at };
  } catch (error) {
    if (error instanceof RequestError && (error.status === 404 || error.status === 422)) return { kind: "conflict" };
    return { kind: problemOf(error) };
  }
}

export type PairResult = { kind: "ok"; pair: PairOut } | { kind: "bad_code" } | { kind: "rate_limited" } | { kind: "unavailable" };

/** Pairs this browser as a console with a one-time code from the admin. */
export async function pairConsole(code: string, locale: string): Promise<PairResult> {
  try {
    const pair = await apiCall<PairOut>("POST", "/pair", {
      body: { code, device: { model: "KinGuard web dispatch console", os_version: 1, app_version: "web", locale } },
    });
    return { kind: "ok", pair };
  } catch (error) {
    if (error instanceof RequestError) {
      if (error.status === 429) return { kind: "rate_limited" };
      if (error.status === 400 || error.status === 404 || error.status === 422) return { kind: "bad_code" };
    }
    console.error("console pairing failed", error instanceof RequestError ? error.code : error);
    return { kind: "unavailable" };
  }
}

/** Best effort: the token is forgotten by the browser even if the API is unreachable. */
export async function unpairConsole(token: string): Promise<void> {
  try {
    await apiCall<void>("DELETE", "/devices/me", { token });
  } catch {
    /* already revoked or offline: nothing else to do */
  }
}

function problemOf(error: unknown): BoardProblem {
  if (error instanceof RequestError) {
    if (error.status === 401) return "signed_out";
    if (error.status === 403) return "not_dispatcher";
    console.error("dispatch API call failed", error.status, error.code);
  } else {
    console.error("dispatch API call failed", error);
  }
  return "unavailable";
}
