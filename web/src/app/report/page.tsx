import type { Metadata } from "next";
import { headers } from "next/headers";
import { TopBar } from "@/components/layout";
import { Callout } from "@/components/ui";
import { ReportFlow } from "@/components/report/ReportFlow";
import { publicApiBaseUrl } from "@/lib/api/client";
import { messages, pickLang } from "@/lib/i18n";
import "@/styles/report.css";

export const metadata: Metadata = {
  title: "KinGuard — Signaler une urgence / Report an emergency",
  manifest: "/manifest.webmanifest",
};

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/**
 * Witness PWA (#67): opened from a link shared on WhatsApp, nothing to install. The page
 * is rendered on the server in the reader's language; the form itself runs in the
 * browser because it needs the phone's position.
 */
export default async function ReportPage({ searchParams }: Props) {
  const [query, head] = await Promise.all([searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  const apiBase = publicApiBaseUrl();
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      <header className="section">
        <h1 className="report__title">{t.report.title}</h1>
        <p>{t.report.intro}</p>
        <p className="muted">{t.report.callFirst}</p>
        <p className="muted">
          {t.report.privacyNotice} <a href={`/privacy?lang=${lang}`}>{t.privacy.link}</a>
        </p>
      </header>
      {!apiBase && <Callout tone="warn" title={t.report.demoMode} role="status" />}
      <ReportFlow lang={lang} t={t.report} typeLabels={t.incidentTypes} apiBase={apiBase} />
      <p className="muted">{t.report.install}</p>
    </main>
  );
}
