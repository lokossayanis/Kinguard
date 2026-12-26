# 🛡️ KinGuard

> **One tap, a confirmed and located emergency, help on the way, and the hospital warned before you arrive.**
> Two strangers report the same crash from their phones. KinGuard fuses their reports into one confirmed, located incident on the dispatcher's map, and the dispatcher sends the receiving facility a signed pre-alert sheet in one click.

Built by a team of Epitech Benin students for [GenHacks 2026](https://genhacks-open.devpost.com/), theme *Healthcare & Environmental*.

**Live:** [kinguard-web-ce415a5e.deployxa.online](https://kinguard-web-ce415a5e.deployxa.online) (landing, witness PWA at [/report](https://kinguard-web-ce415a5e.deployxa.online/report)) · API [kinguard-backend.deployxa.online/health](https://kinguard-backend.deployxa.online/health) · [Demo video (2:43)](https://youtu.be/-RpDs9sif-s) · [Run it yourself](#try-it) · [Measured results](#results)

**What runs where (Dec 25, 2026).** Live on Deployxa: the witness page, the dispatch map (paired console), the pre-alert sheets and the API. Simulated: the ambulances (positions set by an admin) and, in the video, the SMS scene. SMS reports and relative alerts are built and tested but no gateway phone is connected to the live API yet ([docs/sms-provider.md](docs/sms-provider.md)). The Android app's last verified build is from Dec 17; the location and SMS screens merged after that were not rebuilt, because GitHub Actions stopped running on the account.

> KinGuard started as an anti-scam app and pivoted on Dec 6, 2026 after research on health systems ([report](reports/Urgences%20qui%20paie%20et%20pour%20qui.md)). It kept the name and the core idea, *only trust a signal once other signals confirm it*, and pointed it at emergency response. The anti-scam version is preserved in Git history.

---

## The problem

When someone is hurt on the road or a delivery goes wrong, the first hour decides. In Sub-Saharan Africa the vehicles increasingly exist (the State of Benin bought 188 ambulances for its SAMU, 2024), but **the link between the scene and the responders does not**:

- **No position.** In rich countries a phone sends its position automatically when you dial the emergency number (AML, Android ELS). Google lists no African country where this is deployed, and of 25 Sub-Saharan countries surveyed by the World Bank (2019), only 9 report passing the caller's identity or location to responders. Kenya's new national dispatch centre (Aug 2026) collects the location from the caller.
- **No addresses.** "After the pharmacy, blue gate" is not a location a driver can find at night.
- **No confirmation.** Dispatchers lose time on hoaxes, duplicates and rumours.
- **No warning to the facility.** In a Malawi study, delays at the facility appeared in 96.8% of maternal deaths among women who died in a health facility (Mgawadere et al., 2017): warning the receiving team matters as much as transport.

Road crashes alone kill 1.19 million people a year (WHO 2023); in the WHO African Region they rose 17% between 2010 and 2021 (WHO AFRO, 2024). Benin's own target is **15 minutes from a serious crash to professional emergency care by 2030** (WHO country profile, 2023). Sources and caveats: [research report](reports/Urgences%20qui%20paie%20et%20pour%20qui.md).

## The idea: confirm before you dispatch

KinGuard fuses independent reports that are close in space and time into **one incident**. The incident becomes **confirmed** at the second independent witness, or as soon as a trusted responder validates it. That is what the former case engine did with scam messages across channels; it now filters hoaxes and duplicates for the dispatcher.

**Who uses it**

| Who | Surface | What they do |
|---|---|---|
| Witness, anyone | **PWA** (a link shared on WhatsApp, nothing to install) | "Report an emergency": type, position, a landmark |
| Partner drivers and people at known risk | **Android app** | SOS and "I'm a witness" buttons, saved places, SMS fallback, position updates during the incident |
| Dispatcher (SAMU, fire brigade, ministry platform) | **Web dispatch map** | Sees unconfirmed then confirmed incidents, assigns the nearest unit, follows the timers |
| Receiving facility and the victim's relative | **Signed 72 h web link** | Pre-alert sheet: what happened, where, when, the unit assigned. The dispatcher creates the facility's link in one click once the incident is confirmed; the relative's link goes by SMS when the victim raised an SOS from the Android app |

**Who pays** (the RapidSOS model): free for public responders, paid by organisations whose people are on the road, first a ride-hailing or moto-taxi platform or its insurer, then fleets and employers with a duty of care. Nobody is asked to download and pay for an emergency app. Details: [docs/scope.md](docs/scope.md).

### What KinGuard is not
Automatic caller location (AML/ELS) exists where operators and governments deployed it; heavy dispatch software (CentralSquare, Carbyne, RapidSOS) serves centres that are already equipped; m-mama runs maternal emergency transport through a call centre. **Our contribution is the confirmation layer: located reports fused into confirmed incidents, without any operator agreement, plus the pre-alert to the facility.** We never claim to integrate with the 112 or 166 call centres or to receive AML in Benin.

---

## How it works

```
PWA (witness) ────────┐
                      ├─► POST /reports ─► Incident fusion ─► Dispatch map (web) ─► assign a unit
Android (SOS/witness) ┘   (position,        (distance + time,    unconfirmed → confirmed
     │                     accuracy,         distinct devices,    → assigned → arrived
     └─ SMS fallback       landmark)         trusted responders)      │
                                                                      ├─► Pre-alert sheet (facility, signed link)
                                                                      ├─► Relative alert (SMS + signed link)
                                                                      └─► Nearby partner drivers (next)
```

1. **Report**: position (GPS/network, accuracy in metres), incident type, landmark, optional saved place, sent over HTTPS; SMS fallback with a Plus Code when there is no data.
2. **Fusion**: reports within a radius and a time window, from distinct devices, become one incident with a confidence score.
3. **Confirmation**: second independent report, or validation by a trusted responder. Deterministic rules, no LLM.
4. **Dispatch**: the dispatcher sees the incident on the map, assigns a unit, and the timers run (report → confirmation → assignment → arrival).
5. **Alerts**: pre-alert sheet to the facility, link to the relative. Next: notify nearby trained partner drivers (#75).

Details: [docs/architecture.md](docs/architecture.md).

### Safety and privacy (non-negotiable)
- **Position only at alert time**, plus updates while the incident is open. Never continuous tracking.
- **Saved places stay on the phone** and leave it only inside an alert.
- The dispatcher always sees **where a position comes from**: live GPS with its accuracy, or a place saved by the person.
- **No LLM decides anything**: fusion, confirmation and alerts are deterministic code.
- Health data minimised, explicit consent, declaration planned with Benin's data protection authority (APDP).
- We promise **minutes saved**, never "lives saved": no controlled trial supports that claim yet.

---

## Try it

**Online.** Open [the witness page](https://kinguard-web-ce415a5e.deployxa.online/report) on a phone (mobile data) and report a road crash: one witness, a grey dot. Report the same type from a laptop on another connection, with the pin on the same spot: the incident is confirmed. The dispatch map needs a paired console: ask the team for a pairing code, or watch it in the [video](https://youtu.be/-RpDs9sif-s) from 0:28.

**Locally, in five minutes** (Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 22):

```bash
# 1. API, in-memory store
cd backend && cp .env.example .env            # set KINGUARD_SECRET_KEY and KINGUARD_ADMIN_TOKEN
uv sync && KINGUARD_CORS_ORIGINS='["http://localhost:3000"]' uv run uvicorn app.main:app --port 8000

# 2. Web, in another terminal
cd web && npm install && KINGUARD_API_URL=http://localhost:8000 npm run dev   # http://localhost:3000

# 3. Play the demo scenes against the API (crash with three witnesses, birth at home, hoax)
cd backend && KINGUARD_ADMIN_TOKEN=... uv run python -m demo.replay --all --speed 0.2
```

Then pair a dispatcher console to watch the map ([backend README](backend/README.md#run-it)), or build the Android app ([android/README.md](android/README.md)). The scenes are described in [docs/demo.md](docs/demo.md); deployment in [docs/deployment.md](docs/deployment.md).

## Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI, Supabase (Postgres + PostGIS) |
| Mobile | Native Android app (Kotlin, Jetpack Compose), Fused Location Provider |
| Web | Next.js: dispatch map, pre-alert sheet, PWA for witnesses |
| Alerts and SMS fallback | [SMSGate](https://sms-gate.app/) on an Android phone with a local SIM, signed webhooks ([decision](docs/sms-provider.md)); code ready, no gateway phone connected to the live API yet |
| Hosting | Deployxa, one Docker image per service ([deployment guide](docs/deployment.md)) |

## Repository layout

```
backend/      FastAPI: reports, incident fusion, dispatch, alerts, signed links
android/      Native Android app: SOS, witness report, saved places, SMS fallback
web/          Next.js: dispatch map, pre-alert sheet, witness PWA
docs/         Scope, architecture, API, contributing
reports/, research_notes/   Background research (Dec 6, 2026)
```

---

## MVP scope

| ✅ In | ❌ Out |
|---|---|
| Witness PWA and Android app (SOS, witness, saved places, SMS fallback) | Integration with the 112 / 166 call centres or AML reception |
| Incident fusion and confirmation | iOS app |
| Dispatch map with simulated units around Cotonou, timers | Real ambulance fleet tracking |
| Pre-alert sheet for the facility, relative alert | Medical triage or advice |
| Buyer view: fleet incidents, median delays, export | Pre-registration map of pregnant women (sensitive data) |
| EN + FR | Real third-party data |

Any scope change needs an explicit decision from Jean-Victor. Details: [docs/scope.md](docs/scope.md).

---

## Results

Measured on simulated days in Cotonou, through the real fusion code; conditions and limits in [docs/evaluation.md](docs/evaluation.md).

| | Result |
|---|---|
| Attacks one person can run alone (two phones on one account, private windows, a forged address…), on the real API | **0 of 10** confirm a fake incident, 4 of 10 before the anti-hoax rules. Two internet connections and two browsers still count as two witnesses ([docs/hoax-tests.md](docs/hoax-tests.md)) |
| Lone senders and repeating hoaxers confirmed, simulated | **0 out of 800**, guaranteed by the rules: one phone or browser repeating itself stays one witness |
| Witnesses with GPS fused into one incident | **98–100 %** |
| Two different scenes merged | **≤ 1 %** of incidents at 800 scenes a day |
| Scenes split in two by a network position (100–800 m) | 13–20 %: the safe failure, a second grey dot the dispatcher dismisses |
| `POST /reports`, server side | median 8.7 ms, p95 11.1 ms |

These are simulations, not field data: we claim minutes saved for the dispatcher, never lives saved.

## Team

| Role | Member | Responsibility |
|---|---|---|
| P1 | Victor | Product lead; Android screens, web (dispatch map, pre-alert sheet), PWA |
| P2 | Shalom | Alert delivery (relatives, nearby drivers, facility), SMS fallback |
| P3 | Darel | Backend: API, database, incident fusion |
| P4 | Raoul | Security, anti-hoax, privacy (APDP); Android position capture and saved places |
| P5 | Yanis | Deployment, demo scenarios, evaluation, docs, video, Devpost |

Project owner: Jean-Victor Brun ("Vinksmark"). How to contribute: [docs/contributing.md](docs/contributing.md).

## Timeline

| Week | Goal |
|---|---|
| W3 end (Dec 6–7) | Pivot: docs, issues, report format, fusion design |
| W4 (Dec 7–13) | Report API and fusion, Android SOS/witness, PWA, dispatch map |
| W5 | Pre-alert sheet, alerts, buyer view, tests on real phones, **feature freeze Dec 18**, **filming Dec 19–20**, jury presentation |
| W6 | Devpost page, editing, **submission Dec 25 before noon** (official deadline: Dec 26, 5:00 PM Eastern = 23:00 Benin time) |

---

## Tool declaration (GenHacks rule)

The hackathon requires declaring AI tools, APIs and libraries. Keep this list up to date with every addition.

- **AI / LLM:** none in the product.
- **Generative media:** the landing page's background video was generated with Google Flow (model Omni 1.2 Flash) from a text prompt, in a documentary style; it shows no real person or event. The demo video's English voice-over is synthetic: Kokoro (open-weight text-to-speech, Apache 2.0), voice `am_puck`, generated offline from our script.
- **APIs:** SMS through [SMS Gateway for Android (SMSGate)](https://sms-gate.app/), Apache 2.0, on an Android phone with a local SIM (see [SMS provider decision](docs/sms-provider.md)); map tiles: OpenStreetMap standard tile layer (© OpenStreetMap contributors, ODbL; demo use under the OSMF tile usage policy).
- **Libraries:** Android: AndroidX, Jetpack Compose (Material 3), Room, WorkManager, DataStore, OkHttp, kotlinx.serialization, kotlinx.coroutines, Google Play services location. Web: Next.js, React, Leaflet (maps), three.js (3D scene of the landing page), GSAP with ScrollTrigger and Lenis (scroll animations of the landing page); fonts Geist and Instrument Serif (SIL Open Font License, self-hosted by next/font). Backend and web: see `backend/pyproject.toml` and `web/package.json`. Database: Supabase Postgres with the PostGIS extension.
- **Coding and research assistance:** Claude Code (Anthropic), for code, tests, documentation and the research notes in `research_notes/`. Every claim in the docs links to its source.

> This project was started **after** the hackathon began (Nov 1, 2026). No prior code is reused.

## License

[MIT](LICENSE). Map data © OpenStreetMap contributors (ODbL); fonts under the SIL Open Font License.
