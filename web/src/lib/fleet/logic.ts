/** Rules of the buyer view (#70): medians, period, CSV. Pure; tested in logic.test.ts. */
import type { Delays, FleetIncident } from "@/lib/api/types";

export const DEFAULT_PERIOD_DAYS = 30;
export const MAX_PERIOD_DAYS = 366;

/** Median of the known values; null when none. */
export function median(values: readonly (number | null)[]): number | null {
  const v = values.filter((x): x is number => x !== null && Number.isFinite(x)).sort((a, b) => a - b);
  if (v.length === 0) return null;
  const mid = Math.floor(v.length / 2);
  return v.length % 2 ? v[mid]! : (v[mid - 1]! + v[mid]!) / 2;
}

export function medians(incidents: readonly FleetIncident[]): Delays {
  return {
    to_confirm_s: median(incidents.map((i) => i.delays.to_confirm_s)),
    to_assign_s: median(incidents.map((i) => i.delays.to_assign_s)),
    to_arrive_s: median(incidents.map((i) => i.delays.to_arrive_s)),
  };
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;

function isDay(value: unknown): value is string {
  return typeof value === "string" && DAY.test(value) && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));
}

function dayOf(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

/**
 * The period asked in the URL (`?from=2026-11-01&to=2026-11-30`), checked: both days valid,
 * from ≤ to, at most a year. Anything else falls back to the last 30 days.
 */
export function parsePeriod(from: unknown, to: unknown, now: number): { from: string; to: string } {
  if (isDay(from) && isDay(to)) {
    const span = (Date.parse(to) - Date.parse(from)) / 86_400_000;
    if (span >= 0 && span <= MAX_PERIOD_DAYS) return { from, to };
  }
  return { from: dayOf(now - (DEFAULT_PERIOD_DAYS - 1) * 86_400_000), to: dayOf(now) };
}

/**
 * A CSV cell. Quotes when needed, and neutralises a leading =, +, - or @ so a value can
 * never run as a formula when the insurer opens the file in a spreadsheet.
 */
export function csvCell(value: string | number | null): string {
  if (value === null) return "";
  let text = String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\n\r;]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export const CSV_COLUMNS = [
  "incident_id",
  "opened_at_utc",
  "type",
  "state",
  "involvement",
  "fleet_reporters",
  "to_confirm_s",
  "to_assign_s",
  "to_arrive_s",
] as const;

export function toCsv(incidents: readonly FleetIncident[]): string {
  const rows = incidents.map((i) =>
    [i.id, i.opened_at, i.type, i.state, i.involvement, i.fleet_reporters, i.delays.to_confirm_s, i.delays.to_assign_s, i.delays.to_arrive_s]
      .map(csvCell)
      .join(","),
  );
  return [CSV_COLUMNS.join(","), ...rows].join("\r\n") + "\r\n";
}
