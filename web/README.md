# KinGuard web

The web side of KinGuard (see the [root README](../README.md)):

- the **dispatch map** for the SAMU or the regulator (#66);
- the **witness PWA**, "Report an emergency", opened from a link, nothing to install (#67);
- the **pre-alert sheet** for the receiving facility and the relative, a signed 72 h link (#68);
- the **buyer view** for the partner fleet (#70).

Owner: Victor. Base kept from the anti-scam version: design tokens with measured contrast,
UI primitives, FR/EN texts, the API client.

Next.js 16 (App Router), React 19, TypeScript strict, plain CSS.

## Run it

```bash
cd web
npm install
npm run dev          # http://localhost:3000, design system at /design-system
```

With the backend: `KINGUARD_API_URL=http://localhost:8000 npm run dev`, and start the
backend with `KINGUARD_CORS_ORIGINS='["http://localhost:3000"]'` (the report page posts from
the browser). Without `KINGUARD_API_URL` the report page runs in demo mode and says so.
Add `?lang=en` or `?lang=fr` to force a language; otherwise the browser decides, French
by default.

Checks: `npm run lint`, `npm run typecheck`, `npm run build`.

## Pages

| Path | For | Notes |
|---|---|---|
| `/` | everyone | entry, big "Report an emergency" button |
| `/report` | witnesses (#67) | installable PWA: type, position (GPS with accuracy, or a pin placed by hand), landmark, send |

### Witness PWA (#67)

- **Position:** the browser watches the position for up to 25 s and keeps the most precise
  fix (stops at 15 m). The browser does not say GPS or network: a fix within 100 m is sent
  as `gps`, coarser as `network`. Refused or not found: the witness taps the map
  (`source: manual`, accuracy = ground covered by ~15 px at that zoom; the first tap zooms
  in so a second tap is street-level).
- **Never lost:** the report waits in `localStorage` until the API accepts it, survives a
  reload, and is retried when the network comes back (`client_report_id` makes retries
  safe). Dropped after 1 h or once accepted.
- **One browser, one witness:** a random `client_id` drawn once and kept in
  `localStorage`; the backend stores only a keyed hash of it.
- **Installable:** `app/manifest.ts` + `public/sw.js`. The service worker caches only
  `/report` and the build files, never a shared link or a dispatch page. Registered in
  production builds only.
- **Tiles:** OpenStreetMap standard layer (`components/map/tiles.ts`), attribution on
  every map. Tiles alone send the origin as referrer (the OSM servers require one); the
  rest of the site sends none.

Test end to end: run the backend (in-memory store) and this app, open `/report` on two
phones, or in two browser profiles, near the same place: the second report answers
"Emergency confirmed".

## Layout

```
src/app/                  routes (server components by default)
src/components/ui/        primitives: Badge, Callout, Card, EmptyState, LinkButton
src/components/layout/    top bar and language switch
src/components/map/       Leaflet loading, OSM tiles, PinMap (one pin + accuracy circle)
src/components/report/    witness form (#67)
src/lib/api/              the only network code: server client, browser report sender
                          (reports.ts), contract types
src/lib/geo.ts            distances, manual pin accuracy
src/lib/i18n/             fr and en texts, typed so both languages stay complete
src/styles/tokens.css     every color and size, with measured contrast ratios
```

## Rules

- No `fetch` outside `src/lib/api/`; no color or size outside `tokens.css` (maps read
  their colors from the tokens at runtime).
- `react/no-danger` is an ESLint error: server data is rendered as text only.
- Headers in `next.config.ts`: `Referrer-Policy: no-referrer`, `Cache-Control: private,
  no-store`, `noindex`, `X-Frame-Options: DENY`. Shared tokens must never leak to
  another site or a shared cache.
- System fonts only: no font CDN learns who opened a page.
