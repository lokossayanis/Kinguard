import { headers } from "next/headers";
import { CaseView, ShareProblem, TopBar } from "@/components/case";
import { getSharedCase } from "@/lib/api/share";
import { messages, pickLang } from "@/lib/i18n";

type Props = {
  params: Promise<{ token: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

/**
 * The page a trusted person opens from the alert (#24). Rendered on the server, with
 * no client JavaScript of its own: it must open fast on an entry-level phone over 3G,
 * and the token never has to sit in client code.
 */
export default async function CasePage({ params, searchParams }: Props) {
  const [{ token }, query, head] = await Promise.all([params, searchParams, headers()]);
  const lang = pickLang(query.lang, head.get("accept-language"));
  const t = messages(lang);
  const result = await getSharedCase(token);
  return (
    <main className="page" lang={lang}>
      <TopBar lang={lang} t={t} />
      {result.kind === "ok"
        ? <CaseView share={result.share} lang={lang} t={t} />
        : <ShareProblem problem={result.kind} t={t} />}
    </main>
  );
}
