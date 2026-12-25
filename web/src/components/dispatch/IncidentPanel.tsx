"use client";

import { useState } from "react";
import { Badge } from "@/components/ui";
import type { Action } from "@/lib/api/dispatch";
import type { DismissReason, Incident, Unit } from "@/lib/api/types";
import {
  canAssign,
  canClose,
  canConfirm,
  formatDuration,
  isOpen,
  nearestUnits,
  nextCrewState,
  positionGaps,
  secondsSince,
  sinceFirstReport,
} from "@/lib/dispatch/logic";
import { formatDistance } from "@/lib/geo";
import { fill, labelOf, type Lang, type Messages } from "@/lib/i18n";
import { FacilityLink } from "./FacilityLink";
import { STATE_TONE } from "./IncidentList";

interface Props {
  incident: Incident;
  units: Unit[];
  lang: Lang;
  t: Messages;
  now: number;
  busy: boolean;
  onAction: (action: Action) => void;
  onBack: () => void;
}

/** How many unit options to offer: the nearest few are what a dispatcher compares. */
const UNIT_OPTIONS = 3;
const DISMISS_REASONS: readonly DismissReason[] = ["duplicate", "hoax"];

export function IncidentPanel({ incident: i, units, lang, t, now, busy, onAction, onBack }: Props) {
  const d = t.dispatch;
  const [confirmDismiss, setConfirmDismiss] = useState(false);
  const options = canAssign(i.state) ? nearestUnits(i, units).slice(0, UNIT_OPTIONS) : [];
  const unit = units.find((u) => u.id === i.unit_id);
  const next = nextCrewState(i.state);
  const gaps = positionGaps(i);

  // A delay still running counts from the first report to now.
  const running = (reached: number | null, started: boolean) =>
    reached !== null ? formatDuration(reached) : started ? `${formatDuration(secondsSince(i.timers.reported_at, now))}…` : "—";

  return (
    <section className="section panel" aria-labelledby="panel-title">
      <button type="button" className="btn btn--secondary btn--small" onClick={onBack}>
        ← {d.back}
      </button>
      <header className="section">
        <h2 id="panel-title" className="section__title">
          {labelOf(t.incidentTypes, i.type, i.type)}
        </h2>
        <p className="facts">
          <Badge tone={STATE_TONE[i.state] ?? "neutral"}>{labelOf(t.states, i.state, i.state)}</Badge>
          <Badge>{fill(d.witnesses, { n: i.confirmations })}</Badge>
          {i.victim_reported && <Badge tone="danger">{d.victim}</Badge>}
        </p>
        <p className="panel__clock">
          <strong>{sinceFirstReport(i, now)}</strong> <span className="muted">{d.sinceReport}</span>
        </p>
        {unit && <p>{fill(d.assigned, { unit: unit.name })}</p>}
      </header>

      {gaps.map((g, n) => (
        <div key={n} className="callout callout--warn" role="note">
          <h3 className="callout__title">{d.gapTitle}</h3>
          <p>
            {fill(d.gapBody, {
              label: g.savedPlace ?? "?",
              d: formatDistance(g.distanceM, lang),
              source: g.liveSource === "update" ? d.gapUpdate : labelOf(t.sources, g.liveSource, g.liveSource),
            })}
          </p>
        </div>
      ))}

      {isOpen(i.state) && (
        <div className="panel__actions">
          {canConfirm(i.state) && (
            <button type="button" className="btn btn--danger" disabled={busy} onClick={() => onAction({ kind: "confirm" })}>
              {d.confirm}
            </button>
          )}
          {next && (
            <button type="button" className="btn btn--primary" disabled={busy} onClick={() => onAction({ kind: "state", state: next })}>
              {d.next[next]}
            </button>
          )}
          {canClose(i.state) && next !== "closed" && (
            <button type="button" className="btn btn--secondary" disabled={busy} onClick={() => onAction({ kind: "state", state: "closed" })}>
              {d.next.closed}
            </button>
          )}
        </div>
      )}

      {options.length > 0 || canAssign(i.state) ? (
        <section className="section" aria-labelledby="units-title">
          <h3 id="units-title" className="panel__h3">
            {d.assignTitle}
          </h3>
          {options.length === 0 ? (
            <p className="muted">{d.noUnit}</p>
          ) : (
            <ul className="unit-options">
              {options.map((o) => (
                <li key={o.unit.id} className="unit-option">
                  <span>
                    <strong>{o.unit.name}</strong>
                    <br />
                    <span className="muted">
                      {fill(d.eta, { d: formatDistance(o.distanceM, lang), eta: formatDuration(o.etaS) })}
                    </span>
                  </span>
                  <button
                    type="button"
                    className="btn btn--primary btn--small"
                    disabled={busy}
                    onClick={() => onAction({ kind: "assign", unitId: o.unit.id })}
                  >
                    {i.unit_id ? d.reassign : d.assign}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="muted">{d.etaNote}</p>
        </section>
      ) : null}

      <section className="section" aria-labelledby="timers-title">
        <h3 id="timers-title" className="panel__h3">
          {d.timers}
        </h3>
        <dl className="timers">
          <div>
            <dt>{d.toConfirm}</dt>
            <dd>{running(i.delays.to_confirm_s, i.state === "reported")}</dd>
          </div>
          <div>
            <dt>{d.toAssign}</dt>
            <dd>{running(i.delays.to_assign_s, i.state === "reported" || i.state === "confirmed")}</dd>
          </div>
          <div>
            <dt>{d.toArrive}</dt>
            <dd>{running(i.delays.to_arrive_s, isOpen(i.state) && i.state !== "arrived")}</dd>
          </div>
        </dl>
      </section>

      {/* Only once confirmed: a facility must never be warned about a rumour. */}
      {isOpen(i.state) && i.state !== "reported" && <FacilityLink key={i.id} incidentId={i.id} lang={lang} t={t} />}

      <section className="section" aria-labelledby="reports-title">
        <h3 id="reports-title" className="panel__h3">
          {d.reports}
        </h3>
        <ol className="reports">
          {i.reports.map((r, n) => (
            <li key={n} className="report-item">
              <p className="facts">
                <Badge tone={r.role === "victim" ? "danger" : "neutral"}>{r.role === "victim" ? d.victimRole : d.witness}</Badge>
                <Badge tone={r.position.source === "gps" ? "primary" : "warn"}>
                  {labelOf(t.sources, r.position.source, r.position.source)}
                </Badge>
                <Badge>{fill(d.accuracy, { m: formatDistance(r.position.accuracy_m, lang) })}</Badge>
              </p>
              {r.saved_place && <p>{fill(d.savedPlace, { label: r.saved_place })}</p>}
              {r.landmark && (
                <p>
                  <span className="muted">{d.landmark} </span>
                  {r.landmark}
                </p>
              )}
              <p className="muted">{fill(d.received, { ago: formatDuration(secondsSince(r.received_at, now)) })}</p>
            </li>
          ))}
          {i.last_position && (
            <li className="report-item">
              <p className="facts">
                <Badge tone="danger">{d.liveUpdate}</Badge>
                <Badge>{labelOf(t.sources, i.last_position.source, i.last_position.source)}</Badge>
                <Badge>{fill(d.accuracy, { m: formatDistance(i.last_position.accuracy_m, lang) })}</Badge>
              </p>
              <p className="muted">{fill(d.received, { ago: formatDuration(secondsSince(i.last_position.fixed_at, now)) })}</p>
            </li>
          )}
        </ol>
      </section>

      {isOpen(i.state) && (
        <div className="panel__dismiss">
          {confirmDismiss ? (
            <div className="callout callout--danger" role="alertdialog" aria-labelledby="dismiss-q">
              <p id="dismiss-q">{d.dismissConfirm}</p>
              <p className="facts">
                {DISMISS_REASONS.map((reason) => (
                  <button
                    key={reason}
                    type="button"
                    className={`btn btn--small ${reason === "hoax" ? "btn--danger" : "btn--primary"}`}
                    disabled={busy}
                    onClick={() => {
                      setConfirmDismiss(false);
                      onAction({ kind: "dismiss", reason });
                    }}
                  >
                    {d.dismissAs[reason]}
                  </button>
                ))}
                <button type="button" className="btn btn--secondary btn--small" onClick={() => setConfirmDismiss(false)}>
                  {d.cancel}
                </button>
              </p>
            </div>
          ) : (
            <button type="button" className="btn btn--secondary btn--small" onClick={() => setConfirmDismiss(true)}>
              {d.dismiss}
            </button>
          )}
        </div>
      )}
    </section>
  );
}
