"use server";

/** Server Functions of the fleet console (#70): same pairing as the dispatch console. */
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import type { PairState } from "@/app/dispatch/actions";
import { pairConsole, unpairConsole } from "@/lib/api/dispatch";
import { clearSession, readSession, saveSession } from "@/lib/dispatch/session";
import { pickLang } from "@/lib/i18n";

export async function pairFleetAction(_prev: PairState, form: FormData): Promise<PairState> {
  const code = String(form.get("code") ?? "").replace(/\D/g, "");
  const lang = pickLang(String(form.get("lang") ?? ""), (await headers()).get("accept-language"));
  if (code.length !== 6) return { error: "bad_code" };
  const result = await pairConsole(code, lang);
  if (result.kind !== "ok") return { error: result.kind };
  await saveSession(result.pair.device_token, result.pair.device_id, "fleet");
  redirect(`/fleet?lang=${lang}`);
}

export async function signOutFleetAction(form: FormData): Promise<void> {
  const session = await readSession("fleet");
  if (session) await unpairConsole(session.token);
  await clearSession("fleet");
  redirect(`/fleet/login?lang=${form.get("lang") === "en" ? "en" : "fr"}`);
}
