import type { Metadata } from "next";
import { headers } from "next/headers";
import { PairForm } from "@/components/dispatch/PairForm";
import { TopBar } from "@/components/layout";
import { messages, pickLang } from "@/lib/i18n";
import { pairFleetAction } from "../actions";
import "@/styles/dispatch.css";

export const metadata: Metadata = { title: "KinGuard — Flotte / Fleet" };

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function FleetLogin({ searchParams }: Props) {
  const [query, head] = await Promise.all([searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      <section className="card section">
        <h1 className="section__title">{t.fleet.title}</h1>
        {query.expired === "1" && <p className="geo geo--warn">{t.dispatch.signedOut}</p>}
        <p>{t.fleet.loginBody}</p>
        <PairForm lang={lang} t={t.dispatch} pair={pairFleetAction} />
      </section>
    </main>
  );
}
