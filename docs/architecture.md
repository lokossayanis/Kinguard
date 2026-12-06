# Architecture

Short version, written at the Dec 6 pivot. Endpoints are a draft until the backend lands: see [api/incidents-api.md](api/incidents-api.md).

## Flow

1. **Report** (PWA or Android). A report carries a position modelled on AML: latitude, longitude, accuracy in metres, source (`gps`, `network`, `saved_place`, `manual`), fix time, incident type, optional landmark text, optional saved-place label, device id. Sent to `POST /reports` over HTTPS.
   - Android: Fused Location Provider; offline queue; **SMS fallback** with a Plus Code (computed offline) and a short incident code when there is no data.
   - PWA: browser geolocation (HTTPS only, page must be open); no SMS fallback.
   - If GPS is off or weak, the person taps a **saved place** ("Home", "Work", "Chosen maternity"). Saved places live on the phone only.
2. **Fusion.** A new report joins an open incident when it is within a radius (default 150 m, widened by the report's accuracy) and a time window (default 15 min) of it; otherwise it opens a new incident. Reports from the same device never count twice.
3. **Confirmation.** States are monotonic: `reported → confirmed → assigned → en_route → arrived → closed`, plus `dismissed` by a dispatcher. An incident is `confirmed` at the second report from a distinct device, or at once when a trusted responder (partner driver, first responder) validates it. Deterministic rules; a device that sends many dismissed reports loses weight (anti-hoax).
4. **Dispatch.** The web map shows unconfirmed (grey) and confirmed (red) incidents, simulated units around Cotonou, and the timers report → confirmation → assignment → arrival (the indicators of the Malawi 118 pilot). The dispatcher assigns a unit.
5. **Alerts** on confirmation or assignment:
   - **pre-alert sheet** for the receiving facility: a signed web link valid 72 h (what, where, when, ETA, pre-registered sheet if the victim has one);
   - **relative alert** by SMS with a signed link;
   - **nearby partner drivers** notified to help or guide the ambulance.
6. **Buyer view.** Incidents involving the buyer's fleet, median delays, CSV export for the insurer.

## Starting schema (Supabase, Postgres + PostGIS)

The anti-scam schema v1 (`backend/migrations/20261205120000_schema_v1.sql`, RLS checked in CI) is replaced by a v2 migration in #62; keep its patterns: hashed device tokens, Row Level Security on every table, backend-only tables.

`devices` (role: public, partner, responder, dispatcher; reputation), `reports` (position, accuracy, source, type, landmark, device), `incidents` (centroid, radius, state, confidence, type), `incident_events` (state changes with timestamps, for the timers), `units` (simulated ambulances, position), `facilities`, `share_links` are stateless signed tokens (no table).

## What we reuse from the anti-scam version

| Before | After |
|---|---|
| Case engine linking items across channels | Incident fusion linking reports across devices |
| Monotonic stage machine (stage never goes down) | Monotonic incident states |
| Alert to the trusted person | Alert to the relative and nearby drivers |
| Signed 72 h case link + read-only web page | Pre-alert sheet for the facility |
| Device pairing and token, offline queue on Android | Same |
| Web design system, FR/EN, API layer | Same, plus the map |

## Security and privacy

- Position only at alert time, plus updates while the incident is open; never continuous tracking.
- Saved places never stored on the server outside an alert.
- Every position shown with its source and accuracy; when a saved place and the live GPS are far apart, both are shown with the gap.
- Rate limits per device and per IP on `POST /reports`; signed links give read-only access to one incident and expire after 72 h.
- Retention: raw reports deleted after 30 days; only aggregate delays kept.
- No secrets in Git, no LLM, no real third-party data.

## Technical constraints to know

- **Android**: background location needs a foreground service during an active incident; ship through Google Play testing tracks. `ACCESS_FINE_LOCATION` only; no background location permission outside an incident. Sending SMS from the app needs `SEND_SMS`: check Play policy, otherwise open the SMS app pre-filled.
- **PWA**: geolocation only over HTTPS and while the page is open; installable on Android Chrome.
- **Maps**: choose tiles with a licence that allows the demo (OpenStreetMap-based providers); no key in Git.
