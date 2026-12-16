/**
 * Pure rules of the dispatch console (#66): what to show first, how far units are, when
 * two positions of one incident disagree. No React, no network: unit-tested in logic.test.ts.
 */
import type { CrewState, Incident, IncidentState, PositionSource, Unit } from "@/lib/api/types";
import { distanceM, type LatLon } from "@/lib/geo";

/**
 * ETA estimate for a unit: straight-line distance × a road factor, at an urban ambulance
 * speed. Shown as an estimate, never as a promise: there is no routing engine here.
 */
export const ROAD_FACTOR = 1.3;
export const URBAN_SPEED_KMH = 30;

/** A saved place and a live fix further apart than this (beyond their accuracy) is a gap. */
export const GAP_MIN_M = 150;

/** Open states, in the order of the incident's life. */
export const OPEN_STATES: readonly IncidentState[] = ["reported", "confirmed", "assigned", "en_route", "arrived"];

export function isOpen(state: IncidentState): boolean {
  return OPEN_STATES.includes(state);
}

/**
 * Order of the incident list: what needs a dispatcher's decision first.
 * 1. confirmed but no unit (someone must be sent), 2. reported (confirm or dismiss),
 * 3. units on the way, 4. finished. Oldest first within a group: it has waited longest.
 */
const PRIORITY: Record<IncidentState, number> = {
  confirmed: 0,
  reported: 1,
  assigned: 2,
  en_route: 2,
  arrived: 3,
  closed: 4,
  dismissed: 5,
};

export function sortIncidents(list: readonly Incident[]): Incident[] {
  return [...list].sort(
    (a, b) => PRIORITY[a.state] - PRIORITY[b.state] || Date.parse(a.opened_at) - Date.parse(b.opened_at),
  );
}

/** The next step a crew reports, or null when only closing is left (or nothing). */
export function nextCrewState(state: IncidentState): CrewState | null {
  switch (state) {
    case "assigned":
      return "en_route";
    case "en_route":
      return "arrived";
    case "arrived":
      return "closed";
    default:
      return null;
  }
}

export function canConfirm(state: IncidentState): boolean {
  return state === "reported";
}

export function canAssign(state: IncidentState): boolean {
  return state === "reported" || state === "confirmed" || state === "assigned";
}

export function canClose(state: IncidentState): boolean {
  return state === "assigned" || state === "en_route" || state === "arrived";
}

export interface UnitOption {
  unit: Unit;
  distanceM: number;
  etaS: number;
}

export function etaSeconds(distance: number): number {
  return (distance * ROAD_FACTOR) / ((URBAN_SPEED_KMH * 1000) / 3600);
}

/** Available units with a known position, nearest first. */
export function nearestUnits(target: LatLon, units: readonly Unit[]): UnitOption[] {
  const options: UnitOption[] = [];
  for (const unit of units) {
    if (!unit.available || unit.lat === null || unit.lon === null) continue;
    const d = distanceM(target, { lat: unit.lat, lon: unit.lon });
    options.push({ unit, distanceM: d, etaS: etaSeconds(d) });
  }
  return options.sort((a, b) => a.distanceM - b.distanceM);
}

export interface PositionGap {
  /** Label of the saved place ("Home"), or null for a gap between live fixes. */
  savedPlace: string | null;
  distanceM: number;
  liveSource: PositionSource | "update";
}

/**
 * Positions of one incident that disagree. docs/architecture.md: "when a saved place and
 * the live GPS are far apart, both are shown with the gap". A saved place is compared to
 * the nearest live position (a GPS/network report, or the latest position update); it is a
 * gap when the distance exceeds both accuracies plus GAP_MIN_M.
 */
export function positionGaps(incident: Incident): PositionGap[] {
  const live: { at: LatLon; accuracy: number; source: PositionSource | "update" }[] = incident.reports
    .filter((r) => r.position.source === "gps" || r.position.source === "network")
    .map((r) => ({ at: r.position, accuracy: r.position.accuracy_m, source: r.position.source }));
  if (incident.last_position) {
    live.push({ at: incident.last_position, accuracy: incident.last_position.accuracy_m, source: "update" });
  }
  if (live.length === 0) return [];
  const gaps: PositionGap[] = [];
  for (const r of incident.reports) {
    if (r.position.source !== "saved_place") continue;
    let best: PositionGap | null = null;
    for (const l of live) {
      const d = distanceM(r.position, l.at);
      const tolerance = r.position.accuracy_m + l.accuracy + GAP_MIN_M;
      if (d <= tolerance) {
        best = null; // one live fix agrees with the saved place: no gap to report
        break;
      }
      if (!best || d < best.distanceM) best = { savedPlace: r.saved_place, distanceM: d, liveSource: l.source };
    }
    if (best) gaps.push(best);
  }
  return gaps;
}

/** Seconds since an ISO time, never negative (clock skew between server and console). */
export function secondsSince(iso: string | null, now: number): number | null {
  if (!iso) return null;
  return Math.max(0, (now - Date.parse(iso)) / 1000);
}

/** "45 s", "3 min 05", "1 h 12": a dispatcher reads it at a glance. */
export function formatDuration(seconds: number | null): string {
  if (seconds === null) return "—";
  const s = Math.floor(seconds);
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min ${String(s % 60).padStart(2, "0")}`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}

/** Time since the first report of an incident, as shown in the list and the panel. */
export function sinceFirstReport(incident: Incident, now: number): string {
  return formatDuration(secondsSince(incident.timers.reported_at ?? incident.opened_at, now));
}
