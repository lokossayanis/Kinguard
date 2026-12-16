"use client";

import { useEffect, useRef } from "react";
import type * as Leaflet from "leaflet";
import "leaflet/dist/leaflet.css";
import { cssColor } from "@/components/map/colors";
import { createBaseMap, loadLeaflet } from "@/components/map/loadLeaflet";
import type { Incident, Unit } from "@/lib/api/types";
import { COTONOU } from "@/lib/geo";

interface Props {
  incidents: Incident[];
  units: Unit[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  label: string;
  typeLabel: (incident: Incident) => string;
}

interface Ctx {
  L: typeof Leaflet;
  map: Leaflet.Map;
  layer: Leaflet.LayerGroup;
  fitted: boolean;
}

/**
 * The dispatch map: grey dots for reported incidents, red for confirmed ones, each with its
 * fusion radius; units as labelled squares. The selected incident also shows every report
 * position with its accuracy, and a line to its unit. Markers are not keyboard targets:
 * the incident list next to the map is the accessible way in.
 */
export function DispatchMap({ incidents, units, selectedId, onSelect, label, typeLabel }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const ctx = useRef<Ctx | null>(null);
  const latest = useRef({ incidents, units, selectedId, onSelect, typeLabel });
  useEffect(() => {
    latest.current = { incidents, units, selectedId, onSelect, typeLabel };
  });

  useEffect(() => {
    let cancelled = false;
    loadLeaflet().then((L) => {
      if (cancelled || !el.current || ctx.current) return;
      const map = createBaseMap(L, el.current, [COTONOU.lat, COTONOU.lon], 13);
      map.scrollWheelZoom.enable(); // a desk console: the wheel is the expected zoom
      ctx.current = { L, map, layer: L.layerGroup().addTo(map), fitted: false };
      render(ctx.current, latest.current);
    });
    return () => {
      cancelled = true;
      ctx.current?.map.remove();
      ctx.current = null;
    };
  }, []);

  useEffect(() => {
    if (ctx.current) render(ctx.current, latest.current);
  }, [incidents, units, selectedId]);

  // Bring the selected incident into view when it is picked from the list.
  useEffect(() => {
    const c = ctx.current;
    const picked = incidents.find((i) => i.id === selectedId);
    if (!c || !picked) return;
    if (!c.map.getBounds().contains([picked.lat, picked.lon])) c.map.panTo([picked.lat, picked.lon]);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when the selection changes
  }, [selectedId]);

  return <div ref={el} className="dispatch__map" role="region" aria-label={label} />;
}

function render(c: Ctx, p: Omit<Props, "label">) {
  const { L, map, layer } = c;
  layer.clearLayers();
  const red = cssColor("--c-danger", "#b3261e");
  const grey = cssColor("--c-outline", "#6f7973");
  const green = cssColor("--c-primary", "#0f6b4f");
  const points: [number, number][] = [];

  for (const incident of p.incidents) {
    const selected = incident.id === p.selectedId;
    const color = incident.state === "reported" ? grey : red;
    points.push([incident.lat, incident.lon]);
    L.circle([incident.lat, incident.lon], {
      radius: incident.radius_m,
      color,
      weight: selected ? 3 : 1,
      dashArray: incident.state === "reported" ? "4 4" : undefined,
      fillOpacity: selected ? 0.18 : 0.08,
      interactive: false,
    }).addTo(layer);
    L.circleMarker([incident.lat, incident.lon], {
      radius: selected ? 12 : 9,
      color: "#ffffff",
      weight: 3,
      fillColor: color,
      fillOpacity: 1,
      bubblingMouseEvents: false,
    })
      .bindTooltip(textNode(p.typeLabel(incident)), { direction: "top", offset: [0, -10] })
      .on("click", () => p.onSelect(incident.id))
      .addTo(layer);

    if (!selected) continue;
    // Every report of the selected incident, where it says it is and how sure it is.
    for (const report of incident.reports) {
      const pos = report.position;
      L.circle([pos.lat, pos.lon], { radius: pos.accuracy_m, color: green, weight: 1, fillOpacity: 0.06, interactive: false }).addTo(layer);
      L.circleMarker([pos.lat, pos.lon], {
        radius: 5,
        color: green,
        weight: 2,
        fillColor: report.position.source === "saved_place" ? "#ffffff" : green,
        fillOpacity: 1,
        interactive: false,
      }).addTo(layer);
    }
    if (incident.last_position) {
      const lp = incident.last_position;
      L.circleMarker([lp.lat, lp.lon], { radius: 7, color: red, weight: 3, fillColor: "#ffffff", fillOpacity: 1, interactive: false }).addTo(layer);
    }
    const unit = p.units.find((u) => u.id === incident.unit_id);
    if (unit && unit.lat !== null && unit.lon !== null) {
      L.polyline(
        [
          [unit.lat, unit.lon],
          [incident.lat, incident.lon],
        ],
        { color: green, weight: 3, dashArray: "6 6", interactive: false },
      ).addTo(layer);
    }
  }

  for (const unit of p.units) {
    if (unit.lat === null || unit.lon === null) continue;
    points.push([unit.lat, unit.lon]);
    const icon = L.divIcon({
      className: `unit-pin${unit.available ? "" : " unit-pin--busy"}`,
      html: "", // the label goes in a tooltip: no HTML string is built from server data
      iconSize: [18, 18],
    });
    L.marker([unit.lat, unit.lon], { icon, keyboard: false })
      .bindTooltip(textNode(unit.name), { direction: "right", offset: [10, 0], permanent: true, className: "unit-label" })
      .addTo(layer);
  }

  // First data: frame the whole city picture once, then leave the view to the dispatcher.
  if (!c.fitted && points.length > 0) {
    map.fitBounds(L.latLngBounds(points).pad(0.25), { maxZoom: 15, animate: false });
    c.fitted = true;
  }
}

/** Leaflet puts a string tooltip in innerHTML: server data goes in as a text node instead. */
function textNode(text: string): HTMLElement {
  const span = document.createElement("span");
  span.textContent = text;
  return span;
}
