import { Badge } from "@/components/ui";
import type { FleetReport } from "@/lib/api/types";
import { formatDuration } from "@/lib/dispatch/logic";
import { fill, labelOf, type Lang, type Messages } from "@/lib/i18n";
import { STATE_TONE } from "@/components/dispatch/IncidentList";

const DATE: Record<Lang, string> = { fr: "fr-FR", en: "en-GB" };
const ZONE = "Africa/Porto-Novo";

function dateTime(iso: string, lang: Lang): string {
  return new Date(iso).toLocaleString(DATE[lang], { timeZone: ZONE, day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

function day(isoDay: string, lang: Lang): string {
  return new Date(`${isoDay}T12:00:00Z`).toLocaleDateString(DATE[lang], { day: "numeric", month: "long", year: "numeric" });
}

/** Key figures, period filter, export link and the incident table. */
export function FleetView({ report, lang, t }: { report: FleetReport; lang: Lang; t: Messages }) {
  const f = t.fleet;
  const { from, to } = report.period;
  const confirmed = report.incidents.filter((i) => i.state !== "reported" && i.state !== "dismissed").length;
  const victims = report.incidents.filter((i) => i.involvement !== "witness").length;
  const exportHref = `/fleet/export?${new URLSearchParams({ from, to })}`;

  return (
    <>
      <header className="fleet__head">
        <div>
          <h1 className="report__title">{f.title}</h1>
          <p>
            <strong>{report.fleet.name}</strong> · <span className="muted">{fill(f.devices, { n: report.fleet.devices })}</span>
          </p>
        </div>
        <form className="fleet__period" method="get">
          <input type="hidden" name="lang" value={lang} />
          <label className="field">
            <span className="field__label">{f.from}</span>
            <input className="field__input" type="date" name="from" defaultValue={from} required />
          </label>
          <label className="field">
            <span className="field__label">{f.to}</span>
            <input className="field__input" type="date" name="to" defaultValue={to} required />
          </label>
          <button type="submit" className="btn btn--secondary">{f.apply}</button>
          <a className="btn btn--primary" href={exportHref} download>
            {f.export}
          </a>
        </form>
      </header>

      <section className="tiles" aria-label={f.title}>
        <Tile label={f.total} value={String(report.incidents.length)} />
        <Tile label={f.confirmed} value={String(confirmed)} />
        <Tile label={f.victims} value={String(victims)} />
        <Tile label={f.medianConfirm} value={formatDuration(report.medians.to_confirm_s)} />
        <Tile label={f.medianAssign} value={formatDuration(report.medians.to_assign_s)} />
        <Tile label={f.medianArrive} value={formatDuration(report.medians.to_arrive_s)} />
      </section>
      <p className="muted">{f.medianNote}</p>

      {report.incidents.length === 0 ? (
        <p className="card">{f.empty}</p>
      ) : (
        <div className="table-wrap" tabIndex={0} role="region" aria-labelledby="fleet-caption">
          <table className="table">
            <caption id="fleet-caption">{fill(f.tableCaption, { from: day(from, lang), to: day(to, lang) })}</caption>
            <thead>
              <tr>
                <th scope="col">{f.colDate}</th>
                <th scope="col">{f.colType}</th>
                <th scope="col">{f.colInvolvement}</th>
                <th scope="col">{f.colState}</th>
                <th scope="col" className="num">{f.colConfirm}</th>
                <th scope="col" className="num">{f.colAssign}</th>
                <th scope="col" className="num">{f.colArrive}</th>
              </tr>
            </thead>
            <tbody>
              {report.incidents.map((i) => (
                <tr key={i.id}>
                  <td>
                    {dateTime(i.opened_at, lang)}
                    <br />
                    <code className="muted">{i.id}</code>
                  </td>
                  <td>{labelOf(t.incidentTypes, i.type, i.type)}</td>
                  <td>
                    <Badge tone={i.involvement === "witness" ? "neutral" : "danger"}>
                      {labelOf(f.involvement, i.involvement, i.involvement)}
                    </Badge>
                  </td>
                  <td>
                    <Badge tone={STATE_TONE[i.state] ?? "neutral"}>{labelOf(t.states, i.state, i.state)}</Badge>
                  </td>
                  <td className="num">{formatDuration(i.delays.to_confirm_s)}</td>
                  <td className="num">{formatDuration(i.delays.to_assign_s)}</td>
                  <td className="num">{formatDuration(i.delays.to_arrive_s)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted">{f.privacy}</p>
    </>
  );
}

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className="tile">
      <span className="tile__value">{value}</span>
      <span className="tile__label">{label}</span>
    </div>
  );
}
