# KinGuard web

The web side of KinGuard (see the [root README](../README.md)):

- the **dispatch map** for the SAMU or the regulator (#66);
- the **witness PWA**, "Report an emergency", opened from a link, nothing to install (#67);
- the **pre-alert sheet** for the receiving facility and the relative, a signed 72 h link (#68);
- the **buyer view** for the partner fleet (#70).

Today it holds the base kept from the anti-scam version: design tokens with measured
contrast, UI primitives, FR/EN texts and the single API client. Owner: Victor.

Next.js 16 (App Router), React 19, TypeScript strict, plain CSS.

## Run it

```bash
cd web
npm install
npm run dev          # http://localhost:3000, design system at /design-system
```

With the backend: `KINGUARD_API_URL=http://localhost:8000 npm run dev`.
Add `?lang=en` or `?lang=fr` to force a language; otherwise the browser decides, French
by default.

Checks: `npm run lint`, `npm run typecheck`, `npm run build`.

## Layout

```
src/app/                  routes (server components by default)
src/components/ui/        primitives: Badge, Callout, Card, EmptyState, LinkButton
src/components/layout/    top bar and language switch
src/lib/api/              the only network code: client and contract types
src/lib/i18n/             fr and en texts, typed so both languages stay complete
src/styles/tokens.css     every color and size, with measured contrast ratios
```

## Rules

- No `fetch` outside `src/lib/api/`; no color or size outside `tokens.css`.
- `react/no-danger` is an ESLint error: server data is rendered as text only.
- Headers in `next.config.ts`: `Referrer-Policy: no-referrer`, `Cache-Control: private,
  no-store`, `noindex`, `X-Frame-Options: DENY`. Shared tokens must never leak to
  another site or a shared cache.
- System fonts only: no font CDN learns who opened a page.
