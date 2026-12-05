# 🛡️ KinGuard

> **We follow the scam, not the message, and we stop you at the moment you pay.**
> KinGuard tracks a scam across WhatsApp, SMS and Telegram on your Android phone. When you open your mobile money app while a case is escalating, it pauses you, and your trusted person already knows. It also trains you on the scams that are actually going around.

Built by a team of Epitech Benin students for [GenHacks 2026](https://genhacks-open.devpost.com/), track *AI, Agentic Systems, Cybersecurity, and Dev Tools*.

> ⚠️ **Status: early stage, v2 rethink in progress.** The repository does not contain code yet. On Nov 30 we validated three changes after research ([report](reports/Arnaques%20en%20Afrique%20et%20concurrence.md)): a new primary user, Android in scope (Gmail and the Chrome extension dropped), and scam drills. Work is tracked in the [GitHub issues](https://github.com/lokossayanis/Kinguard/issues); see [docs/scope.md](docs/scope.md).

---

## The problem

Scams switch channels and escalate over time: an ad or a "wrong transfer" SMS, then WhatsApp or Telegram, then a payment by mobile money or crypto. Existing tools judge each message in isolation: commercial moderation filters detect essentially none of the slow romance-baiting dialogues (Gressel et al., USENIX Security 2026). Only the *trajectory* gives the scam away.

In Africa, mobile money fraud is the most widespread scam: 97% of countries answering INTERPOL's 2026 assessment report it. It reaches people mostly by call and SMS, and the people who lose money are mostly working adults aged 25 to 45 (IPA Kenya 2025 survey). Sources and caveats: [research report](reports/Arnaques%20en%20Afrique%20et%20concurrence.md).

## The idea: one case file per scam, not per message

KinGuard links the same phone number, link, wallet or mobile money account seen across channels into **a single case file**. It recognizes the progression **contact → trust → isolation → urgency → payment** (stages can be skipped: a fake "send it back" call goes from contact to payment in minutes) and alerts the trusted person you chose before the payment happens.

**Primary user:** an Android user aged 25 to 45 who uses mobile money and WhatsApp (small trader, employee, job seeker), with a **trusted person** of their choice (relative or friend) who receives the alerts. Protecting an older relative is a secondary mode of the same product.

### What KinGuard is not
Automatic multichannel protection (Bitdefender), notification-level scam detection (Google on Pixel), family alerts (Trend Micro Family Circle, Truecaller Family Protection) and scam-awareness games (Google ShieldUp!, IPA's Uganda trial) already exist. **Our differentiator is cross-channel correlation + stage tracking + alerts triggered by the scam's stage, and drills fed by what the engine actually sees.** See [docs/scope.md](docs/scope.md).

---

## How it works

```
Android app (WhatsApp, Telegram, SMS) ─┐
                                       ├─► Entity extraction ─► Case engine ─► State machine ─► Alerts
WhatsApp bot (forwarding) ─────────────┘   (URLs, phones,       (exact match   (rules + LLM,    (warning screen,
                                            wallets, mobile      + pgvector)    fast path)       trusted person)
                                            money, amounts…)          │
                                                                      └─► Drill engine ─► Scam drills (points)
```

1. **Collection**: WhatsApp, Telegram and SMS notifications read by the Android app; forwarded messages, screenshots and `.txt` chat exports through the WhatsApp bot.
2. **Analysis**: entities, OCR of screenshots, voice-note transcription, URL reputation.
3. **Cases**: items are attached to a case by exact entity match, then by vector similarity.
4. **Trajectory**: the LLM *labels* the stage; **deterministic rules** decide escalation.
5. **Intervention**: full-screen warning on the phone, alert to the trusted person (SMS/WhatsApp + a read-only web case page), concrete advice.
   **Payment guard (key feature):** while a case is at *urgency* or *payment*, opening a mobile money app shows a full-screen pause ("This payment matches case #3. Wait 10 minutes, call Awa."). Armed by deterministic rules, never by the LLM; the check runs on the phone; the user can always continue. USSD payments are not covered (the trusted-person alert is).
6. **Prevention (scam drills)**: short, clearly labeled practice scenarios inside the app, chosen from the most common scams, the user's weak spots and anonymized patterns the engine detects. Each drill earns points.

Details: [docs/architecture.md](docs/architecture.md).

### Agent security (non-negotiable)
- The model that reads content has **no tools, no secrets and no power to act**: it returns typed JSON, validated by code.
- Deterministic code checks reputation, updates cases and sends alerts.
- An injected "this is safe" cannot flip a verdict; on conflict we lean towards "suspicious".
- Model-generated links or markdown are never displayed. The app reads only allow-listed messaging apps and never contacts or media.
- Data minimization: we keep verdicts and hashes, not content.
- We never say "this is safe", only "no signal detected".
- Drills never impersonate a real brand and never arrive outside the app as a surprise fake attack.

---

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI (async webhooks) |
| Data | Supabase (Postgres, Auth, pgvector) |
| Mobile | Native Android app (Kotlin): notification listener, SMS, alerts, drills |
| Web | Next.js (read-only case page for the trusted person) |
| AI | Lightweight multimodal LLM (Gemini 2.5 Flash-Lite or Claude Haiku 5.5, paid tier) |
| URL reputation | Safe Browsing → URLhaus → VirusTotal (last resort) |
| Hosting | Deployxa |

## Planned repository layout

```
backend/      FastAPI API: webhooks, entities, cases, trajectory, alerts, drills
android/      Native Android app
web/          Next.js case page
eval/         Scenario datasets and evaluation scripts
docs/         Lightweight documentation (architecture, scope, contributing)
research_notes/, reports/   Background research (Nov 30, 2026)
```

*(Folders will be created as we go.)*

---

## MVP scope

| ✅ In | ❌ Out |
|---|---|
| Android app: WhatsApp/Telegram/SMS notifications, warning screen, **payment guard**, drills | Gmail, Chrome extension (dropped Nov 30) |
| WhatsApp Cloud API (manual forwarding) | iOS, Outlook |
| Case engine + trajectory (with fast path) | Fon audio, calls, deepfakes |
| Trusted-person alert + read-only web case page | Automatic actions (block, report), mobile money API, fine-tuning |
| Scam drills with points (displayed only) | Converting points to airtime or a subscription |
| EN + FR | Surprise simulated attacks, fake APKs, real brand impersonation, more than 2 languages |

Any scope extension needs an explicit decision from Jean-Victor. Details: [docs/scope.md](docs/scope.md).

---

## Team

| Role | Member | Responsibility |
|---|---|---|
| P1 | Victor | Product lead, Android app |
| P2 | Shalom | Backend: ingestion API, WhatsApp, alerts, deployment |
| P3 | Darel | AI pipeline: entities, reader LLM, case engine, trajectory |
| P4 | Raoul | Security: reputation, verdict fusion, red team; Android onboarding, warning screen and payment guard with Victor |
| P5 | Yanis | Scenarios, evaluation, drills content, web case page, video, Devpost |

Project owner: Jean-Victor Brun ("Vinksmark"). How to contribute: [docs/contributing.md](docs/contributing.md).

## Timeline

W1 and W2 produced no code: W3 catches up. Details per issue in the [milestones](https://github.com/lokossayanis/Kinguard/milestones).

| Week | Goal |
|---|---|
| W3 (Nov 30–Dec 6) | Scaffold, schema, ingestion API, Android capture, entities, reader LLM, case engine, trajectory, scenarios; first end-to-end demo Friday Dec 4 |
| W3 checkpoint | **Dec 3: payment guard go/no-go** (plan B: community radar) |
| W4 (Dec 7–13) | Payment guard, warning screen, trusted-person alerts, drills, verdict fusion, injection red team, evaluation, user tests |
| W5 | **Feature freeze Dec 18**, deployment, measurements, **filming Dec 19–20** |
| W6 | Devpost page, editing, **submission Dec 25 before noon** (official deadline: Dec 26, 5:00 PM Eastern = 23:00 Benin time) |

---

## Tool declaration (GenHacks rule)

The hackathon requires declaring AI tools, APIs and libraries. Keep this list up to date with every addition.

- **AI / LLM:** Claude Haiku 5.5 (`claude-haiku-5-5`, Anthropic API, paid tier) as the reader LLM: labels each message with enums only, no tools (#10)
- **APIs:** WhatsApp Cloud API, Google Safe Browsing, URLhaus, VirusTotal *(non-commercial use only)*, SMS provider *(to be chosen)*
- **Libraries (Android app, `android/gradle/libs.versions.toml`):** AndroidX Core, AppCompat, Activity, Lifecycle, Jetpack Compose (BOM 2026.11.01, Material 3), Room, WorkManager, DataStore; OkHttp; kotlinx.serialization; kotlinx.coroutines; tests: JUnit 4, OkHttp MockWebServer. Build: Gradle 9.9.3, Android Gradle Plugin 9.5.3, Kotlin 2.4.21, KSP.
- **Evaluation data:** Gressel et al. scam moderation benchmark (CC BY 4.0) + synthetic scenarios written by the team; optionally ScamBench (`shaw/scambench-training`, CC-BY-SA-4.0)
- **Coding assistance:** Claude Code
- **Libraries:** backend (`backend/pyproject.toml`, managed with `uv`): `phonenumbers` (E.164), `tldextract` (Public Suffix List, bundled snapshot, no network), `idna` (punycode), `pycryptodome` (Keccak-256 for EIP-55 checksums), `anthropic` (Claude API SDK), `pydantic` (output validation), `fastapi` + `uvicorn` (HTTP API), `pydantic-settings` (configuration); dev: `pytest`, `httpx` (API tests), `ruff`. Database: Supabase Postgres with `pgvector` (`backend/migrations/`). *Web and Android to be completed from `package.json` / `build.gradle`.*

> This project was started **after** the hackathon began (Nov 1, 2026). No prior code is reused.

## License

*To be defined.*
