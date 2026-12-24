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
/** Why a dispatcher dismisses an incident. Only a hoax lowers the weight of its senders (#72). */
export type DismissReason = "hoax" | "duplicate";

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

// dispatch map (#66) ------------------------------------------------------------------------

export type PositionOut = Position;

/** A report as the dispatcher sees it: what, where, how precise. Never who sent it. */
export interface ReportView {
  type: IncidentType;
  role: ReporterRole;
  position: PositionOut;
  saved_place: string | null;
  landmark: string | null;
  received_at: string;
}

/** First time each state was reached (the Malawi 118 indicators). */
export interface Timers {
  reported_at: string | null;
  confirmed_at: string | null;
  assigned_at: string | null;
  en_route_at: string | null;
  arrived_at: string | null;
  closed_at: string | null;
  dismissed_at: string | null;
}

/** Seconds from the first report; null until reached. */
export interface Delays {
  to_confirm_s: number | null;
  to_assign_s: number | null;
  to_arrive_s: number | null;
}

export interface Incident {
  id: string;
  type: IncidentType;
  state: IncidentState;
  lat: number;
  lon: number;
  radius_m: number;
  confidence: number;
  /** Distinct senders. */
  confirmations: number;
  reports_count: number;
  /** One report comes from the person in need. */
  victim_reported: boolean;
  unit_id: string | null;
  opened_at: string;
  updated_at: string;
  timers: Timers;
  delays: Delays;
  reports: ReportView[];
  /** Latest update from a victim being transported. */
  last_position: PositionOut | null;
}

export interface Unit {
  id: string;
  name: string;
  lat: number | null;
  lon: number | null;
  position_at: string | null;
  available: boolean;
}

export interface PairOut {
  device_id: string;
  device_token: string;
  account_name: string | null;
}

/** States a dispatcher (or a crew) moves an incident to with `POST /incidents/{id}/state`. */
export type CrewState = "en_route" | "arrived" | "closed";

// shared links: pre-alert sheet and relative link (#68) --------------------------------------

export type ShareAudience = "facility" | "relative";

/**
 * Optional sheet the person filled in beforehand (variant B of docs/scope.md). Sent to the
 * receiving facility only: `GET /share/{token}` returns null for a relative's link.
 */
export interface PreRegistered {
  blood_group: string | null;
  pregnancy_weeks: number | null;
  conditions: string | null;
  allergies: string | null;
  medications: string | null;
}

/** What one signed link shows. Read-only, one incident, no reporter identity. */
export interface SharedIncident {
  type: IncidentType;
  state: IncidentState;
  victim_reported: boolean;
  confirmations: number;
  /** Best position of the incident: the latest live update if any, else the centroid. */
  position: Omit<Position, "fixed_at"> & { fixed_at: string | null };
  landmark: string | null;
  saved_place: string | null;
  opened_at: string;
  confirmed_at: string | null;
  updated_at: string;
  unit: { name: string } | null;
  /** Estimated arrival of the unit at the facility (facility) or on scene (relative). */
  eta_at: string | null;
  /** Where the person is being taken, when known. */
  facility: { name: string } | null;
  pre_registered: PreRegistered | null;
}

export interface ShareView {
  audience: ShareAudience;
  incident: SharedIncident;
  expires_at: string;
  /** IANA zone the times are shown in, e.g. "Africa/Porto-Novo". */
  time_zone: string;
}

// buyer view (#70) ----------------------------------------------------------------------------

/** How the buyer's fleet took part: one of its drivers reported it, was the victim, or both. */
export type Involvement = "witness" | "victim" | "both";

/** One incident as the buyer (platform or insurer) sees it. No position, no identity. */
export interface FleetIncident {
  id: string;
  type: IncidentType;
  state: IncidentState;
  opened_at: string;
  involvement: Involvement;
  /** Distinct devices of the fleet among the reporters. */
  fleet_reporters: number;
  delays: Delays;
}

export interface FleetReport {
  fleet: { name: string; devices: number };
  period: { from: string; to: string };
  incidents: FleetIncident[];
  /** Medians over the incidents of the period that reached each step; null if none. */
  medians: Delays;
}
