import { useId } from "react";
import type { TimelineItem } from "@/lib/api/types";
import type { Lang, Messages } from "@/lib/i18n";
import { TimelineEntry } from "./TimelineEntry";

interface TimelineProps {
  items: TimelineItem[];
  lang: Lang;
  zone: string;
  t: Messages;
}

export function Timeline({ items, lang, zone, t }: TimelineProps) {
  const titleId = useId();
  // The API returns items in insertion order; sort by time so a late-shared message
  // (manual share of an old SMS) lands where it happened.
  const sorted = [...items].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  return (
    <section className="card section" aria-labelledby={titleId}>
      <h2 id={titleId} className="section__title">{t.timelineTitle}</h2>
      <p className="muted">{t.timelineHint} {t.timesIn(zone)}</p>
      <ol className="timeline">
        {sorted.map((item) => (
          <TimelineEntry key={item.item_id} item={item} lang={lang} zone={zone} t={t} />
        ))}
      </ol>
    </section>
  );
}
