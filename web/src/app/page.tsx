import { headers } from "next/headers";
import { TopBar } from "@/components/layout";
import { LinkButton } from "@/components/ui";
import { messages, pickLang } from "@/lib/i18n";

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

/** Entry page: the big button goes to the witness form; dispatchers have their own door. */
export default async function Home({ searchParams }: Props) {
  const lang = pickLang((await searchParams).lang, (await headers()).get("accept-language"));
  const t = messages(lang);
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      <section className="empty card">
        <h1 className="empty__title">{t.home.title}</h1>
        <p>{t.home.body}</p>
        <LinkButton href={`/report?lang=${lang}`} className="btn--danger btn--block">
          {t.home.report}
        </LinkButton>
      </section>
    </main>
  );
}
