import type { Lang, Messages } from "@/lib/i18n";
import { LanguageSwitch } from "./LanguageSwitch";

export function TopBar({ lang, t }: { lang: Lang; t: Messages }) {
  return (
    <header className="topbar">
      <a href={`/?lang=${lang}`} className="brand">
        <span className="brand__mark" aria-hidden="true" />
        {t.brand}
      </a>
      <LanguageSwitch lang={lang} t={t} />
    </header>
  );
}
