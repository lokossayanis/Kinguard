# Incidents API (draft)

Draft contract agreed at the Dec 6 pivot, to be refined by the backend (Darel). Same error envelope as the rest of the API: `{"error": {"code": "...", "message": "..."}}`. Times are ISO 8601 UTC.

## Report an emergency

`POST /reports` — public (PWA) or with a device token (Android). Rate-limited per device and per IP.

```json
{
  "type": "road_crash",
  "position": {
    "lat": 6.3654,
    "lon": 2.4183,
    "accuracy_m": 12,
    "source": "gps",
    "fixed_at": "2026-12-12T18:04:31Z"
  },
  "landmark": "Carrefour Étoile Rouge, side of the pharmacy",
  "saved_place": null,
  "role": "witness",
  "client_report_id": "c1b0e2c4-…",
  "client_id": "pwa_Zk3…"
}
```

- `type`: `road_crash`, `childbirth`, `injury`, `fire`, `flood`, `other`.
- `position.lat` −90..90, `position.lon` −180..180, `position.accuracy_m` > 0 and ≤ 100 000. `0, 0` is refused (broken location provider).
- `position.source`: `gps`, `network`, `saved_place`, `manual`. `saved_place` (label only, ≤ 40 characters, e.g. `"Home"`) is required with `source: "saved_place"` and refused otherwise.
- `position.fixed_at` must carry a timezone. A time ahead of the server is stored as the receive time; an old fix is kept as sent so the dispatcher sees its age.
- `landmark`: optional, ≤ 200 characters; blank means none.
- `role`: `witness` (default) or `victim` (SOS from the person in need).
- `client_report_id` (UUID) makes retries idempotent (offline queue, SMS fallback), per sender.
- **Who sends.** Android sends `Authorization: Bearer <device token>`, and `client_id` is ignored. A wrong or revoked token is a `401`, never an anonymous report: the app must pair again. The web (PWA) sends no token and **must** send `client_id`: a random id (16–64 characters `A-Z a-z 0-9 _ -`) drawn once and kept in local storage. The server keeps only a keyed hash of it, so the same browser never counts as two witnesses.

`201` (new report) or `200` (retry of a report already received: nothing stored, the incident as it is now) →

```json
{ "report_id": "…", "incident_id": "…", "incident_state": "reported", "confirmations": 1 }
```

The report joins the nearest open incident within reach, or opens one (rules: [architecture.md](../architecture.md#flow)). `confirmations` counts the distinct senders on the incident; `incident_state` becomes `confirmed` at the second ordinary sender or at once for a trusted responder.

Errors: `422 invalid_payload` (message names the fields, never their values), `401 unauthorized`, `429 rate_limited` with `Retry-After` (per sender, and per IP with a high ceiling because carriers share IPs), `413 payload_too_large`.

## Dispatcher

- `GET /incidents?state=open` — incidents for the map: centroid, radius, state, type, confidence, reports count, timers.
- `POST /incidents/{id}/confirm` — manual confirmation by a dispatcher or a trusted responder.
- `POST /incidents/{id}/dismiss` — hoax or duplicate; lowers the reporting devices' weight.
- `POST /incidents/{id}/assign` — `{"unit_id": "…"}`.
- `POST /incidents/{id}/state` — `en_route`, `arrived`, `closed` (states never go back).

## Position updates during an incident

`POST /incidents/{id}/positions` — Android only, while the incident is open (victim being transported). Same `position` object.

## Shared links

- `POST /incidents/{id}/share` — `{"audience": "facility" | "relative"}` → `{"path": "/i/{token}", "expires_at": "…"}`.
- `GET /share/{token}` — public, read-only. `404` bad link, `410` expired, `429` too many wrong links.

## SMS fallback

Inbound SMS `KG <type> <plus_code> [landmark]`, e.g. `KG CRASH 6FR5+4C Cotonou carrefour`, parsed by the SMS provider webhook into the same `POST /reports` flow with `source: "manual"`.
