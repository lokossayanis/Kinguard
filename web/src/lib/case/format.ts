/** Dates of the case, shown in the protected user's time zone (they live the story there). */
import type { Lang } from "../i18n";

const LOCALE: Record<Lang, string> = { fr: "fr-FR", en: "en-GB" };
const DAY_MS = 86_400_000;

function safeZone(zone: string): string {
  try {
    new Intl.DateTimeFormat("en", { timeZone: zone });
    return zone;
  } catch {
    // An unknown zone from the server must not break the page: fall back to UTC.
    return "UTC";
  }
}

export function formatDateTime(iso: string, lang: Lang, zone: string): string {
  return new Intl.DateTimeFormat(LOCALE[lang], {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: safeZone(zone),
  }).format(new Date(iso));
}

/** Calendar span in whole days, at least 1: "over 1 day" for a same-day scam. */
export function daySpan(fromIso: string, toIso: string): number {
  return Math.max(1, Math.ceil((Date.parse(toIso) - Date.parse(fromIso)) / DAY_MS));
}

export function listOf(words: string[], lang: Lang): string {
  return new Intl.ListFormat(LOCALE[lang], { type: "conjunction" }).format(words);
}
