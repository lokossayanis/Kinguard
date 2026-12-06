import type { Lang, Messages } from "@/lib/i18n";
import { LanguageSwitch } from "./LanguageSwitch";

export function TopBar({ lang, t }: { lang: Lang; t: Messages }) {
  return (
    <header className="topbar">
      <span className="brand">{t.brand}</span>
      <LanguageSwitch lang={lang} t={t} />
    </header>
  );
}
