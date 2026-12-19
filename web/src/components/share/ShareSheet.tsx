import { Badge, Callout, Card } from "@/components/ui";
import { PinMap } from "@/components/map/PinMap";
import type { PreRegistered, ShareView } from "@/lib/api/types";
import { formatDistance } from "@/lib/geo";
import { fill, labelOf, type Lang, type Messages } from "@/lib/i18n";
import { formatTime, formatWait } from "@/lib/time";

/** The sheet's map shows a few blocks around the pin: the crossroads, not just the dot. */
const MAP_CONTEXT_M = 300;

interface Props {
  share: ShareView;
  lang: Lang;
  t: Messages;
  now: number;
}

/**
 * The pre-alert sheet (facility) or the relative's page: what, where, when, ETA, and for the
 * facility only the sheet the person registered. Server-rendered text; the map is the only
 * client code and receives coordinates, never the token.
 */
export function ShareSheet({ share, lang, t, now }: Props) {
  const s = t.share;
  const i = share.incident;
  const tz = share.time_zone;
  const time = (iso: string) => formatTime(iso, lang, tz, now);
  const typeName = labelOf(t.incidentTypes, i.type, i.type);
  const headline = fill(labelOf(s.headline, i.state, s.headline.reported), { type: typeName });
  const urgent = i.state !== "closed" && i.state !== "dismissed";
  const etaS = i.eta_at ? (Date.parse(i.eta_at) - now) / 1000 : null;
  const { lat, lon } = i.position;
  const mapUrl = `https://www.openstreetmap.org/?mlat=${lat.toFixed(5)}&mlon=${lon.toFixed(5)}#map=18/${lat.toFixed(5)}/${lon.toFixed(5)}`;

  return (
    <>
      <Callout tone={urgent ? "danger" : "info"} title={headline} heading="h1" role="status">
        <p className="kicker">{share.audience === "facility" ? s.facilityKicker : s.relativeKicker}</p>
        {etaS !== null && urgent && (
          <p className="eta">
            {etaS > 0
              ? fill(share.audience === "facility" ? s.etaFacility : s.etaRelative, { time: time(i.eta_at!), in: formatWait(etaS) })
              : s.etaPassed}
          </p>
        )}
        <p className="facts">
          <Badge tone={urgent ? "danger" : "primary"}>{labelOf(t.states, i.state, i.state)}</Badge>
          {i.unit && <Badge>{fill(s.unit, { unit: i.unit.name })}</Badge>}
        </p>
      </Callout>

      <Card labelledBy="what">
        <h2 id="what" className="section__title">{s.what}</h2>
        <p><strong>{typeName}</strong></p>
        {i.victim_reported && <p>{s.victimReported}</p>}
        {i.confirmations > 1 && <p>{fill(s.witnesses, { n: i.confirmations })}</p>}
        {i.facility && <p>{fill(s.facility, { facility: i.facility.name })}</p>}
      </Card>

      <Card labelledBy="where">
        <h2 id="where" className="section__title">{s.where}</h2>
        {i.landmark && (
          <p className="landmark">
            <span className="muted">{s.landmark}</span> <strong>{i.landmark}</strong>
          </p>
        )}
        {i.saved_place && <p>{fill(s.savedPlace, { label: i.saved_place })}</p>}
        <PinMap pin={{ lat, lon, accuracy_m: i.position.accuracy_m }} label={s.mapLabel} contextM={MAP_CONTEXT_M} />
        <p className="muted">
          {fill(s.accuracy, {
            m: formatDistance(i.position.accuracy_m, lang),
            source: labelOf(t.sources, i.position.source, i.position.source),
          })}
        </p>
        <p>
          <a href={mapUrl} rel="noreferrer noopener" target="_blank">{s.openMap}</a>
        </p>
      </Card>

      <Card labelledBy="when">
        <h2 id="when" className="section__title">{s.when}</h2>
        <ul className="plain">
          <li>{fill(s.reportedAt, { time: time(i.opened_at) })}</li>
          {i.confirmed_at && <li>{fill(s.confirmedAt, { time: time(i.confirmed_at) })}</li>}
          <li>{fill(s.updatedAt, { time: time(i.updated_at) })}</li>
        </ul>
      </Card>

      {share.audience === "facility" && i.pre_registered && <PreRegisteredSheet sheet={i.pre_registered} t={t} />}
      {share.audience === "relative" && <p>{s.relativeAdvice}</p>}

      <footer className="section muted">
        <p>{fill(s.readOnly, { time: formatTime(share.expires_at, lang, tz, now) })}</p>
        <p>{s.autoRefresh}</p>
      </footer>
    </>
  );
}

function PreRegisteredSheet({ sheet, t }: { sheet: PreRegistered; t: Messages }) {
  const s = t.share;
  const rows: [string, string | null][] = [
    [s.bloodGroup, sheet.blood_group],
    [s.pregnancy, sheet.pregnancy_weeks !== null ? fill(s.pregnancyWeeks, { n: sheet.pregnancy_weeks }) : null],
    [s.conditions, sheet.conditions],
    [s.allergies, sheet.allergies],
    [s.medications, sheet.medications],
  ];
  return (
    <Card labelledBy="sheet">
      <h2 id="sheet" className="section__title">{s.sheetTitle}</h2>
      <dl className="sheet">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className={value ? undefined : "muted"}>{value ?? s.none}</dd>
          </div>
        ))}
      </dl>
      <p className="muted">{s.sheetNote}</p>
    </Card>
  );
}
