# Android ↔ backend API (v1, proposal)

**Status:** proposal from Victor (#34/#35), to be validated by Shalom (#36). The Android app already implements this contract. A runnable test-only reference server is in `android/tools/mock_backend.py` (standard-library Python, comes with the Android PR for #34/#35).

If you change anything here, change `android/app/src/main/java/io/github/lokossayanis/kinguard/data/api/` in the same PR.

## Conventions

- JSON, UTF-8, `snake_case` keys. Timestamps are RFC 3339 in UTC (`2026-12-04T09:15:00Z`).
- No `/v1` prefix (it matches the routes in #36). Base URL comes from the build (`kinguard.apiBaseUrl`).
- Authenticated routes use `Authorization: Bearer <device_token>`.
- Errors always use the envelope below (#6). The app reads `error.code`; `message` is only for logs.

```json
{ "error": { "code": "invalid_code", "message": "Pairing code expired" } }
```

| HTTP | App behavior |
|---|---|
| 2xx | success |
| 400, 404, 409, 410, 413, 422 | permanent: the item is dropped (content wiped on the phone) |
| 401, 403 | device token revoked: the app forgets it and shows the pairing screen |
| 408, 429, 5xx, network error | retried later (WorkManager, exponential backoff from 30 s; `Retry-After` honored when present) |

## 1. Pairing

The user gets a **6-digit one-time code** (valid 10 minutes, single use), types it in the app, and the app exchanges it for a long-lived device token.

How the code reaches the user is the backend's choice. Proposal: the WhatsApp bot replies to `PAIR` with a code, and a dev script creates codes for the team's test accounts.

### `POST /pair` (no auth)

```json
{
  "code": "483920",
  "device": { "model": "TECNO Spark 20", "os_version": 34, "app_version": "0.1.0", "locale": "fr-BJ" }
}
```

`201 Created`:

```json
{ "device_id": "dev_8f3c…", "device_token": "kgd_…(≥ 32 random bytes, base64url)", "account_name": "Victor" }
```

- `account_name` is optional (shown as "Connected as …").
- Errors: `400 invalid_code` (unknown, expired or already used), `429` after 5 wrong codes per IP per 10 minutes.
- The backend stores only a **hash** of the device token (#14).

### `DELETE /devices/me` (auth)

Revokes the token. `204`. The app forgets the token even if this call fails.

## 2. Settings

### `PUT /devices/me/settings` (auth)

Sent after pairing and after every change in the app (full replace, not a patch).

```json
{
  "country": "BJ",
  "language": "fr",
  "trusted_person": { "name": "Awa", "phone": "+2290196000000" },
  "paused": false,
  "monitored_apps": ["whatsapp", "telegram", "messenger", "sms"]
}
```

- `country`: ISO 3166-1 alpha-2. Default region for phone parsing (`DEFAULT_REGION` in `backend/app/entities/extract.py`) and drills.
- `language`: `en` or `fr`. Language of the alerts and drills.
- `trusted_person`: `null` means "no trusted person". The phone is E.164, normalized on the phone; Benin numbers keep the `01` (`+229 01 …`). The backend re-validates it.
- `200` with any body. While this route is missing, the app keeps retrying it but still sends items.

## 3. Items

### `POST /items` (auth)

One captured message per request, sent in capture order. Header `Idempotency-Key: <client_item_id>`: the same key twice must return the first result and not create a second item (the app retries after timeouts).

```json
{
  "client_item_id": "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed",
  "channel": "whatsapp_notification",
  "source_app": "com.whatsapp",
  "conversation": { "key": "9f86d081884c7d65…(64 hex)", "is_group": false, "title": null },
  "sender": { "name": "Koffi", "number": null },
  "text": "Bonjour, je vous ai envoyé 50 000 F par erreur sur votre compte, renvoyez svp",
  "occurred_at": "2026-12-04T09:15:00Z",
  "captured_at": "2026-12-04T09:15:02Z",
  "country": "BJ",
  "language": "fr"
}
```

| Field | Meaning |
|---|---|
| `channel` | `whatsapp_notification`, `telegram_notification`, `messenger_notification`, `sms`, or `manual_share` (text the user pasted or shared into KinGuard). The first four match `CHANNEL_FAMILIES` in `backend/app/entities/senders.py` (`messenger_notification` and `manual_share` need adding). |
| `source_app` | Android package. For `manual_share`: what the user says it came from (`whatsapp`, `telegram`, `messenger`, `sms`, `other`). |
| `conversation.key` | HMAC-SHA256 of the chat id with a random per-install salt. Stable for one chat on one phone; reveals nothing. Lets the case engine group a conversation's messages even without shared entities. |
| `conversation.title` | Group name, **group chats only** (e.g. "Crypto Gains VIP 💰"). Never the contact name of a 1:1 chat. |
| `sender.name` | Display name as the phone shows it (saved contact name, group member name, or SMS sender id like `MoMo`). `null` when the title was a number. |
| `sender.number` | Set when Android shows a number instead of a name (unsaved contact), raw as displayed (`+229 01 66 00 00 00`): normalize it with `parse_phone`. Pass `sender.name`/`sender.number` to `extract_entities(sender_name=…, sender_number=…)`. |
| `text` | ≤ 4,000 characters. Never the user's own messages. One-time codes received by SMS are not sent; codes inside mobile money SMS are masked (`••••`). |
| `occurred_at` | When the message was received (from the notification). |

`202 Accepted`:

```json
{ "item_id": "itm_…", "duplicate": false }
```

Errors: `422 invalid_payload`, `413` (text too long), `429` (suggested limit: 60 items per device per minute).

Privacy rule (#14, #36): store hashes and verdicts; drop `text`, `sender` and `conversation.title` after analysis.

### Later (W4, not implemented in the app yet)

- `GET /cases`, `GET /cases/{id}`: the app's case timeline (#37).
- `POST /cases/{id}/share` → `201 {"token", "path", "expires_at"}`: a 72 h link for the trusted person. The web origin + `path` opens the case page (`web/`, #24). Same `404` as `GET /cases/{id}` for an unknown or foreign case. The page reads it through the public `GET /share/{token}` (`404` bad link, `410 link_expired`, `429` after repeated wrong links from one IP).
- Alert delivery to the phone for the full-screen warning (#23/#37): either the `POST /items` response gains an optional `alert` object, or FCM. To decide with Raoul and Shalom.

## What the app never sends

Contacts, media, call logs, other apps' notifications, the user's own messages, one-time codes, the raw chat id or phone number of the conversation.
