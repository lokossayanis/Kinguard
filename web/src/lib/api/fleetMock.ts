/**
 * Demo fleet report, used only when KINGUARD_API_URL is not set. Synthetic incidents for a
 * fictional partner fleet (docs/scope.md: no real third-party data). Deterministic: the
 * same period always gives the same table, so the video can be re-shot.
 */
import { medians } from "@/lib/fleet/logic";
import { INCIDENT_TYPES, type FleetIncident, type FleetReport, type IncidentType, type Involvement } from "./types";

function rng(seed: number) {
  let x = seed || 1;
  return () => {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    return ((x >>> 0) % 10_000) / 10_000;
  };
}

export function mockFleetReport(from: string, to: string): FleetReport {
  const start = Date.parse(`${from}T00:00:00Z`);
  const end = Date.parse(`${to}T23:59:59Z`);
  const days = Math.max(1, Math.round((end - start) / 86_400_000));
  const rand = rng(start / 86_400_000);
  const incidents: FleetIncident[] = [];
  const count = Math.round(days * 0.8);
  for (let n = 0; n < count; n++) {
    const opened = start + rand() * (end - start);
    const type: IncidentType = rand() < 0.7 ? "road_crash" : INCIDENT_TYPES[Math.floor(rand() * INCIDENT_TYPES.length)]!;
    const roll = rand();
    const involvement: Involvement = roll < 0.65 ? "witness" : roll < 0.9 ? "victim" : "both";
    const dismissed = rand() < 0.08;
    const confirm = dismissed ? null : Math.round(40 + rand() * 260);
    const assign = confirm === null ? null : confirm + Math.round(30 + rand() * 300);
    const arrive = assign === null || rand() < 0.1 ? null : assign + Math.round(420 + rand() * 1500);
    incidents.push({
      id: `inc_${Math.floor(rand() * 0xffffffff).toString(16).padStart(8, "0")}${n.toString(16).padStart(8, "0")}`,
      type,
      state: dismissed ? "dismissed" : arrive === null ? "assigned" : "closed",
      opened_at: new Date(opened).toISOString().replace(/\.\d{3}Z$/, "Z"),
      involvement,
      fleet_reporters: involvement === "victim" ? 1 : 1 + Math.floor(rand() * 3),
      delays: { to_confirm_s: confirm, to_assign_s: assign, to_arrive_s: arrive },
    });
  }
  incidents.sort((a, b) => Date.parse(b.opened_at) - Date.parse(a.opened_at));
  return { fleet: { name: "Flotte partenaire (démo)", devices: 120 }, period: { from, to }, incidents, medians: medians(incidents) };
}
