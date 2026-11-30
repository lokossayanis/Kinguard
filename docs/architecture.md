# Architecture

Short version. *The channel mix (Gmail, Chrome extension) is under review for v2.*

## Flow

1. **Collection**:
   - Android app: `NotificationListenerService` for WhatsApp and other messaging notifications, SMS (including mobile money confirmations). Only what is needed is sent to the backend.
   - WhatsApp bot: forwarded messages, screenshots (≤ 5 MB), OGG/Opus audio (≤ 16 MB), `.txt` exports.
   - Gmail: `gmail.readonly`, `watch` + Pub/Sub notifications, then `history.list`. Renew `watch` at least every 7 days.
   - Chrome extension: visited URLs.
2. **Entity extraction**: URLs, domains, phone numbers (E.164), crypto wallets, mobile money numbers, IBANs, amounts, senders. OCR for images, transcription for voice notes.
3. **URL reputation**: Safe Browsing → URLhaus → VirusTotal (500 req/day, 4/min: last resort).
4. **Case engine**: each item is attached to a `case`, first by exact entity match, then by vector similarity (pgvector).
5. **Trajectory state machine**: `contact → trust → isolation → urgency → payment`. The LLM **labels** the stage of each message; **deterministic rules** decide escalation. Risk accumulates per case. A **fast path** lets a case jump straight to `payment` (fake "send it back" transfer, request for a PIN or code).
6. **Intervention**: message to the user, warning screen (Android) or banner (Chrome) "linked to case #3", alert to the trusted person, concrete advice.
7. **Drill engine**: picks the next scam drill for a user from (a) prevalence of scam types in their country, (b) their past drill answers, (c) anonymized patterns from detected cases (scam type + stage sequence, never raw content). Deterministic code and team-written templates; no LLM at runtime.

## Starting schema (Supabase)

`users`, `channels`, `items`, `entities`, `cases`, `case_events`, plus `drills` (template, scam type, country, language), `drill_attempts` (user, drill, answer, correct, points).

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

- **Android**: distribute through Google Play testing tracks, not a sideloaded APK (Play Protect blocks sideloaded apps that request notification or SMS access in Kenya, Nigeria and South Africa). Android 15 hides OTP notifications from third-party apps. Play policy restricts SMS permissions to approved use cases: check before relying on `READ_SMS`.
- **Gmail in Testing mode**: 100 testers max, token **expires after 7 days** → renew the day before filming.
- **MV3 extension**: no blocking via `webRequest`; use `declarativeNetRequest` (redirect to a warning page). For an unknown URL: `onBeforeNavigate` → backend → `tabs.update`. Loaded unpacked.
- **WhatsApp**: test number, 5 verified recipients, manual forwarding. Plan B: Telegram bot.
- **Safe Browsing / VirusTotal**: non-commercial use only (fine for the hackathon, not for a product).
- **LLM**: use a **paid** tier (Gemini's free tier may be used to train Google models). Estimated cost ≈ $0.12 per 1,000 messages.
