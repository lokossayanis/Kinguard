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

Checks: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`.

## Pages

| Path | For | Notes |
|---|---|---|
| `/` | everyone | landing: background video that moves with the scroll, 3D story (report, confirm, dispatch, warn), three doors, report button always one tap away; readable without JavaScript, calm with reduced motion |
| `/report` | witnesses (#67) | installable PWA: type, position (GPS with accuracy, or a pin placed by hand), landmark, send |
| `/i/{token}` | receiving facility, victim's relative (#68) | signed 72 h link, read-only: what, where (map + landmark), when, ETA, pre-registered sheet (facility only); expired and unknown link screens |
| `/fleet` | partner fleet or its insurer (#70) | incidents with the fleet's drivers, median delays, CSV export; demo data without backend |
| `/privacy` | everyone, Google Play (#73) | what is collected, who sees it, for how long, rights; FR/EN. Contact address from `KINGUARD_PRIVACY_CONTACT`. Every promise is kept in code: [docs/privacy.md](../docs/privacy.md) |
| `/dispatch` | SAMU dispatcher (#66) | map, incident list and panel, assign, timers; needs a paired console with the `dispatcher` role |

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
"Emergency confirmed". Against a deployed API the two must be on **different networks**
(Wi-Fi and mobile data): web reports from one connection count as one witness
([docs/hoax-tests.md](../docs/hoax-tests.md)).

### Pre-alert sheet and relative link (#68)

- Server-rendered: opens fast on an entry-level phone, the token never reaches client
  code; only the map is client-side and gets coordinates. Re-rendered every 30 s while
  visible (state, ETA).
- The answer of `GET /share/{token}` is specified in
  [docs/api/incidents-api.md](../docs/api/incidents-api.md#shared-links). The medical
  sheet is shown only on a facility link; the API must leave it out of a relative's link.
- Times in the incident's time zone (`Africa/Porto-Novo`), not the reader's phone setting.
- Malformed tokens answer "not found" without calling the API; `410` → "expired".
- Demo without backend: `/i/demo-facility`, `/i/demo-relative`, `/i/demo-expired`.

### Buyer view (#70)

- Server-rendered, no client code: a GET form picks the period (`?from=&to=`, checked,
  last 30 days by default), six key figures (incidents, confirmed, driver victim, median
  delays to confirm, assign, arrive), the table, and **Export as CSV** (`/fleet/export`,
  built here from the same JSON; cells starting with `= + - @` are neutralised so the file
  cannot run formulas in a spreadsheet).
- Sign-in: same pairing as the dispatch console, own cookie scoped to `/fleet`; the device
  needs the `buyer` role (proposed in [docs/api/incidents-api.md](../docs/api/incidents-api.md#buyer-view-65-70), API #65).
- Without `KINGUARD_API_URL`: deterministic synthetic data, said on screen (for the video).

### Dispatch console (#66)

- **Sign in = pair the console**, like a phone: the admin issues a 6-digit code, the
  dispatcher types it at `/dispatch/login`. The device token goes into an `httpOnly`,
  `Secure`, `SameSite=Strict` cookie scoped to `/dispatch` for 12 h (one shift): browser
  JavaScript never sees it; only this server sends it to the API (Server Functions in
  `app/dispatch/actions.ts`, polling through `GET /dispatch/board`).
- **Then give it the role** (the page shows the device id to promote):

  ```bash
  curl -X PUT $API/admin/devices/<device_id>/role -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
       -H "Content-Type: application/json" -d '{"role": "dispatcher"}'
  curl -X PUT $API/admin/units/amb-1 -H "X-Admin-Token: $KINGUARD_ADMIN_TOKEN" \
       -H "Content-Type: application/json" -d '{"name": "Ambulance 1", "lat": 6.3613, "lon": 2.4290}'
  ```
- **Map:** grey dot = reported, red = confirmed, dashed circle = fusion radius; squares =
  units (green free, amber busy). The selected incident shows every report position with
  its accuracy, the latest live position (red ring) and a line to its unit.
- **List order:** confirmed without a unit first, then reported (confirm or dismiss), then
  units on the way; oldest first. New incidents are marked "New" for a minute.
- **Panel:** reports with role, source (GPS / network / saved place / pin), accuracy,
  landmark; a warning when a saved place is far from a live position (distance beyond both
  accuracies + 150 m); the 3 nearest free units with distance and an ETA *estimate*
  (straight line × 1.3 at 30 km/h, said on screen); confirm, assign, en route, on scene,
  close; dismiss asks why (a hoax costs its senders weight, a duplicate or an honest
  mistake does not). Timers count from the first report.
- Polls every 4 s while the tab is visible; says how old the data is, in red when the API
  does not answer. A 409 (another dispatcher acted first) refreshes and says so.
- Rules in `lib/dispatch/logic.ts`, unit-tested: `npm test`.

## Landing media

The hero video lives in `public/media/` as `hero-720.mp4`, `hero-480.mp4` (phones) and
`hero-poster.jpg`. Re-encode a new source with `scripts/encode-hero.sh source.mp4`: it puts a
keyframe every 6 frames, which scroll scrubbing needs. `/media/*` is cached for an hour by browsers.

## Layout

```
src/app/                  routes (server components by default)
src/components/ui/        primitives: Badge, Callout, Card, EmptyState, LinkButton
src/components/layout/    top bar and language switch
src/components/map/       Leaflet loading, OSM tiles, PinMap (one pin + accuracy circle)
src/components/landing/   landing islands: HeroScrub (scrubbed video), StoryScene + cityScene
                          (three.js, loaded near the section only), SmoothScroll, Spotlight
src/components/report/    witness form (#67)
src/components/dispatch/  console, map, incident list and panel (#66)
src/components/share/     pre-alert sheet and relative page (#68)
src/components/fleet/     buyer view (#70)
src/lib/fleet/            medians, period, CSV (tested)
src/lib/dispatch/         console rules (logic.ts, tested) and session cookie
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
