import type { Metadata } from "next";
import { headers } from "next/headers";
import { TopBar } from "@/components/layout";
import { AutoRefresh } from "@/components/share/AutoRefresh";
import { ShareProblem } from "@/components/share/ShareProblem";
import { ShareSheet } from "@/components/share/ShareSheet";
import { getShare } from "@/lib/api/share";
import { messages, pickLang } from "@/lib/i18n";
import "@/styles/share.css";

export const metadata: Metadata = { title: "KinGuard" };

type Props = {
  params: Promise<{ token: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

/** Refresh period of an open sheet: state and ETA move by the minute. */
const REFRESH_S = 30;

/**
 * The signed 72 h link (#68): the pre-alert sheet for the receiving facility, or the page
 * for the victim's relative. Rendered on the server: it must open fast on an entry-level
 * phone over 3G, and the token never sits in client code.
 */
export default async function SharePage({ params, searchParams }: Props) {
  const [{ token }, query, head] = await Promise.all([params, searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  const result = await getShare(token);
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      {result.kind === "ok" ? (
        <>
          <ShareSheet share={result.share} lang={lang} t={t} now={result.at} />
          <AutoRefresh seconds={REFRESH_S} />
        </>
      ) : (
        <ShareProblem problem={result.kind} t={t} />
      )}
    </main>
  );
}

