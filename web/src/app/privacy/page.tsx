import type { Metadata } from "next";
import { headers } from "next/headers";
import { TopBar } from "@/components/layout";
import { privacyContact } from "@/lib/contact";
import { messages, pickLang } from "@/lib/i18n";
import "@/styles/privacy.css";

export const metadata: Metadata = { title: "KinGuard — Vos données / Your data" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/**
 * What KinGuard does with personal data (#73): the privacy policy that Google Play asks
 * for, and the information a person must receive when their data is collected. The texts say
 * what the code does: docs/privacy.md lists where each promise is kept.
 */
export default async function PrivacyPage({ searchParams }: Props) {
  const [query, head] = await Promise.all([searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  const p = t.privacy;
  const contact = privacyContact();
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      <header className="section">
        <h1>{p.title}</h1>
        <p>{p.lead}</p>
        <p className="muted">{p.updated}</p>
      </header>
      {p.sections.map((section) => (
        <section key={section.title} className="section">
          <h2 className="section__title">{section.title}</h2>
          <ul className="privacy__list">
            {section.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      ))}
      <section className="section">
        <h2 className="section__title">{p.contactTitle}</h2>
        <p>{p.controller}</p>
        <p>
          {contact ? (
            <>
              {p.contact} <a href={contact.href}>{contact.label}</a>
            </>
          ) : (
            p.contactMissing
          )}
        </p>
        <p>{p.authority}</p>
      </section>
    </main>
  );
}
