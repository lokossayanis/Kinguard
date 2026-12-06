import { Badge } from "@/components/ui";
import type { TimelineItem } from "@/lib/api/types";
import { formatDateTime } from "@/lib/case/format";
import { labelOf, type Lang, type Messages } from "@/lib/i18n";

// Messages that ask for money or push hard get the red dot (with their text, never alone).
const ALARM_SIGNALS = new Set(["payment_request", "unlock_fee", "reversal_request", "credential_request", "threat"]);

interface EntryProps {
  item: TimelineItem;
  lang: Lang;
  zone: string;
  t: Messages;
}

export function TimelineEntry({ item, lang, zone, t }: EntryProps) {
  const alarm = item.signals.some((s) => ALARM_SIGNALS.has(s));
  // The engine can link on the same kind twice (two phone numbers): say it once.
  const reasons = [...new Set(item.linked_by)].map((r) => labelOf(t.link, r, t.unknown));
  return (
    <li className={`entry${alarm ? " entry--alarm" : ""}`}>
      <span className="entry__dot" aria-hidden="true" />
      <article className="entry__body">
        <p className="entry__head">
          <span className="entry__channel">{labelOf(t.channel, item.channel, t.unknown)}</span>
          <time className="muted" dateTime={item.at}>{formatDateTime(item.at, lang, zone)}</time>
          <Badge tone={alarm ? "danger" : "neutral"}>{labelOf(t.stage, item.stage, t.unknown)}</Badge>
        </p>
        {item.signals.length > 0 && (
          <ul className="entry__signals">
            {item.signals.map((s) => <li key={s}>{labelOf(t.signal, s, t.unknown)}</li>)}
          </ul>
        )}
        <p className="muted">{t.linkedBy} {reasons.join(", ")}</p>
      </article>
    </li>
  );
}
