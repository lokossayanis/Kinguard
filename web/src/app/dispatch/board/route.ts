/**
 * `GET /dispatch/board`: what the console polls every few seconds. Same-origin only (the
 * cookie is SameSite=Strict and scoped to /dispatch); the token never reaches the browser.
 */
import { loadBoard } from "@/lib/api/dispatch";
import { readSession } from "@/lib/dispatch/session";

export const dynamic = "force-dynamic";

export async function GET(): Promise<Response> {
  const session = await readSession();
  if (!session) return Response.json({ kind: "signed_out" }, { status: 401 });
  const result = await loadBoard(session.token);
  const status = result.kind === "ok" ? 200 : result.kind === "signed_out" ? 401 : result.kind === "not_dispatcher" ? 403 : 502;
  return Response.json(result, { status, headers: { "Cache-Control": "no-store" } });
}
