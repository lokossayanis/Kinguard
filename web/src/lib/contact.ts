/**
 * Where to write about personal data: an email address or a web page, from
 * KINGUARD_PRIVACY_CONTACT. Null when unset or unusable: the page then says so instead of
 * showing a dead link.
 */
export interface Contact {
  href: string;
  label: string;
}

export function privacyContact(value = process.env.KINGUARD_PRIVACY_CONTACT): Contact | null {
  const raw = value?.trim() ?? "";
  if (/^[^\s@:/?]+@[^\s@:/?]+\.[^\s@:/?]+$/.test(raw)) return { href: `mailto:${raw}`, label: raw };
  if (/^https:\/\/[^\s]+$/.test(raw)) return { href: raw, label: raw };
  return null;
}
