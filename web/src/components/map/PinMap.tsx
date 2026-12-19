"use client";

import { useEffect, useRef } from "react";
import type * as Leaflet from "leaflet";
import "leaflet/dist/leaflet.css";
import { COTONOU, manualPinAccuracyM } from "@/lib/geo";
import { createBaseMap, loadLeaflet } from "./loadLeaflet";
import { cssColor } from "./colors";

export interface Pin {
  lat: number;
  lon: number;
  accuracy_m: number;
}

interface PinMapProps {
  pin: Pin | null;
  /** When set, a tap on the map places the pin there. */
  onPick?: (lat: number, lon: number, accuracyM: number) => void;
  label: string;
  /** Zoom to the pin when it changes (a GPS fix). Off while the user places it by hand. */
  fit?: boolean;
  /** Smallest area shown around the pin, in metres: enough streets to find the place. */
  contextM?: number;
}

/** Zoom at which a tapped pin is precise to about 20 m. */
const REFINE_ZOOM = 17;

interface Drawn {
  L: typeof Leaflet;
  map: Leaflet.Map;
  group: Leaflet.LayerGroup;
}

function drawPin({ L, map, group }: Drawn, pin: Pin | null, fit: boolean, contextM: number) {
  group.clearLayers();
  if (!pin) return;
  const color = cssColor("--c-danger", "#b3261e");
  L.circle([pin.lat, pin.lon], { radius: pin.accuracy_m, color, weight: 1, fillOpacity: 0.12, interactive: false }).addTo(group);
  L.circleMarker([pin.lat, pin.lon], {
    radius: 9,
    color: "#ffffff",
    weight: 3,
    fillColor: color,
    fillOpacity: 1,
    interactive: false,
  }).addTo(group);
  if (!fit) return;
  // Keep the whole accuracy circle in view, without zooming in past street level.
  map.fitBounds(L.latLng(pin.lat, pin.lon).toBounds(Math.max(pin.accuracy_m * 2.5, contextM)), { maxZoom: 18, animate: false });
}

/**
 * A small map with one pin and its accuracy circle: the witness sees what responders will
 * see. With `onPick`, tapping places the pin (the fallback when location is refused).
 */
export function PinMap({ pin, onPick, label, fit = true, contextM = 0 }: PinMapProps) {
  const el = useRef<HTMLDivElement>(null);
  const drawn = useRef<Drawn | null>(null);
  const latest = useRef({ pin, onPick, fit, contextM });
  useEffect(() => {
    latest.current = { pin, onPick, fit, contextM };
  });

  // Create the map once; it reads the latest props through the ref.
  useEffect(() => {
    let cancelled = false;
    loadLeaflet().then((L) => {
      if (cancelled || !el.current || drawn.current) return;
      const first = latest.current.pin;
      const map = createBaseMap(L, el.current, first ? [first.lat, first.lon] : [COTONOU.lat, COTONOU.lon], first ? 17 : 13);
      const group = L.layerGroup().addTo(map);
      map.on("click", (e: Leaflet.LeafletMouseEvent) => {
        const pick = latest.current.onPick;
        if (!pick) return;
        pick(e.latlng.lat, e.latlng.lng, manualPinAccuracyM(map.getZoom(), e.latlng.lat));
        // A first tap on the city view is a guess within a few hundred metres: zoom in on
        // it so that a second tap places the pin at street level.
        if (map.getZoom() < REFINE_ZOOM) map.setView(e.latlng, REFINE_ZOOM);
      });
      drawn.current = { L, map, group };
      drawPin(drawn.current, latest.current.pin, latest.current.fit, latest.current.contextM);
    });
    return () => {
      cancelled = true;
      drawn.current?.map.remove();
      drawn.current = null;
    };
  }, []);

  // Redraw when the pin moves.
  const lat = pin?.lat;
  const lon = pin?.lon;
  const accuracy = pin?.accuracy_m;
  useEffect(() => {
    if (drawn.current) drawPin(drawn.current, latest.current.pin, latest.current.fit, latest.current.contextM);
  }, [lat, lon, accuracy]);

  return <div ref={el} className={`pinmap${onPick ? " pinmap--pick" : ""}`} role="application" aria-label={label} />;
}
