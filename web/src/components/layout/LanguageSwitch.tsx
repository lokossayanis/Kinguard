import { LinkButton } from "@/components/ui";
import type { Lang, Messages } from "@/lib/i18n";

/** A plain link to the same URL with the other language: works without JavaScript. */
export function LanguageSwitch({ lang, t }: { lang: Lang; t: Messages }) {
  const other: Lang = lang === "fr" ? "en" : "fr";
  return (
    <LinkButton variant="secondary" small href={`?lang=${other}`} hrefLang={other} lang={other}>
      {t.switchTo}
    </LinkButton>
  );
}
