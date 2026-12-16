import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { FleetView } from "@/components/fleet/FleetView";
import { TopBar } from "@/components/layout";
import { Callout, EmptyState } from "@/components/ui";
import { loadFleet } from "@/lib/api/fleet";
import { readSession } from "@/lib/dispatch/session";
import { parsePeriod } from "@/lib/fleet/logic";
import { fill, messages, pickLang } from "@/lib/i18n";
import { signOutFleetAction } from "./actions";
import "@/styles/fleet.css";

export const metadata: Metadata = { title: "KinGuard — Flotte / Fleet" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/**
 * Buyer view (#70): incidents involving the partner's fleet, median delays, CSV export.
 * Server-rendered, no client code: a plain GET form changes the period.
 */
export default async function FleetPage({ searchParams }: Props) {
  const [query, head] = await Promise.all([searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  const session = await readSession("fleet");
  const result = await loadFleet(session?.token ?? null, ...periodOf(query));
  if (result.kind === "signed_out") redirect(`/fleet/login?lang=${lang}${session ? "&expired=1" : ""}`);

  const signOut = session && (
    <form action={signOutFleetAction}>
      <input type="hidden" name="lang" value={lang} />
      <button type="submit" className="btn btn--secondary btn--small">
        {t.dispatch.signOut}
      </button>
    </form>
  );

  return (
    <main className="page page--wide" lang={lang}>
      <TopBar lang={lang} t={t} />
      {result.kind === "ok" ? (
        <>
          {result.demo && <Callout tone="warn" title={t.fleet.demo} role="status" />}
          <FleetView report={result.report} lang={lang} t={t} />
          {signOut}
        </>
      ) : (
        <EmptyState title={result.kind === "not_buyer" ? t.fleet.notBuyerTitle : t.unavailable.title}>
          <p>
            {result.kind === "not_buyer"
              ? fill(t.fleet.notBuyerBody, { device: session?.deviceId ?? "?" })
              : t.unavailable.body}
          </p>
          {signOut}
        </EmptyState>
      )}
    </main>
  );
}

function periodOf(query: Record<string, string | string[] | undefined>): [string, string] {
  const p = parsePeriod(query.from, query.to, Date.now());
  return [p.from, p.to];
}
