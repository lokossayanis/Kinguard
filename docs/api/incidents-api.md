# Incidents API (draft)

Draft contract agreed at the Dec 6 pivot, to be refined by the backend (Darel). Same error envelope as the rest of the API: `{"error": {"code": "...", "message": "..."}}`. Times are ISO 8601 UTC.

## Report an emergency

`POST /reports` — public (PWA) or with a device token (Android). Rate-limited per sender, and per IP without a device token.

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

The report joins the nearest open incident within reach, or opens one (rules: [architecture.md](../architecture.md#flow)). `confirmations` counts the independent witnesses on the incident, not the senders: two phones of one account, or two browsers on one network, are one ([hoax-tests.md](../hoax-tests.md)). `incident_state` becomes `confirmed` at the second ordinary witness or at once for a trusted responder.

Errors: `422 invalid_payload` (message names the fields, never their values), `401 unauthorized`, `429 rate_limited` with `Retry-After` (reports per sender, reports per IP without a device token, with a high ceiling because carriers share IPs, or too many **new** incidents opened by one sender or IP; a report that joins an open incident is never refused for the last reason), `413 payload_too_large`.

## Dispatcher

All with a device token. A device gets its role from the team (`PUT /admin/devices/{device_id}/role`, below); the dispatch console pairs like a phone, then is given the `dispatcher` role. Wrong role: `403 forbidden`.

| Route | Roles |
|---|---|
| `GET /incidents?state=open` | dispatcher |
| `GET /incidents/{id}` | dispatcher |
| `POST /incidents/{id}/confirm` | dispatcher, responder, partner |
| `POST /incidents/{id}/dismiss` `{"reason": "hoax" \| "duplicate"}` | dispatcher |
| `POST /incidents/{id}/assign` `{"unit_id": "amb-1"}` | dispatcher |
| `POST /incidents/{id}/state` `{"state": "en_route" \| "arrived" \| "closed"}` | dispatcher, responder |
| `GET /units` | dispatcher |

`state` filter: `open` (default: `reported` to `arrived`), `all`, or one state. At most 200 incidents, most recent first. Response `{"incidents": [incident]}`; `GET /incidents/{id}` and every action answer one `incident`:

```json
{
  "id": "inc_…", "type": "road_crash", "state": "assigned",
  "lat": 6.3655, "lon": 2.4184, "radius_m": 34, "confidence": 1.0,
  "confirmations": 2, "reports_count": 3, "victim_reported": false, "unit_id": "amb-1",
  "opened_at": "…", "updated_at": "…",
  "timers": { "reported_at": "…", "confirmed_at": "…", "assigned_at": "…",
              "en_route_at": null, "arrived_at": null, "closed_at": null, "dismissed_at": null },
  "delays": { "to_confirm_s": 95.2, "to_assign_s": 240.0, "to_arrive_s": null },
  "reports": [
    { "type": "road_crash", "role": "witness",
      "position": { "lat": 6.3654, "lon": 2.4183, "accuracy_m": 12, "source": "gps", "fixed_at": "…" },
      "saved_place": null, "landmark": "Carrefour Étoile Rouge…", "received_at": "…" }
  ],
  "last_position": null,
  "responders": [
    { "id": "zem-1", "name": "Koffi", "lat": 6.3676, "lon": 2.4183, "distance_m": 250.0,
      "alerted_at": "…", "accepted": true, "answered_at": "…" }
  ]
}
```

- `responders`: the trained volunteers alerted by SMS for this incident, nearest first; `[]` if none. `accepted` is `null` until they answer, then `true` (OUI) or `false` (NON). `lat`/`lon` is the usual place they gave, **not a live position**. Never their phone number.

- Timers are the first time each state was reached; delays are seconds from the first report (the Malawi 118 indicators). Reports never say who sent them.
- **Transitions** (states never go back): `confirm` from `reported`; `assign` from `reported` (confirms it too), `confirmed` or `assigned` (changes the unit, frees the old one), only to an available unit; `state` moves forward, `en_route` and `arrived` need a unit, `closed` from any open state; `dismiss` from any open state. `closed` and `dismissed` free the unit and are final. Repeating an action already done answers `200` and changes nothing (double click, retry).
- Errors: `404 not_found` (unknown incident or unit), `409 invalid_transition` (e.g. going back, busy unit, action on a finished incident), `422 invalid_payload`.
- **Dismissal reason** (#72): `hoax` (default, also without a body) halves the weight of the senders for 30 days; `duplicate`, also for an honest mistake, costs them nothing. The first reason stays.

## Position updates during an incident

`POST /incidents/{id}/positions` — device token of a phone that reported this incident, while it is open (victim being transported). Body: the same `position` object as a report. `204`. `404` if the incident is unknown or finished, or if this phone did not report it. Rate-limited per phone (60 / 10 min). The map shows the latest as `last_position`.

## Team (admin token)

- `PUT /admin/devices/{device_id}/role` `{"role": "public" | "partner" | "responder" | "dispatcher" | "buyer"}` → `204`.
- `PUT /admin/units/{unit_id}` `{"name": "Ambulance 1", "lat": 6.37, "lon": 2.41, "available": true}` → the unit. Creates or moves a simulated ambulance; without `available` the current value is kept, so a simulator moving a busy unit does not free it. `unit_id`: `a-z 0-9 _ -`, at most 40.

- `PUT /admin/responders/{responder_id}` `{"name": "Koffi", "phone": "01 97 00 00 09", "lat": 6.37, "lon": 2.41, "on_duty": true}` → the responder. Registers or updates a trained volunteer. `on_duty` is `false` by default: set it once they agreed to be alerted, back to `false` to stop. `422` if another responder has this phone. Same id format as units.

- `GET /admin/client-address` → `{"client_ip": "…", "forwarded_for": "…", "proxy_hops": 1}`: the address the server sees for this call, to set `KINGUARD_PROXY_HOPS` ([deployment.md](../deployment.md#client-address)).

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

- `POST /incidents/{id}/share` — dispatcher only. `{"audience": "facility" | "relative"}` → `201 {"path": "/i/{token}", "expires_at": "…"}`, valid 72 h.
- `GET /share/{token}` — public, read-only. `404` bad, forged or unknown link, `410` expired. No per-IP limit on wrong links: the web server calls it for every visitor, so they would share one IP; the link is an HMAC-SHA256 signature and cannot be guessed.
- Built today: `eta_at`, `facility` and `pre_registered` are always `null` (no routing, no destination facility, no pre-registered sheet yet).

### Relative alert (#75)

When an incident becomes confirmed (fusion, a dispatcher's confirmation, or an assignment), each paired phone that reported **as the victim** gets its saved relative (`trusted_person`) alerted by one SMS: `KinGuard: alerte confirmee pour <name> (<type>). Suivez l'intervention: <web>/i/<token>` (audience `relative`). One SMS per relative per incident; nothing for an incident confirmed more than 10 minutes ago, so a restart does not replay alerts. Needs `KINGUARD_PUBLIC_WEB_URL`. Witnesses' relatives are never alerted.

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

Built from the web side's proposal (`web/src/lib/api/types.ts`, `FleetReport`). A fleet console pairs like the dispatch console and gets the role **`buyer`**. It sees the incidents where at least one reporter is another device of **its own account**: the partner's drivers are paired on that account (`POST /admin/pairing-codes` with `user_id`).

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
- `from`, `to`: days in UTC, both included; an incident counts on the day it was **opened**. `422` if one is missing or invalid, if `from` > `to`, or if they are more than 366 days apart. At most the 5,000 most recent incidents of the period.
- `fleet.name` is the account's name; `fleet.devices` counts its active devices, `buyer` consoles excluded. A driver whose phone was unpaired still counts for the incidents they reported.
- `fleet_reporters` counts the fleet's devices among the reporters; reports sent by a `buyer` console never count.
- `delays`: seconds from the first report, as on the dispatch map; `medians` rounded to 0.1 s.
- `401` unknown token, `403` not a `buyer` device. The CSV export is built by the web app from this answer (`/fleet/export`); no CSV endpoint is needed.

## SMS fallback

Inbound SMS `KG <type> <plus_code> [landmark]`, e.g. `KG CRASH 6FR5+4C Cotonou carrefour`, parsed by the SMS provider webhook into the same `POST /reports` flow with `source: "manual"`.

- Webhook: `POST /sms/inbound`, called by the SMSGate phone ([SMS provider decision](../sms-provider.md)). No token: each call is signed (`X-Signature`, `X-Timestamp`, HMAC-SHA256). Off while `KINGUARD_SMSGATE_SIGNING_KEY` is unset.
- Answers `200` with `{"status": "accepted" | "ignored" | "duplicate" | "rejected"}`: SMS on the personal SIM slot or not starting with `KG` are ignored; a KG message that cannot be read is rejected with a `reason` (`incomplete`, `unknown_type`, `bad_plus_code`) and the sender gets a help SMS.
- Types: `ACCIDENT`/`CRASH`, `BLESSE`/`INJURY`, `ACCOUCHEMENT`/`BIRTH`, `FEU`/`INCENDIE`/`FIRE`, `INONDATION`/`FLOOD`, `AUTRE`/`SOS`/`OTHER` (case and accents ignored). The Android app sends full Plus Codes; short ones are recovered around Cotonou.
- An accepted SMS goes through the same service as `POST /reports` (rate limits, fusion): it counts as a witness keyed on a hash of the sender's number (`sms:<hmac>`), with `source: "manual"`, and a resent SMS lands on the same report. The answer adds `incident_id`; `{"status": "rate_limited"}` when the sender texts too often.
