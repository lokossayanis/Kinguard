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

## Shared links

- `POST /incidents/{id}/share` — `{"audience": "facility" | "relative"}` → `{"path": "/i/{token}", "expires_at": "…"}`.
- `GET /share/{token}` — public, read-only. `404` bad link, `410` expired, `429` too many wrong links.

`GET /share/{token}` answer, as the web page `/i/{token}` reads it (#68, proposal from the web side: `web/src/lib/api/types.ts`, `ShareView`):

```json
{
  "audience": "facility",
  "expires_at": "2026-12-15T18:06:00Z",
  "time_zone": "Africa/Porto-Novo",
  "incident": {
    "type": "road_crash",
    "state": "en_route",
    "victim_reported": false,
    "confirmations": 3,
    "position": { "lat": 6.3654, "lon": 2.4183, "accuracy_m": 12, "source": "gps", "fixed_at": "2026-12-12T18:04:31Z" },
    "landmark": "Carrefour Étoile Rouge, side of the pharmacy",
    "saved_place": null,
    "opened_at": "2026-12-12T18:04:35Z",
    "confirmed_at": "2026-12-12T18:05:10Z",
    "updated_at": "2026-12-12T18:09:02Z",
    "unit": { "name": "Ambulance 1" },
    "eta_at": "2026-12-12T18:31:00Z",
    "facility": { "name": "CNHU-HKM, emergency room" },
    "pre_registered": {
      "blood_group": "O+", "pregnancy_weeks": null, "conditions": "Type 2 diabetes",
      "allergies": "Penicillin", "medications": "Metformin"
    }
  }
}
```

- `position`: the latest live position update if any, else the incident centroid; `fixed_at` may be null for a centroid.
- `eta_at`: arrival at the facility for a `facility` link, on scene for a `relative` link; null when unknown.
- `pre_registered`: **always null for a `relative` link**; the medical sheet goes to the facility only. Every field nullable.
- No reporter identity, no device id, no other report.
- Without `KINGUARD_API_URL` the web app serves demo sheets for the tokens `demo-facility`, `demo-relative` and `demo-expired`.

## Buyer view (#65, #70)

Proposal from the web side (`web/src/lib/api/types.ts`, `FleetReport`). A fleet console pairs like the dispatch console; its device needs a new role **`buyer`**, and sees the incidents where at least one reporter is a device of **its own account** (the partner's drivers are paired on that account with `user_id`).

`GET /fleet/incidents?from=2026-11-01&to=2026-11-30` (days, UTC, at most 366 days) →

```json
{
  "fleet": { "name": "Partner fleet", "devices": 120 },
  "period": { "from": "2026-11-01", "to": "2026-11-30" },
  "incidents": [
    {
      "id": "inc_23f7ced80000000c",
      "type": "road_crash",
      "state": "closed",
      "opened_at": "2026-11-27T21:46:03Z",
      "involvement": "victim",
      "fleet_reporters": 1,
      "delays": { "to_confirm_s": 174, "to_assign_s": 279, "to_arrive_s": 1566 }
    }
  ],
  "medians": { "to_confirm_s": 127, "to_assign_s": 294, "to_arrive_s": 1499 }
}
```

- `involvement`: `witness` (a fleet device reported it), `victim` (a fleet device sent an SOS, `role: victim`), `both`.
- `medians` over the incidents that reached each step; null when none.
- **No position, no reporter identity, no device id**: the incident id is what the insurer quotes to open a file.
- `401` unknown token, `403` not a `buyer` device. The CSV export is built by the web app from this answer (`/fleet/export`); no CSV endpoint is needed.

## SMS fallback

Inbound SMS `KG <type> <plus_code> [landmark]`, e.g. `KG CRASH 6FR5+4C Cotonou carrefour`, parsed by the SMS provider webhook into the same `POST /reports` flow with `source: "manual"`.
