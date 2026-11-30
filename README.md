# 🛡️ KinGuard

> **We follow the scam, not the message.**
> KinGuard tracks a scam across WhatsApp, SMS, email and the browser, alerts a trusted person **before** the money leaves, and trains you on the scams that are actually going around.

Built by a team of Epitech Benin students for [GenHacks 2026](https://genhacks-open.devpost.com/), track *AI, Agentic Systems, Cybersecurity, and Dev Tools*.

> ⚠️ **Status: early stage, v2 rethink in progress.** The repository does not contain code yet. On Nov 30 we validated three changes after research ([report](reports/Arnaques%20en%20Afrique%20et%20concurrence.md)): a new primary user, Android in scope, and scam drills. The channel mix and the plan are being revised; see [docs/scope.md](docs/scope.md).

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
Android app (notifications, SMS) ─┐
WhatsApp bot (forwarding) ────────┤
Gmail (read-only) ────────────────┼─► Entity extraction ─► Case engine ─► State machine ─► Alerts
Chrome extension ─────────────────┘   (URLs, phones,       (exact match   (rules + LLM     (user, trusted
                                       wallets, mobile      + pgvector)    labeler)         person, banner)
                                       money, amounts…)          │
                                                                 └─► Drill engine ─► Scam drills (points)
```

1. **Collection**: WhatsApp and SMS notifications on Android, forwarded messages and `.txt` chat exports (WhatsApp bot), emails (Gmail), visited URLs (extension). *The final channel mix is under review.*
2. **Analysis**: entities, OCR of screenshots, voice-note transcription, URL reputation.
3. **Cases**: items are attached to a case by exact entity match, then by vector similarity.
4. **Trajectory**: the LLM *labels* the stage; **deterministic rules** decide escalation.
5. **Intervention**: message to the user, warning screen, alert to the trusted person, concrete advice.
6. **Prevention (scam drills)**: short, clearly labeled practice scenarios inside the app, chosen from the most common scams, the user's weak spots and anonymized patterns the engine detects. Each drill earns points.

Details: [docs/architecture.md](docs/architecture.md).

### Agent security (non-negotiable)
- The model that reads content has **no tools, no secrets and no power to act**: it returns typed JSON, validated by code.
- Deterministic code checks reputation, updates cases and sends alerts.
- An injected "this is safe" cannot flip a verdict; on conflict we lean towards "suspicious".
- Model-generated links or markdown are never displayed. OAuth access is read-only.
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
| Frontend | Next.js (dashboard) |
| Extension | Chrome MV3, TypeScript (`declarativeNetRequest`) |
| AI | Lightweight multimodal LLM (Gemini 2.5 Flash-Lite or Claude Haiku 5.5, paid tier) |
| URL reputation | Safe Browsing → URLhaus → VirusTotal (last resort) |
| Hosting | Deployxa |

## Planned repository layout

```
backend/      FastAPI API: webhooks, entities, cases, trajectory, alerts, drills
android/      Native Android app
web/          Next.js dashboard
extension/    Chrome MV3 extension
eval/         Scenario datasets and evaluation scripts
docs/         Lightweight documentation (architecture, scope, contributing)
research_notes/, reports/   Background research (Nov 30, 2026)
```

*(Folders will be created as we go.)*

---

## MVP scope

| ✅ In | ❌ Out |
|---|---|
| Android app: WhatsApp/SMS notifications, alerts, drills | iOS, Outlook |
| WhatsApp Cloud API (manual forwarding) | Fon audio, calls, deepfakes |
| Case engine + trajectory (with stage skipping) | Automatic actions (block, report) |
| Trusted-person alert, dashboard | Mobile money API, fine-tuning |
| Scam drills with points (displayed only) | Converting points to airtime or a subscription |
| Gmail (read-only) and Chrome extension: *under review* | Surprise simulated attacks, fake APKs, real brand impersonation |
| EN + FR | More than 2 languages |

Any scope extension needs an explicit decision from Jean-Victor. Details: [docs/scope.md](docs/scope.md).

---

## Team

| Role | Member | Responsibility |
|---|---|---|
| P1 | Victor | Product lead, frontend |
| P2 | Shalom | Backend |
| P3 | Darel | AI pipeline, trajectory |
| P4 | Raoul | Security: extension, hardening, red team |
| P5 | Yanis | Data, evaluation, video |

Project owner: Jean-Victor Brun ("Vinksmark"). How to contribute: [docs/contributing.md](docs/contributing.md).

## Timeline

*Being revised for v2 (Android, drills).*

| Week | Goal |
|---|---|
| W1 (Nov 16–22) | Settle the open questions, data schema, mockups, WhatsApp webhook, scenarios |
| W2 | Entity extraction, reputation, evaluation set v1 |
| W3 | Case engine + state machine; end-to-end demo every Friday |
| W4 | Trusted-person alerts, injection red team, drills, user tests (10 users with their trusted person) |
| W5 | **Feature freeze Dec 18**, deployment, measurements, **filming Dec 19–20** |
| W6 | Devpost page, editing, **submission Dec 25 before noon** (official deadline: Dec 26, 5:00 PM Eastern = 23:00 Benin time) |

---

## Tool declaration (GenHacks rule)

The hackathon requires declaring AI tools, APIs and libraries. Keep this list up to date with every addition.

- **AI / LLM:** *to be completed (model actually chosen)*
- **APIs:** Gmail API, WhatsApp Cloud API, Google Safe Browsing, URLhaus, VirusTotal *(non-commercial use only)*
- **Evaluation data:** ScamBench (`shaw/scambench-training`, CC-BY-SA-4.0) + synthetic scenarios written by the team
- **Coding assistance:** Claude Code
- **Libraries:** *to be completed from `requirements.txt` / `package.json` / `build.gradle`*

> This project was started **after** the hackathon began (Nov 1, 2026). No prior code is reused.

## License

*To be defined.*
