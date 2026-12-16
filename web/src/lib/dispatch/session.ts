/**
 * A console's identity (dispatch #66, fleet #70): a paired device whose token lives in an
 * httpOnly cookie scoped to the console's path. Browser JavaScript never sees the token;
 * only this web server sends it to the API.
 */
import "server-only";
import { cookies } from "next/headers";

export type ConsoleScope = "dispatch" | "fleet";

/** One shift. After that the console pairs again with a new code. */
const MAX_AGE_S = 12 * 3600;

function names(scope: ConsoleScope) {
  const prefix = scope === "dispatch" ? "kg_console" : "kg_fleet";
  return { token: prefix, device: `${prefix}_device`, path: `/${scope}` };
}

function options(scope: ConsoleScope) {
  return {
    httpOnly: true,
    // Browsers accept Secure cookies on http://localhost, so this holds in dev too.
    secure: true,
    sameSite: "strict" as const,
    path: names(scope).path,
    maxAge: MAX_AGE_S,
  };
}

export interface ConsoleSession {
  token: string;
  deviceId: string | null;
}

export async function readSession(scope: ConsoleScope = "dispatch"): Promise<ConsoleSession | null> {
  const jar = await cookies();
  const n = names(scope);
  const token = jar.get(n.token)?.value;
  if (!token) return null;
  return { token, deviceId: jar.get(n.device)?.value ?? null };
}

/** Server Functions and Route Handlers only: cookies cannot be set while rendering. */
export async function saveSession(token: string, deviceId: string, scope: ConsoleScope = "dispatch"): Promise<void> {
  const jar = await cookies();
  const n = names(scope);
  jar.set(n.token, token, options(scope));
  // Not secret: shown so the admin knows which device to give the console role.
  jar.set(n.device, deviceId, options(scope));
}

export async function clearSession(scope: ConsoleScope = "dispatch"): Promise<void> {
  const jar = await cookies();
  const n = names(scope);
  jar.delete({ name: n.token, path: n.path });
  jar.delete({ name: n.device, path: n.path });
}
