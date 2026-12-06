# KinGuard web: the case page (#24)

One read-only page, `/case/{token}`, that the trusted person opens from the alert. No
account, no login: the link itself is the secret, and it expires after 72 hours.

Next.js 16 (App Router), React 19, TypeScript strict, plain CSS. Rendered on the
server with no client JavaScript of its own, so it opens fast on an entry-level phone.

## Run it

```bash
cd web
npm install
npm run dev          # http://localhost:3000/case/demo
```

Without `KINGUARD_API_URL` the page serves mock cases, produced by the real case engine
on the eval scenarios (`scripts/make_fixture.py`):

| URL | Shows |
|---|---|
| `/case/demo` | The hero task scam: 8 messages, SMS → WhatsApp → Telegram, unlock fee |
| `/case/demo-send-back` | "I sent it by mistake, send it back" (fast path) |
| `/case/demo-expired` | The expired-link screen |
| `/case/anything-else` | The unknown-link screen |
| `/design-system` | Every primitive in every state (visual check) |

Add `?lang=en` or `?lang=fr` to force a language; otherwise the browser language
decides, and French is the default.

With the backend: `KINGUARD_API_URL=http://localhost:8000 npm run dev`.

Checks: `npm run lint`, `npm run typecheck`, `npm run build`.

## What the page shows

1. The headline by alert level, the number of linked messages, their channels, the risk.
2. What to do now, with specific advice when the case contains an unlock fee, a
   "send it back" request, a request for a code, impersonation or secrecy.
3. The stage bar: first contact → trust → isolation → pressure → money request.
4. The timeline: channel, time (in the protected user's time zone), stage, warning
   signs, and why each message was linked to the case.

It never shows message text: the backend does not store it. Everything on the page
comes from enums, which React renders as text. `react/no-danger` is an ESLint error.

## Backend contract (#54)

The phone asks `POST /cases/{id}/share` for a link (`path` = `/case/{token}`); the page
reads `GET /share/{token}`, a public route (no device token):

```json
{
  "case": { "...": "same shape as GET /cases/{id} (backend/app/ingest/cases.py)" },
  "expires_at": "2026-12-11T11:00:00Z",
  "time_zone": "Africa/Porto-Novo"
}
```

- The token is signed by the backend (HMAC, key derived from its entity secret) over the
  case id, the owner and the expiry. 72 h validity. The alert flow (#23) will issue the
  same links.
- `404` for a bad signature or an unknown case. `410`
  for a valid but expired token. Same error envelope as the rest of the API.
- If the case was merged, the route follows `merged_into` and returns the target case.
- Wrong links are rate-limited per IP (`429`), like `/pair`.

## Privacy

- `Referrer-Policy: no-referrer`: the token in the URL never leaks to another site.
- `Cache-Control: private, no-store`, `noindex`: no copy in a shared cache, no search
  engine.
- System fonts only: no font CDN learns who opened a case.
- The token only travels server to server; it is not in any client script.

## Layout

```
src/app/case/[token]/page.tsx   the route (server component)
src/components/ui/              primitives: Badge, Callout, Card, EmptyState, LinkButton
src/components/case/            the case screen, one component per block
src/lib/api/                    the only network code: client, types, share, mock + fixtures
src/lib/i18n/                   fr and en texts, typed so both languages stay complete
src/lib/case/                   advice rules and date formatting
src/styles/tokens.css           every color and size, with measured contrast ratios
```

## Known limits

- The page calls the API from the web server, so the backend sees one IP for every
  visitor: its wrong-link limit is shared by all of them. Before a public launch, forward
  the visitor IP from a trusted proxy header.
- Links cannot be revoked before they expire (stateless tokens, see #54).
