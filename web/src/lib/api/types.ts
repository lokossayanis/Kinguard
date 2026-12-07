/**
 * Types of the KinGuard API contract: docs/api/incidents-api.md, as implemented by the
 * backend (backend/app/incidents/schemas.py). Keep the two in step.
 */

/** The error envelope of every non-2xx answer: `{"error": {"code", "message"}}`. */
export interface ApiErrorBody {
  error?: { code?: string; message?: string };
}

export const INCIDENT_TYPES = ["road_crash", "childbirth", "injury", "fire", "flood", "other"] as const;
export type IncidentType = (typeof INCIDENT_TYPES)[number];

export type PositionSource = "gps" | "network" | "saved_place" | "manual";
export type ReporterRole = "witness" | "victim";

export type IncidentState =
  | "reported"
  | "confirmed"
  | "assigned"
  | "en_route"
  | "arrived"
  | "closed"
  | "dismissed";

/** Modelled on AML: where, how precise, from what, and when the fix was taken. */
export interface Position {
  lat: number;
  lon: number;
  accuracy_m: number;
  source: PositionSource;
  /** ISO 8601 with a timezone: the server refuses a time without one. */
  fixed_at: string;
}

/** `POST /reports` body. */
export interface ReportIn {
  type: IncidentType;
  position: Position;
  landmark: string | null;
  saved_place: string | null;
  role: ReporterRole;
  /** UUID drawn once per report: a retry with the same id is not counted twice. */
  client_report_id: string;
  /** Web only: random id kept in local storage, so one browser is one witness. */
  client_id?: string;
}

/** `POST /reports` answer: 201 for a new report, 200 for a retry of a known one. */
export interface ReportOut {
  report_id: string;
  incident_id: string;
  incident_state: IncidentState;
  confirmations: number;
}
