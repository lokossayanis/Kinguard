# Architecture

Written at the Dec 6 pivot and kept up to date. API contract: [api/incidents-api.md](api/incidents-api.md); demo scenes: [demo.md](demo.md); measured results: [evaluation.md](evaluation.md).

## Flow

1. **Report** (PWA or Android). A report carries a position modelled on AML: latitude, longitude, accuracy in metres, source (`gps`, `network`, `saved_place`, `manual`), fix time, incident type, optional landmark text, optional saved-place label, device id. Sent to `POST /reports` over HTTPS.
   - Android: Fused Location Provider; offline queue; **SMS fallback** with a Plus Code (computed offline) and a short incident code when there is no data.
   - PWA: browser geolocation (HTTPS only, page must be open); no SMS fallback.
   - If GPS is off or weak, the person taps a **saved place** ("Home", "Work", "Chosen maternity"). Saved places live on the phone only.
2. **Fusion** (`backend/app/incidents/fusion.py`). A new report joins the **nearest** open incident whose centroid is within a radius (default 150 m, widened by the report's accuracy, counted up to 350 m) and whose last report is less than 15 min old; otherwise it opens a new incident. Types must be compatible: equal, `road_crash` with `injury`, or `other` with anything (a precise type then replaces `other`). The centroid is the precision-weighted mean of the witnesses' positions, the most precise one of each. The same **person** never counts twice: several phones on one account, or several browsers on one network, are one witness (rules and measured limits: [hoax-tests.md](hoax-tests.md)). Incidents are never merged together: a dispatcher dismisses a duplicate. Reports are fused one at a time (a Postgres advisory lock), so witnesses arriving together never open two incidents. All values are settings (`KINGUARD_FUSION_*`).
3. **Confirmation.** States are monotonic: `reported → confirmed → assigned → en_route → arrived → closed`, plus `dismissed` by a dispatcher. Each witness weighs its reputation (paired phone, 1 by default) or `KINGUARD_FUSION_WEB_WEIGHT` (web witness, 1 by default); confidence is the sum of the witnesses' weights divided by 2, capped at 1. The incident is `confirmed` when confidence reaches 1, so at the second ordinary witness, or at once when a trusted responder (device role `partner` or `responder`) reports. Deterministic rules. Anti-hoax (#72): each incident dismissed as a hoax halves the weight of its senders for 30 days; a trusted responder stops confirming alone after two.
4. **Dispatch.** The web map shows unconfirmed (grey) and confirmed (red) incidents, simulated units around Cotonou, and the timers report → confirmation → assignment → arrival (the indicators of the Malawi 118 pilot). The dispatcher assigns a unit.
5. **Alerts** on confirmation or assignment:
   - **pre-alert sheet** for the receiving facility: a signed web link valid 72 h (what, where, when, ETA, pre-registered sheet if the victim has one);
   - **relative alert** by SMS with a signed link;
   - **nearest trained responders** (volunteer zem drivers on duty, registered by the team): one SMS to the 3 nearest within 1 km (`KINGUARD_RESPONDER_MAX`, `KINGUARD_RESPONDER_RADIUS_M`), once per incident, for a crash or an injury only. It gives the type, the distance and the landmark, or a map link without one; KinGuard adds no identity, but the landmark is the witness's own free text.
6. **Buyer view.** Incidents involving the buyer's fleet, median delays, CSV export for the insurer.

## Starting schema (Supabase, Postgres + PostGIS)

The anti-scam schema v1 (`backend/migrations/20261205120000_schema_v1.sql`, RLS checked in CI) is replaced by a v2 migration in #62; keep its patterns: hashed device tokens, Row Level Security on every table, backend-only tables.

`devices` (role: public, partner, responder, dispatcher, buyer; reputation), `reports` (position, accuracy, source, type, landmark, device), `incidents` (centroid, radius, state, confidence, type), `incident_events` (state changes with timestamps, for the timers), `units` (simulated ambulances, position), `facilities`, `responders` (volunteers: phone, usual place, on duty) and `responder_alerts` (who was asked for which incident, the answer), `share_links` are stateless signed tokens (no table).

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
- Anti-hoax (#72): at most 3 new incidents per sender in 10 minutes; the per-IP limit on `POST /reports` does not apply to paired phones. The server stores a keyed hash of the sender's network, never the address, and forgets it after a day.
- Rate limits per device and per IP on `POST /reports`; signed links give read-only access to one incident and expire after 72 h.
- Retention: raw reports, live positions and exact places deleted after 30 days, by the service itself; the times of each step and the area within about 1 km stay, for the delays. Inventory, and what the APDP declaration needs: [privacy.md](privacy.md).
- No secrets in Git, no LLM, no real third-party data.

## Technical constraints to know

- **Android**: the position of a victim is updated by a foreground service during their own open incident, with a notification and a stop button, every 30 s at most and only when it says something new ([android/README.md](../android/README.md)); ship through Google Play testing tracks. `ACCESS_FINE_LOCATION` only; no background location permission outside an incident. Sending SMS from the app needs `SEND_SMS`: check Play policy, otherwise open the SMS app pre-filled.
- **PWA**: geolocation only over HTTPS and while the page is open; installable on Android Chrome.
- **Maps**: choose tiles with a licence that allows the demo (OpenStreetMap-based providers); no key in Git.
