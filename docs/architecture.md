# Architecture

Short version.

## Flow

1. **Collection**, three inputs:
   - Gmail: `gmail.readonly`, `watch` + Pub/Sub notifications, then `history.list`. Renew `watch` at least every 7 days.
   - Chrome extension: visited URLs.
   - WhatsApp bot: forwarded messages, screenshots (≤ 5 MB), OGG/Opus audio (≤ 16 MB), `.txt` exports.
2. **Entity extraction**: URLs, domains, phone numbers (E.164), crypto wallets, mobile money numbers, IBANs, amounts, senders. OCR for images, transcription for voice notes.
3. **URL reputation**: Safe Browsing → URLhaus → VirusTotal (500 req/day, 4/min: last resort).
4. **Case engine**: each item is attached to a `case`, first by exact entity match, then by vector similarity (pgvector).
5. **Trajectory state machine**: `contact → trust → isolation → urgency → payment`. The LLM **labels** the stage of each message; **deterministic rules** decide escalation. Risk accumulates per case.
6. **Intervention**: message to the user, red Chrome banner ("linked to case #3"), alert to the trusted person, concrete advice.

## Starting schema (Supabase)

`users`, `channels`, `items`, `entities`, `cases`, `case_events`.

## Anti-injection architecture

Principle inspired by CaMeL (Google DeepMind, 2025):

| Component | Can | Cannot |
|---|---|---|
| **Reader LLM** | Read content, return typed JSON | Call tools, access secrets, act |
| **Deterministic code** | Validate the JSON, check reputation, update cases, send alerts | — |

- Verdict = merge of rules + reputation + LLM; on conflict ⇒ "suspicious".
- No model-generated link or markdown is ever displayed.
- We store verdicts and entity hashes, not raw content.
- References: OWASP LLM Top 10 2025 (LLM01, LLM06), EchoLeak (CVE-2025-32711).

## Technical constraints to know

- **Gmail in Testing mode**: 100 testers max, token **expires after 7 days** → renew the day before filming.
- **MV3 extension**: no blocking via `webRequest`; use `declarativeNetRequest` (redirect to a warning page). For an unknown URL: `onBeforeNavigate` → backend → `tabs.update`. Loaded unpacked.
- **WhatsApp**: test number, 5 verified recipients, manual forwarding. Plan B: Telegram bot.
- **Safe Browsing / VirusTotal**: non-commercial use only (fine for the hackathon, not for a product).
- **LLM**: use a **paid** tier (Gemini's free tier may be used to train Google models). Estimated cost ≈ $0.12 per 1,000 messages.
