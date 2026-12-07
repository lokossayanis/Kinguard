/**
 * Two languages, chosen on the server: `?lang=` first (the language link), then the
 * browser's Accept-Language, then French (the first market is Benin).
 */
import { en } from "./en";
import { fr } from "./fr";
import type { Messages } from "./messages";

export type Lang = "fr" | "en";
export type { Messages };

const MESSAGES: Record<Lang, Messages> = { fr, en };
const DEFAULT_LANG: Lang = "fr";

export function messages(lang: Lang): Messages {
  return MESSAGES[lang];
}

export function pickLang(query: string | string[] | undefined, acceptLanguage: string | null): Lang {
  const asked = Array.isArray(query) ? query[0] : query;
  if (asked === "fr" || asked === "en") return asked;
  // "en-GB,en;q=0.9,fr;q=0.8": the first tag we support wins (browsers list by preference).
  for (const part of (acceptLanguage ?? "").split(",")) {
    const tag = part.trim().slice(0, 2).toLowerCase();
    if (tag === "fr" || tag === "en") return tag;
  }
  return DEFAULT_LANG;
}

/**
 * Label of a server enum value. The server may add values before this page knows them:
 * show a neutral word instead of `undefined` or a crash.
 */
export function labelOf<K extends string>(dict: Record<K, string>, key: string, fallback: string): string {
  return Object.hasOwn(dict, key) ? dict[key as K] : fallback;
}

/** Fills `{name}` placeholders: `fill("{n} witnesses", { n: 2 })`. Unknown keys stay as is. */
export function fill(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (all, key: string) => (key in vars ? String(vars[key]) : all));
}
