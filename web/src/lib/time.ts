/** Times on shared pages, in the incident's time zone (not the reader's phone setting). */
import type { Lang } from "@/lib/i18n";

const LOCALE: Record<Lang, string> = { fr: "fr-FR", en: "en-GB" };

/** "18:42", or "12 déc. 18:42" when not today in that zone. */
export function formatTime(iso: string, lang: Lang, timeZone: string, now = Date.now()): string {
  const date = new Date(iso);
  const day = (d: Date) => d.toLocaleDateString("en-CA", { timeZone });
  const time = date.toLocaleTimeString(LOCALE[lang], { timeZone, hour: "2-digit", minute: "2-digit" });
  if (day(date) === day(new Date(now))) return time;
  const dayText = date.toLocaleDateString(LOCALE[lang], { timeZone, day: "numeric", month: "short" });
  return `${dayText} ${time}`;
}

/** "9 min", "1 h 05": a rounded wait, never seconds. */
export function formatWait(seconds: number): string {
  const m = Math.max(1, Math.round(seconds / 60));
  if (m < 60) return `${m} min`;
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}
