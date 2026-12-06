import { headers } from "next/headers";
import { TopBar } from "@/components/layout";
import { EmptyState } from "@/components/ui";
import { messages, pickLang } from "@/lib/i18n";

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/** Placeholder until the witness PWA (#67) and the dispatch map (#66) land. */
export default async function Home({ searchParams }: Props) {
  const lang = pickLang((await searchParams).lang, (await headers()).get("accept-language"));
  const t = messages(lang);
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      <EmptyState title={t.home.title}>
        <p>{t.home.body}</p>
      </EmptyState>
    </main>
  );
}
