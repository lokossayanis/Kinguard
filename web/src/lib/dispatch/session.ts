/**
 * The dispatch console's identity: a paired device whose token lives in an httpOnly cookie.
 * Browser JavaScript never sees the token; only this web server sends it to the API.
 */
import "server-only";
import { cookies } from "next/headers";

const TOKEN_COOKIE = "kg_console";
const DEVICE_COOKIE = "kg_console_device";
/** One shift. After that the console pairs again with a new code. */
const MAX_AGE_S = 12 * 3600;

const BASE = {
  httpOnly: true,
  // Browsers accept Secure cookies on http://localhost, so this holds in dev too.
  secure: true,
  sameSite: "strict" as const,
  path: "/dispatch",
  maxAge: MAX_AGE_S,
};

export interface ConsoleSession {
  token: string;
  deviceId: string | null;
}

export async function readSession(): Promise<ConsoleSession | null> {
  const jar = await cookies();
  const token = jar.get(TOKEN_COOKIE)?.value;
  if (!token) return null;
  return { token, deviceId: jar.get(DEVICE_COOKIE)?.value ?? null };
}

/** Server Functions and Route Handlers only: cookies cannot be set while rendering. */
export async function saveSession(token: string, deviceId: string): Promise<void> {
  const jar = await cookies();
  jar.set(TOKEN_COOKIE, token, BASE);
  // Not secret: shown so the admin knows which device to give the dispatcher role.
  jar.set(DEVICE_COOKIE, deviceId, BASE);
}

export async function clearSession(): Promise<void> {
  const jar = await cookies();
  jar.delete({ name: TOKEN_COOKIE, path: BASE.path });
  jar.delete({ name: DEVICE_COOKIE, path: BASE.path });
}
