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

## SMS fallback

Inbound SMS `KG <type> <plus_code> [landmark]`, e.g. `KG CRASH 6FR5+4C Cotonou carrefour`, parsed by the SMS provider webhook into the same `POST /reports` flow with `source: "manual"`.

- Webhook: `POST /sms/inbound`, called by the SMSGate phone ([SMS provider decision](../sms-provider.md)). No token: each call is signed (`X-Signature`, `X-Timestamp`, HMAC-SHA256). Off while `KINGUARD_SMSGATE_SIGNING_KEY` is unset.
- Answers `200` with `{"status": "accepted" | "ignored" | "duplicate" | "rejected"}`: SMS on the personal SIM slot or not starting with `KG` are ignored; a KG message that cannot be read is rejected with a `reason` (`incomplete`, `unknown_type`, `bad_plus_code`) and the sender gets a help SMS.
- Types: `ACCIDENT`/`CRASH`, `BLESSE`/`INJURY`, `ACCOUCHEMENT`/`BIRTH`, `FEU`/`INCENDIE`/`FIRE`, `INONDATION`/`FLOOD`, `AUTRE`/`SOS`/`OTHER` (case and accents ignored). The Android app sends full Plus Codes; short ones are recovered around Cotonou.
- Until `POST /reports` lands (#62), accepted SMS wait in memory with `client_report_id = "sms-<message id>"`.
