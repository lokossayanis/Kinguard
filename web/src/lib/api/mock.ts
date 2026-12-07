/**
 * Demo sheets, used only when KINGUARD_API_URL is not set (local work, the video, a demo
 * without backend). Synthetic data around a real Cotonou crossroads (docs/scope.md).
 * Tokens: "demo-facility", "demo-relative", "demo-expired".
 */
import type { ShareResult } from "./share";
import type { SharedIncident, ShareView } from "./types";

const MIN = 60_000;

function iso(offsetMin: number): string {
  return new Date(Date.now() + offsetMin * MIN).toISOString();
}

function crash(): SharedIncident {
  return {
    type: "road_crash",
    state: "en_route",
    victim_reported: false,
    confirmations: 3,
    position: { lat: 6.3654, lon: 2.4183, accuracy_m: 12, source: "gps", fixed_at: iso(-9) },
    landmark: "Carrefour Étoile Rouge, côté pharmacie",
    saved_place: null,
    opened_at: iso(-11),
    confirmed_at: iso(-10),
    updated_at: iso(-4),
    unit: { name: "Ambulance 1 (SAMU Cotonou)" },
    eta_at: iso(14),
    facility: { name: "CNHU-HKM, urgences" },
    pre_registered: {
      blood_group: "O+",
      pregnancy_weeks: null,
      conditions: "Diabète de type 2",
      allergies: "Pénicilline",
      medications: "Metformine",
    },
  };
}

export function mockShare(token: string): ShareResult {
  if (token === "demo-expired") return { kind: "expired" };
  if (token !== "demo-facility" && token !== "demo-relative") return { kind: "not_found" };
  const audience = token === "demo-facility" ? "facility" : "relative";
  const incident = crash();
  const share: ShareView = {
    audience,
    // As if the link left at confirmation: about 72 h minus 10 min remain.
    expires_at: iso(72 * 60 - 10),
    time_zone: "Africa/Porto-Novo",
    // The relative never receives the medical sheet: the API leaves it out.
    incident: audience === "relative" ? { ...incident, pre_registered: null, eta_at: iso(4) } : incident,
  };
  return { kind: "ok", share, at: Date.now() };
}
