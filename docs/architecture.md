# Architecture

Short version. Gmail and the Chrome extension were dropped on Nov 30.

## Flow

1. **Collection**:
   - Android app: `NotificationListenerService` for allow-listed messaging apps (WhatsApp, Telegram, Messenger, SMS app), SMS including mobile money confirmations. Items go to `POST /items` with a device token.
   - WhatsApp bot: forwarded messages, screenshots (≤ 5 MB), OGG/Opus audio (≤ 16 MB), `.txt` exports.
2. **Entity extraction**: URLs, domains, phone numbers (E.164), crypto wallets, mobile money numbers, IBANs, amounts, senders. OCR for images, transcription for voice notes.
3. **URL reputation**: Safe Browsing → URLhaus → VirusTotal (500 req/day, 4/min: last resort).
4. **Case engine**: each item is attached to a `case`, first by exact entity match, then by vector similarity (pgvector).
5. **Trajectory state machine**: `contact → trust → isolation → urgency → payment`. The LLM **labels** the stage of each message; **deterministic rules** decide escalation. Risk accumulates per case. A **fast path** lets a case jump straight to `payment` (fake "send it back" transfer, request for a PIN or code).
6. **Intervention**: full-screen warning on the phone ("linked to case #3"), alert to the trusted person by SMS/WhatsApp with a link to a read-only web case page, concrete advice.
6b. **Payment guard**: a case at `urgency`/`payment` above the risk threshold arms a guard for 24 h (deterministic rule). The stage is monotonic: an LLM label can never lower it. The phone fetches armed cases (`GET /devices/me/armed-cases`), checks locally with `UsageStatsManager` whether an allow-listed mobile money app comes to the foreground, and shows a pause screen (overlay if granted, heads-up notification otherwise). Only the event goes back to the server, never app usage.
7. **Drill engine**: picks the next scam drill for a user from (a) prevalence of scam types in their country, (b) their past drill answers, (c) anonymized patterns from detected cases (scam type + stage sequence, never raw content). Deterministic code and team-written templates; no LLM at runtime.

## Starting schema (Supabase)

Migration: [`backend/migrations/20261205120000_schema_v1.sql`](../backend/migrations/20261205120000_schema_v1.sql). Tables: `users` (settings, trusted person), `pairing_codes`, `devices` (token **hash**), `cases` (stage, level, risk, `guard_armed_until`), `items` (enum labels, no text), `item_entities` (entity **hashes**), `item_links` (why an item joined its case), `case_events`, `drills`, `drill_attempts`. Row Level Security on every table: a signed-in user reads only their own account, cases, items and events; `devices`, `pairing_codes`, `item_entities` and `item_links` are backend-only. Checked by `backend/migrations/tests/rls_test.sql` in CI.

## Anti-injection architecture

A strict form of the "Dual LLM" pattern. It is simpler than CaMeL (Google DeepMind, 2025), which adds a custom interpreter and capability tracking; do not claim we implement CaMeL.

| Component | Can | Cannot |
|---|---|---|
| **Reader LLM** | Read content, return typed JSON (enums only) | Call tools, access secrets, act |
| **Deterministic code** | Validate the JSON, check reputation, update cases, send alerts, pick drills | — |

- Verdict = merge of rules + reputation + LLM; on conflict ⇒ "suspicious".
- Residual risk to measure: injected text flipping the reader's verdict (no public benchmark measures this; we will).
- No model-generated link or markdown is ever displayed.
- We store verdicts and entity hashes, not raw content.
- References: OWASP LLM Top 10 2025 (LLM01, LLM06), EchoLeak (CVE-2025-32711), CaMeL (arXiv 2503.18813), design patterns for securing LLM agents (arXiv 2506.08837).

## Technical constraints to know

- **Android**: distribute through Google Play testing tracks, not a sideloaded APK (Play Protect blocks sideloaded apps that request notification or SMS access in Kenya, Nigeria and South Africa). Android 15 hides OTP notifications from third-party apps. Payment guard: usage access and "display over other apps" are user-granted special permissions; never use the Accessibility API; declare packages in `<queries>`, no `QUERY_ALL_PACKAGES`. Play policy restricts SMS permissions to approved use cases: check before relying on `READ_SMS`.
- **WhatsApp**: test number, 5 verified recipients, manual forwarding. Plan B: Telegram bot.
- **Safe Browsing / VirusTotal**: non-commercial use only (fine for the hackathon, not for a product).
- **LLM**: use a **paid** tier (Gemini's free tier may be used to train Google models). Estimated cost ≈ $0.12 per 1,000 messages.
