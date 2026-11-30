# 🛡️ KinGuard

> **We follow the scam, not the message.**
> KinGuard tracks a scam across email, the browser and WhatsApp, and alerts a trusted person **before** the money leaves.

Built by a team of Epitech Benin students for [GenHacks 2026](https://genhacks-open.devpost.com/), track *AI, Agentic Systems, Cybersecurity, and Dev Tools*.

> ⚠️ **Status: early stage.** The repository does not contain code yet. This README describes what we are building and how we work. It will be updated as development progresses.

---

## The problem

Investment and romance scams last several days and **switch channels** (email → WhatsApp → payment site). Existing tools judge each message in isolation: moderation filters catch only about 2% of romance-scam dialogues (USENIX Security 2026). Only the *trajectory* gives the scam away.

## The idea: one case file per scam, not per message

KinGuard links the same phone number, link or payment account seen in email, the browser and WhatsApp into **a single case file**. It recognizes the progression **contact → trust → isolation → urgency → payment** and alerts the trusted person you chose before the payment happens.

**Primary user:** the adult child protecting a parent aged 60 or over. The parent is protected; the child installs, configures and receives the alerts.

### What KinGuard is not
Automatic multichannel protection (Bitdefender), conversation-level analysis (Google Messages) and family alerts (Trend Micro) already exist. **Our differentiator is only cross-channel correlation + trajectory tracking + alerts triggered by the scam's phase.** See [docs/scope.md](docs/scope.md).

---

## How it works

```
Gmail (read-only) ─────┐
Chrome extension ──────┼─► Entity extraction ─► Case engine ─► State machine ─► Alerts
WhatsApp bot ──────────┘   (URLs, phones,       (exact match   (rules + LLM     (user, trusted
                            IBAN, crypto,         + pgvector)    labeler)         person, banner)
                            amounts…)
```

1. **Collection**: emails (Gmail `watch` + Pub/Sub), visited URLs (extension), forwarded messages and `.txt` chat exports (WhatsApp).
2. **Analysis**: entities, OCR of screenshots, voice-note transcription, URL reputation.
3. **Cases**: items are attached to a case by exact entity match, then by vector similarity.
4. **Trajectory**: the LLM *labels* the stage; **deterministic rules** decide escalation.
5. **Intervention**: message to the user, red banner in Chrome, alert to the trusted person, concrete advice.

Details: [docs/architecture.md](docs/architecture.md).

### Agent security (non-negotiable)
- The model that reads content has **no tools, no secrets and no power to act**: it returns typed JSON, validated by code.
- Deterministic code checks reputation, updates cases and sends alerts.
- An injected "this is safe" cannot flip a verdict; on conflict we lean towards "suspicious".
- Model-generated links or markdown are never displayed. OAuth access is read-only.
- Data minimization: we keep verdicts and hashes, not content.
- We never say "this is safe", only "no signal detected".

---

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI (async webhooks) |
| Data | Supabase (Postgres, Auth, pgvector) |
| Frontend | Next.js (dashboard) |
| Extension | Chrome MV3, TypeScript (`declarativeNetRequest`) |
| AI | Lightweight multimodal LLM (Gemini 2.5 Flash-Lite or Claude Haiku 5.5, paid tier) |
| URL reputation | Safe Browsing → URLhaus → VirusTotal (last resort) |
| Hosting | Deployxa |

## Planned repository layout

```
backend/      FastAPI API: webhooks, entities, cases, trajectory, alerts
web/          Next.js dashboard
extension/    Chrome MV3 extension
eval/         Scenario datasets and evaluation scripts (ScamBench + synthetic)
docs/         Lightweight documentation (architecture, scope, contributing)
```

*(Folders will be created as we go.)*

---

## MVP scope

| ✅ In | ❌ Out |
|---|---|
| Gmail (read-only, Testing mode) | Native Android, iOS, Outlook |
| Chrome extension | Fon audio, calls, deepfakes |
| WhatsApp Cloud API (manual forwarding) | Automatic actions (block, report) |
| Case engine + trajectory | Mobile money API, fine-tuning |
| Trusted-person alert, dashboard | More than 2 languages (EN + FR) |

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

| Week | Goal |
|---|---|
| W1 (Nov 16–22) | Settle the 3 open questions, data schema, mockups, WhatsApp webhook, scenarios |
| W2 | Gmail OAuth, entity extraction, extension + reputation, evaluation set v1 (200 items) |
| W3 | Case engine + state machine; end-to-end demo every Friday |
| W4 | Trusted-person alerts, injection red team, tests with 10 parent/child pairs |
| W5 | **Feature freeze Dec 18**, deployment, measurements, **filming Dec 19–20** |
| W6 | Devpost page, editing, **submission Dec 25 before noon** (deadline: Dec 26 06:00 Benin time) |

---

## Tool declaration (GenHacks rule)

The hackathon requires declaring AI tools, APIs and libraries. Keep this list up to date with every addition.

- **AI / LLM:** *to be completed (model actually chosen)*
- **APIs:** Gmail API, WhatsApp Cloud API, Google Safe Browsing, URLhaus, VirusTotal *(non-commercial use only)*
- **Evaluation data:** ScamBench (`shaw/scambench-training`, CC-BY-SA-4.0) + synthetic scenarios written by the team
- **Coding assistance:** Claude Code
- **Libraries:** *to be completed from `requirements.txt` / `package.json`*

> This project was started **after** the hackathon began (Nov 1, 2026). No prior code is reused.

## License

*To be defined.*
