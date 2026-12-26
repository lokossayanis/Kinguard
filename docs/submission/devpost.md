# Devpost submission (#31)

Text to paste into the Devpost form, field by field. English, as the judging is in English. Every figure comes from [evaluation.md](../evaluation.md), [hoax-tests.md](../hoax-tests.md) or a source in the [research report](../../reports/Urgences%20qui%20paie%20et%20pour%20qui.md); do not add one that is not. Anything simulated is called simulated.

## Before submitting (checklist)

- [x] Video uploaded (YouTube, unlisted, embedding on, ≤ 3:00, English captions) and its link in the form: [youtu.be/-RpDs9sif-s](https://youtu.be/-RpDs9sif-s), 2:43, English voice-over
- [ ] All five members added to the project on Devpost
- [x] **Additional Info → "Sponsor / Special Prizes":** Healthcare & Environmental (our track) and Best Use of Deployxa (site and API run there). Not Agentboxd (not used), not OpenDesign (our video is not made with OpenMotion)
- [x] Repo public: https://github.com/lokossayanis/Kinguard
- [x] "Try it out" links answer from mobile data: https://kinguard-web-ce415a5e.deployxa.online and https://kinguard-web-ce415a5e.deployxa.online/report (on Dec 25 at 11:15 UTC the web answered 503 "no available server"; cause: the web project was over its 1 GB disk quota, fixed on Dec 26 with a smaller image on a new project, hence the new URL). On Dec 26 at 21:40 Benin time a report sent from an iPhone on /report reached the production database with its GPS fix (13 m); the test was then deleted
- [x] Production API on Postgres, not the memory store, so the judges see the same board twice: `/health` answers `"store":"postgres"` since Dec 26
- [ ] The rules page states no scoring grid and no video length: judges score within the track, then the best projects overall for the top 3. We keep the video ≤ 3:00 anyway
- [ ] Submitted before the deadline: Dec 26, 5:00 PM Eastern = 23:00 in Benin

## Project name

KinGuard

## Elevator pitch (200 characters max)

> Two strangers report the same crash from their phones. KinGuard turns it into one confirmed, located red dot on the dispatcher's map and a pre-alert link for the hospital. Nothing to install.

(191 characters)

## Thumbnail

Uploaded Dec 25: the dispatch map at the moment the dot turns red, logo and one line (1500 × 1000). Gallery: the same frame, the pre-alert sheet, the hoax test, the results card, each with a caption.

## About the project

### Inspiration

In Cotonou, when a moto-taxi crashes at a crossroads, people call for help. Nobody can say exactly where: "after the pharmacy, blue gate" is not an address a driver finds at night. The dispatcher cannot tell a real crash from a rumour or a duplicate, and the emergency room learns about the patient when the patient comes through the door.

Benin bought 188 ambulances for its SAMU (gouv.bj, 2024) and its WHO country profile sets a target of **15 minutes from a serious crash to professional emergency care by 2030**. The vehicles exist; the link between the scene and the responders is missing. Rich countries solved part of it with phones that send their position to the emergency number (AML, Android ELS). Google lists no African country where this runs, and of 25 Sub-Saharan countries surveyed by the World Bank in 2019, only 9 reported passing the caller's identity or location to responders. Road crashes kill 1.19 million people a year (WHO, 2023), and in the WHO African Region these deaths rose 17% between 2010 and 2021.

### What it does

- **Anyone reports in one tap.** A web page shared on WhatsApp, with nothing to install, asks three things: what happened, where (GPS with its accuracy, a pin, or a saved place like "Home"), and a landmark.
- **Reports become one confirmed incident.** Reports close in space and time fuse into one incident. Its dot turns from grey to red at the second independent witness, or at once when a trained partner driver reports. One phone repeating itself stays one witness, and so do several phones on one account or several browsers on one network.
- **The dispatcher acts.** A web map built for the SAMU shows the incidents and the nearest available ambulance, and times every step: report, confirmation, assignment, arrival. The ambulances in our demo are simulated.
- **The hospital knows first.** Once an incident is confirmed, the dispatcher creates a signed, read-only pre-alert link for the receiving facility in one click: what happened, where, how it was confirmed, which unit. It updates by itself and expires after 72 hours.
- **No data? SMS.** `KG CRASH <plus code> <landmark>` sent by SMS lands on the same map, and the sender gets a reply. When a victim raises an SOS from our Android app, their saved relative gets an SMS with a link to follow the response. 43% of Benin's mobile subscriptions are still 2G (ARCEP, March 2026), so data cannot be assumed. The SMS code is built and tested, but no gateway phone is connected to the live deployment: the video shows this scene with a mock-up phone labelled "simulated".
- **The payer sees its fleet.** A ride-hailing platform or its insurer sees the incidents involving its drivers and the median delays, and can export them.

Free for public responders, paid by the organisations whose people are on the road.

### How we built it

- **Backend:** FastAPI on Postgres + PostGIS (Supabase image). Incident fusion is plain, deterministic code: a report joins the nearest open incident within 150 m plus its own accuracy (capped), within 15 minutes, with a compatible type. Reports are fused one at a time behind a Postgres advisory lock, so two witnesses reporting in the same second never open two incidents. Row Level Security on every table, hashed device tokens, HMAC-signed share links and SMS webhooks.
- **Web:** Next.js 16 and React 19 for the witness page, the dispatch map (Leaflet, OpenStreetMap), the pre-alert sheet, the fleet view, and a landing page in three.js and GSAP.
- **Android:** Kotlin and Jetpack Compose: SOS and witness buttons, Fused Location Provider, saved places kept on the phone, an offline outbox, SMS fallback. The last verified build is from Dec 17; the location and SMS screens added after that were not rebuilt before the deadline, because GitHub Actions stopped running on our account (a billing issue).
- **SMS:** SMSGate, an open-source gateway app, on an Android phone with a local SIM, with signed webhooks both ways. No aggregator contract needed.
- **Deployment:** API and web on Deployxa, one Docker image per service.
- **No LLM decides anything.** In a dispatch decision, every confirmation has to be explainable in one sentence: "two different phones reported a crash 40 m apart, two minutes apart."

### How we used Deployxa

Everything a judge can open runs on Deployxa: the web app (landing, witness page, dispatch map, pre-alert sheets) at kinguard-web-ce415a5e.deployxa.online and the FastAPI backend at kinguard-backend.deployxa.online. One Docker image per service, configured by environment variables with no secret in Git, redeployed from `main`. The SMS webhook ships in the same API image and switches on when a gateway phone is configured. The deployment guide, with the Deployxa settings we learned the hard way, is `docs/deployment.md`.

### Try it

1. Open https://kinguard-web-ce415a5e.deployxa.online/report on your phone (mobile data) and report a road crash: you get "1 witness".
2. Report the same type from a laptop on another connection, placing the pin on the same spot: the incident is confirmed.
3. The dispatch map needs a paired console. The video shows it from 0:28; for a live pairing code, contact the team on Devpost.

### Challenges we ran into

- **We pivoted on Dec 6**, a month in, from anti-scam to emergency response, after research showed who pays for emergency care: institutions, never the victim. We kept the core idea (trust a signal once others confirm it) and rewrote the rest in twelve days.
- **Location is the hard part.** Our own evaluation showed that a network position, 100 to 800 m off, splits one scene into two incidents in 13–20% of multi-witness scenes in simulation. We chose to let it split, because a second grey dot is easy to dismiss, rather than widen the radius and merge two different emergencies.
- **One person can fake many witnesses.** Our first rules let 4 of 10 single-person attacks confirm a fake incident on the real API (two phones on one account, private windows, a forged address...). After the anti-hoax rules, none of the 10 does. Two internet connections and two browsers still count as two witnesses until the dispatcher dismisses the hoax; after that, those devices weigh half for 30 days.
- **Emergency numbers.** Our first build dialled 166; the regulator's list gives 112 to the SAMU. We fixed it and now check every number against the official ARCEP list.

### Accomplishments that we're proud of

- **0 of 10** attacks one person can run alone confirmed a fake incident on the real API, down from 4 of 10 before the anti-hoax rules.
- In simulated days in Cotonou, run through the real fusion code, witnesses with GPS land in one incident 98–100% of the time, and two different scenes merge in at most 1% of incidents. None of the 800 lone senders and repeat hoaxers was confirmed, which our rules guarantee by design. These are simulations, not field data; the conditions are in the repo.
- 424 backend tests (294 run without a database, 130 against Postgres), including the three demo scenes, which a script replays and checks step by step.
- The whole flow, from the witness's phone to the hospital's pre-alert sheet, runs in a browser.

### What we learned

Dispatchers do not lack alarms. They lack alarms they can trust and locate, so confirmation matters more than detection. We also learned to be strict with numbers: we promise minutes saved for the dispatcher, never lives saved, until a field trial says so.

### What's next for KinGuard

- Measure location accuracy on real phones in Cotonou (the protocol is ready), and ask witnesses with a weak fix for a landmark or a pin.
- Connect a gateway phone so SMS reports and relative alerts run live.
- A pilot with one moto-taxi platform or its insurer, with drivers as trained witnesses.
- Meet the SAMU and the Ministry of Health. KinGuard would feed their planned alert platform; it does not replace it.

## Built with

`python` `fastapi` `postgresql` `postgis` `supabase` `next.js` `react` `typescript` `leaflet` `openstreetmap` `three.js` `gsap` `kotlin` `jetpack-compose` `android` `sms-gateway` `docker` `deployxa`

## Declarations (must match the README)

No AI in the product. The landing page's background video was generated with Google Flow; the demo video opens on the same footage. The video's voice-over is synthetic (Kokoro, open source, voice am_puck). Claude Code helped with code, tests, documentation and research notes. APIs, libraries and licenses: README, section "Tool declaration".
