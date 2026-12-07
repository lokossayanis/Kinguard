import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { DispatchConsole } from "@/components/dispatch/DispatchConsole";
import { TopBar } from "@/components/layout";
import { EmptyState } from "@/components/ui";
import { loadBoard } from "@/lib/api/dispatch";
import { readSession } from "@/lib/dispatch/session";
import { fill, messages, pickLang } from "@/lib/i18n";
import { signOutAction } from "./actions";
import "@/styles/dispatch.css";

export const metadata: Metadata = { title: "KinGuard — Régulation / Dispatch" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/**
 * Dispatch map (#66). The first board is rendered on the server; the console then polls
 * /dispatch/board. No session: the pairing page. A paired device without the dispatcher
 * role: says which device id the admin must promote.
 */
export default async function DispatchPage({ searchParams }: Props) {
  const [query, head] = await Promise.all([searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  const session = await readSession();
  if (!session) redirect(`/dispatch/login?lang=${lang}`);
  const result = await loadBoard(session.token);
  if (result.kind === "signed_out") redirect(`/dispatch/login?lang=${lang}&expired=1`);

  if (result.kind !== "ok") {
    const title = result.kind === "not_dispatcher" ? t.dispatch.notDispatcherTitle : t.unavailable.title;
    const body =
      result.kind === "not_dispatcher"
        ? fill(t.dispatch.notDispatcherBody, { device: session.deviceId ?? "?" })
        : t.dispatch.unavailable;
    return (
      <main className="page" lang={lang}>
        <TopBar lang={lang} t={t} />
        <EmptyState title={title}>
          <p>{body}</p>
          <p className="facts">
            <a className="btn btn--primary" href={`/dispatch?lang=${lang}`}>
              {t.dispatch.retry}
            </a>
          </p>
          <form action={signOutAction}>
            <input type="hidden" name="lang" value={lang} />
            <button type="submit" className="btn btn--secondary btn--small">
              {t.dispatch.signOut}
            </button>
          </form>
        </EmptyState>
      </main>
    );
  }

  return (
    <DispatchConsole
      lang={lang}
      t={t}
      initial={result.board}
      signOut={
        <form action={signOutAction}>
          <input type="hidden" name="lang" value={lang} />
          <button type="submit" className="btn btn--secondary btn--small">
            {t.dispatch.signOut}
          </button>
        </form>
      }
    />
  );
}
