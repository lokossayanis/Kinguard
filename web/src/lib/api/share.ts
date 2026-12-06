/** Reading a trusted-person link: `GET /share/{token}`, or the mock cases offline. */
import { apiBaseUrl, apiGet, RequestError } from "./client";
import { mockSharedCase } from "./mock";
import type { SharedCase } from "./types";

export type ShareResult =
  | { kind: "ok"; share: SharedCase }
  | { kind: "expired" }
  | { kind: "not_found" }
  | { kind: "unavailable" };

// Tokens are URL-safe base64 with dots. Anything else is not a link we issued: answer
// "not found" without calling the API, so junk URLs cost nothing.
const TOKEN = /^[A-Za-z0-9._-]{1,512}$/;

export async function getSharedCase(token: string): Promise<ShareResult> {
  if (!TOKEN.test(token)) return { kind: "not_found" };
  if (!apiBaseUrl()) return mockSharedCase(token);
  try {
    const share = await apiGet<SharedCase>(`/share/${encodeURIComponent(token)}`);
    // The server checks expiry too; this guards against a clock skew on its side.
    if (Date.parse(share.expires_at) <= Date.now()) return { kind: "expired" };
    return { kind: "ok", share };
  } catch (error) {
    if (!(error instanceof RequestError)) throw error;
    if (error.status === 410) return { kind: "expired" };
    // 404 for a bad signature, an unknown case or another account's case: same answer.
    if (error.status === 404) return { kind: "not_found" };
    console.error("share lookup failed", error.status, error.code);
    return { kind: "unavailable" };
  }
}
