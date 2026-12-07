/** Reading a signed link (#68): `GET /share/{token}`, or the demo sheets offline. */
import "server-only";
import { apiBaseUrl, apiGet, RequestError } from "./client";
import { mockShare } from "./mock";
import type { ShareView } from "./types";

export type ShareResult =
  /** `at`: when this server read it (ms), the "now" of the rendered page. */
  | { kind: "ok"; share: ShareView; at: number }
  | { kind: "expired" }
  | { kind: "not_found" }
  | { kind: "unavailable" };

// Tokens are `v1.<payload>.<mac>` in URL-safe base64 (backend/app/core/sharelinks.py).
// Anything else is not a link we issued: "not found" without calling the API.
const TOKEN = /^[A-Za-z0-9._-]{1,512}$/;

export async function getShare(token: string): Promise<ShareResult> {
  if (!TOKEN.test(token)) return { kind: "not_found" };
  if (!apiBaseUrl()) return mockShare(token);
  try {
    const share = await apiGet<ShareView>(`/share/${encodeURIComponent(token)}`);
    // The server checks expiry too; this guards against a clock skew on its side.
    if (Date.parse(share.expires_at) <= Date.now()) return { kind: "expired" };
    return { kind: "ok", share, at: Date.now() };
  } catch (error) {
    if (!(error instanceof RequestError)) throw error;
    if (error.status === 410) return { kind: "expired" };
    // 404: bad signature or unknown incident, same answer. 429: too many wrong links.
    if (error.status === 404 || error.status === 429) return { kind: "not_found" };
    console.error("share lookup failed", error.status, error.code);
    return { kind: "unavailable" };
  }
}
