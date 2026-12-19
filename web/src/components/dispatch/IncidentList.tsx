"use client";

import { Badge, type Tone } from "@/components/ui";
import type { Incident, IncidentState, Unit } from "@/lib/api/types";
import { sinceFirstReport } from "@/lib/dispatch/logic";
import { fill, labelOf, type Lang, type Messages } from "@/lib/i18n";

export const STATE_TONE: Record<IncidentState, Tone> = {
  reported: "neutral",
  confirmed: "danger",
  assigned: "warn",
  en_route: "warn",
  arrived: "primary",
  closed: "primary",
  dismissed: "neutral",
};

interface Props {
  incidents: Incident[];
  units: Unit[];
  lang: Lang;
  t: Messages;
  now: number;
  isNew: (id: string) => boolean;
  onSelect: (id: string) => void;
}

/** Open incidents, the one needing a decision first. Also the keyboard way into the map. */
export function IncidentList({ incidents, units, t, now, isNew, onSelect }: Props) {
  const d = t.dispatch;
  return (
    <section className="section" aria-labelledby="incidents-title">
      <h2 id="incidents-title" className="section__title">
        {fill(d.openIncidents, { n: incidents.length })}
      </h2>
      {incidents.length === 0 ? (
        <p className="muted">{d.empty}</p>
      ) : (
        <ul className="inc-list">
          {incidents.map((i) => (
            <li key={i.id}>
              <button type="button" className={`inc-row inc-row--${i.state}`} onClick={() => onSelect(i.id)}>
                <span className="inc-row__top">
                  <strong>{labelOf(t.incidentTypes, i.type, i.type)}</strong>
                  <span className="inc-row__time">{sinceFirstReport(i, now)}</span>
                </span>
                <span className="facts">
                  <Badge tone={STATE_TONE[i.state] ?? "neutral"}>{labelOf(t.states, i.state, i.state)}</Badge>
                  <Badge>{fill(d.witnesses, { n: i.confirmations })}</Badge>
                  {i.victim_reported && <Badge tone="danger">{d.victimRole}</Badge>}
                  {isNew(i.id) && <Badge tone="primary">{d.newIncident}</Badge>}
                </span>
                {i.reports.find((r) => r.landmark)?.landmark && (
                  <span className="muted">{i.reports.find((r) => r.landmark)?.landmark}</span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
      <h2 className="section__title">{d.units}</h2>
      <ul className="unit-list">
        {units.map((u) => (
          <li key={u.id}>
            <span className={`legend__unit${u.available ? "" : " legend__unit--busy"}`} aria-hidden="true" />
            <strong>{u.name}</strong>{" "}
            <span className="muted">
              {u.available ? d.unitFree : d.unitBusy}
              {u.lat === null ? ` · ${d.unitNoPosition}` : ""}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
