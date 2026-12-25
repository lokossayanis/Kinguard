"use server";

/**
 * Server Functions of the dispatch console. They run on this web server, read the
 * console's token from its httpOnly cookie, and call the API. Next.js checks that the
 * request comes from this site's own pages (Origin header), which covers CSRF.
 */
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { act, facilityLink, pairConsole, unpairConsole, type Action, type ActionResult, type FacilityLinkResult } from "@/lib/api/dispatch";
import { clearSession, readSession, saveSession } from "@/lib/dispatch/session";
import { pickLang } from "@/lib/i18n";

export type PairState = { error: "bad_code" | "rate_limited" | "unavailable" | null };

export async function pairAction(_prev: PairState, form: FormData): Promise<PairState> {
  const code = String(form.get("code") ?? "").replace(/\D/g, "");
  const lang = pickLang(String(form.get("lang") ?? ""), (await headers()).get("accept-language"));
  if (code.length !== 6) return { error: "bad_code" };
  const result = await pairConsole(code, lang);
  if (result.kind !== "ok") return { error: result.kind };
  await saveSession(result.pair.device_token, result.pair.device_id);
  redirect(`/dispatch?lang=${lang}`);
}

export async function signOutAction(form: FormData): Promise<void> {
  const session = await readSession();
  if (session) await unpairConsole(session.token);
  await clearSession();
  const lang = form.get("lang") === "en" ? "en" : "fr";
  redirect(`/dispatch/login?lang=${lang}`);
}

export async function incidentAction(incidentId: string, action: Action): Promise<ActionResult> {
  const session = await readSession();
  if (!session) return { kind: "signed_out" };
  return act(session.token, incidentId, action);
}

export async function facilityLinkAction(incidentId: string): Promise<FacilityLinkResult> {
  const session = await readSession();
  if (!session) return { kind: "signed_out" };
  return facilityLink(session.token, incidentId);
}
