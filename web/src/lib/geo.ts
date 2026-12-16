/** Small geometry helpers. No map library here: these run on the server and in tests. */

const EARTH_RADIUS_M = 6_371_000;

/** Cotonou, Étoile Rouge crossroads: where the map opens when nothing better is known. */
export const COTONOU = { lat: 6.3703, lon: 2.4186 } as const;

export interface LatLon {
  lat: number;
  lon: number;
}

/** Great-circle distance in metres (haversine). Exact enough at city scale. */
export function distanceM(a: LatLon, b: LatLon): number {
  const rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad;
  const dLon = (b.lon - a.lon) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_RADIUS_M * Math.asin(Math.min(1, Math.sqrt(h)));
}

/** "12 m", "850 m", "1.4 km": the precision a dispatcher can act on, no more. */
export function formatDistance(m: number, lang: "fr" | "en"): string {
  if (m < 1000) return `${Math.max(1, Math.round(m / 5) * 5)} m`;
  const km = (m / 1000).toFixed(m < 10_000 ? 1 : 0);
  return `${lang === "fr" ? km.replace(".", ",") : km} km`;
}

/**
 * How precise a pin placed by hand is: the ground covered by ~15 screen pixels at that
 * zoom (Web Mercator). Zoomed out, a tap is a guess; zoomed in, it is a few metres.
 */
export function manualPinAccuracyM(zoom: number, lat: number): number {
  const metresPerPixel = (156_543.03 * Math.cos((lat * Math.PI) / 180)) / 2 ** zoom;
  return Math.max(5, Math.round(15 * metresPerPixel));
}

/**
 * The browser does not say whether a fix came from GPS or from Wi-Fi and cell towers.
 * A fix within 100 m is almost always satellite-based on a phone; anything coarser is
 * reported as "network" so the dispatcher does not over-trust it.
 */
export function browserFixSource(accuracyM: number): "gps" | "network" {
  return accuracyM <= 100 ? "gps" : "network";
}
