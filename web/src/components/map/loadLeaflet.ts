/**
 * Leaflet touches `window` when it loads, so it is imported only in the browser, from an
 * effect. One shared promise: every map on a page uses the same module instance.
 */
import type * as Leaflet from "leaflet";
import { TILE_ATTRIBUTION, TILE_MAX_ZOOM, TILE_REFERRER_POLICY, TILE_URL } from "./tiles";

type L = typeof Leaflet;

let pending: Promise<L> | null = null;

export function loadLeaflet(): Promise<L> {
  pending ??= import("leaflet").then((m) => (m.default ?? m) as L);
  return pending;
}

/** A map with the OSM layer, centred, attribution in the corner, no scroll-wheel trap. */
export function createBaseMap(L: L, el: HTMLElement, center: [number, number], zoom: number): Leaflet.Map {
  const map = L.map(el, { center, zoom, scrollWheelZoom: false, zoomControl: true });
  L.tileLayer(TILE_URL, {
    maxZoom: TILE_MAX_ZOOM,
    attribution: TILE_ATTRIBUTION,
    referrerPolicy: TILE_REFERRER_POLICY,
  }).addTo(map);
  // Leaflet's own credit links to its site; the OSM credit is the one the licence asks for.
  map.attributionControl.setPrefix(false);
  return map;
}
