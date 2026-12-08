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
  "client_report_id": "c1b0e2c4-…"
}
```

- `type`: `road_crash`, `childbirth`, `injury`, `fire`, `flood`, `other`.
- `source`: `gps`, `network`, `saved_place`, `manual`.
- `role`: `witness` or `victim` (SOS from the person in need).
- `client_report_id` makes retries idempotent (offline queue, SMS fallback).

`201` →

```json
{ "report_id": "…", "incident_id": "…", "incident_state": "reported", "confirmations": 1 }
```

## Dispatcher

- `GET /incidents?state=open` — incidents for the map: centroid, radius, state, type, confidence, reports count, timers.
- `POST /incidents/{id}/confirm` — manual confirmation by a dispatcher or a trusted responder.
- `POST /incidents/{id}/dismiss` — hoax or duplicate; lowers the reporting devices' weight.
- `POST /incidents/{id}/assign` — `{"unit_id": "…"}`.
- `POST /incidents/{id}/state` — `en_route`, `arrived`, `closed` (states never go back).

## Position updates during an incident

`POST /incidents/{id}/positions` — Android only, while the incident is open (victim being transported). Same `position` object.

## The reporter's own incident (#69)

Proposal from the Android side (`MyIncidentResponse` in `data/api/ApiModels.kt`): the active incident screen asks every 15 s, while it is on screen, where the response stands.

`GET /devices/me/incidents/{incident_id}` with the device token →

```json
{ "state": "en_route", "confirmations": 3, "unit_name": "SAMU Cotonou 2", "eta_at": "2026-12-07T19:42:00Z" }
```

- Only for an incident this device reported (`404` otherwise, same answer as an unknown id: no probing).
- `unit_name` and `eta_at` null until a unit is assigned. `eta_at` is the dispatcher's estimate, or the distance-based estimate the console shows.
- No other reporter, no position, no dispatcher name.

Until it exists, the screen keeps the state returned by `POST /reports`; nothing breaks.

## Shared links

- `POST /incidents/{id}/share` — `{"audience": "facility" | "relative"}` → `{"path": "/i/{token}", "expires_at": "…"}`.
- `GET /share/{token}` — public, read-only. `404` bad link, `410` expired, `429` too many wrong links.

## SMS fallback

Inbound SMS `KG <type> <plus_code> [landmark]`, e.g. `KG CRASH 6FR5+4C Cotonou carrefour`, parsed by the SMS provider webhook into the same `POST /reports` flow with `source: "manual"`.
