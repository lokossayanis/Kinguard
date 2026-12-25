# Devpost submission (#31)

Text to paste into the Devpost form, field by field. English, as the judging is in English. Every figure comes from [evaluation.md](../evaluation.md) or a source in the [research report](../../reports/Urgences%20qui%20paie%20et%20pour%20qui.md); do not add one that is not.

## Before submitting (checklist)

- [x] Video uploaded (YouTube or Vimeo, public or unlisted, embedding on, ≤ 3:00, English or English captions) and its link in the form: [youtu.be/UCm7cbSq3I0](https://youtu.be/UCm7cbSq3I0), unlisted, 2:44
- [ ] All five members added to the project on Devpost
- [ ] **Additional Info → "Sponsor / Special Prizes":** select **Healthcare & Environmental** (our track) **and Best Use of Deployxa** (site, API and SMS webhook run there). Not Agentboxd (not used), not OpenDesign (our video is not made with OpenMotion)
- [ ] Repo link: https://github.com/lokossayanis/Kinguard (public before the deadline, or judges added)
- [ ] "Try it out" links: https://kinguard-web.deployxa.online and https://kinguard-web.deployxa.online/report
- [ ] Production API on Postgres, not the memory store, so the judges see the same board twice
- [ ] The rules page states no scoring grid and no video length: judges score within the track, then the best projects overall for the top 3. We keep the video ≤ 3:00 anyway
- [ ] Submitted **Dec 25 before noon** (deadline Dec 26, 5:00 PM Eastern = 23:00 in Benin)

## Project name

KinGuard

## Elevator pitch (200 characters max)

> Witnesses' phones turn an emergency into one confirmed, located incident on the dispatcher's map, and warn the hospital and the family before the ambulance arrives. No app needed.

(179 characters)

## Thumbnail

The dispatch map at the moment the grey dot turns red, with the tagline. 3:2, at least 1200 × 800.

## About the project

### Inspiration

In Cotonou, when a moto-taxi crashes at a crossroads, people call. Nobody can say exactly where: "after the pharmacy, blue gate" is not an address. The dispatcher cannot tell a real crash from a rumour or a duplicate, and the emergency room learns about the patient when the patient arrives.

Benin bought 188 ambulances for its SAMU and set itself a target of **15 minutes from a serious crash to professional emergency care by 2030** (WHO country profile). What is missing is the link between the scene and the responders. Rich countries solved part of it with phones that send their position to the emergency number (AML, Android ELS); no African country is on Google's list, and of 25 Sub-Saharan countries surveyed by the World Bank only 9 pass the caller's identity or location to responders. Road crashes kill 1.19 million people a year (WHO, 2023); in the WHO African Region deaths rose 17% between 2010 and 2021.

### What it does

- **Anyone reports in one tap.** A web page shared on WhatsApp (installable, nothing to download) or our Android app: what happened, where (GPS with its accuracy, a pin, or a saved place like "Home"), a landmark. With no data, the Android app sends an SMS `KG CRASH <plus code>`, received by our own SMS gateway: 43% of Benin's mobile subscriptions are still 2G (ARCEP, March 2026).
- **Reports become one incident, confirmed.** Reports close in space and time fuse into one incident. It turns from grey to red at the **second independent witness**, or at once when a trained partner driver reports. One phone repeating itself stays one witness, and so do several phones on one account or several browsers on one network: none of the ten attacks one person can run alone confirmed an incident on the real API (four did before these rules). Two internet connections and two browsers still count as two, until the dispatcher dismisses the hoax.
- **The dispatcher acts.** The SAMU's web map shows incidents and the nearest available ambulance; timers run from report to confirmation, assignment and arrival.
- **Everyone who needs to know, knows.** The receiving facility gets a pre-alert sheet (a signed, read-only link valid 72 h). The victim's relative gets an SMS with the same link.
- **The payer sees its fleet.** A ride-hailing platform or its insurer sees incidents involving its drivers and the median delays, exportable.

Free for public responders; paid by the organisations whose people are on the road.

### How we built it

- **Backend:** FastAPI on Postgres + PostGIS (Supabase image). Incident fusion is pure, deterministic code: a report joins the nearest open incident within 150 m plus its own accuracy (capped), within 15 minutes, with a compatible type. Reports are fused one at a time behind a Postgres advisory lock so two simultaneous witnesses never open two incidents. Row Level Security on every table, hashed device tokens, HMAC-signed share links and SMS webhooks.
- **Web:** Next.js 16 / React 19: the witness PWA, the dispatch map (Leaflet, OpenStreetMap), the pre-alert sheet, the fleet view, and a landing page in three.js and GSAP.
- **Android:** Kotlin and Jetpack Compose, Fused Location Provider, saved places kept on the phone, an offline outbox, SMS fallback.
- **SMS:** SMSGate on an Android phone with a Beninese SIM, signed webhooks in both directions. No SMS aggregator needed.
- **Deployment:** API, web and SMS webhook on Deployxa, one Docker image per service.
- **No LLM decides anything.** Every confirmation can be explained in one sentence.

### How we used Deployxa

Everything a judge can open runs on Deployxa: the web app (landing, witness PWA, dispatch map, pre-alert sheets) at kinguard-web.deployxa.online and the FastAPI backend at kinguard-backend.deployxa.online, including the signed webhook that receives SMS from our gateway phone. One Docker image per service, configured by environment variables (no secret in Git), redeployed from `main`; the deployment guide is `docs/deployment.md`.

### Challenges we ran into

- **We pivoted on Dec 6**, a month in, from anti-scam to emergency response, after research showed who pays for emergency care (institutions, never the victim). We kept the core idea, *trust a signal once others confirm it*, and rewrote the rest in twelve days.
- **Location is the hard part.** Our own evaluation showed that a network position (100–800 m off) is what splits one scene into two incidents. We chose to let it split, the safe failure, rather than widen the radius and merge different emergencies.
- **Emergency numbers.** Our first build dialled 166; the regulator's list gives 112 to the SAMU. We fixed it and now check every number against the official ARCEP list.
- **SMS without an aggregator contract:** a phone with a local SIM, signed webhooks, and replies capped per hour.

### Accomplishments that we're proud of

- **0 of 800** lone senders and repeating hoaxers were confirmed in our simulated days, and **0 of 10** attacks one person can run alone on the real API (4 of 10 before the anti-hoax rules); witnesses with GPS land in one incident 98–100 % of the time, and different scenes merge in at most 1 % of incidents (simulation through the real fusion code, conditions in the repo).
- More than 300 backend tests, run on the in-memory store and on Postgres, including the three demo scenes, which are replayed by a script that checks every step.
- It runs today, online, on cheap Android phones and any browser.

### What we learned

Confirmation matters more than detection: dispatchers do not lack alarms, they lack alarms they can trust and locate. And be honest with numbers: we promise minutes saved for the dispatcher, never lives saved, until a field trial says so.

### What's next for KinGuard

- Field-test location accuracy on real phones in Cotonou (protocol ready), and ask witnesses with a weak fix for a landmark or a pin.
- A pilot with one moto-taxi platform or its insurer: drivers as trained witnesses.
- Meet the SAMU and the Ministry of Health: KinGuard feeds their planned alert platform, it does not replace it.

## Built with

`python` `fastapi` `postgresql` `postgis` `supabase` `next.js` `react` `typescript` `leaflet` `openstreetmap` `three.js` `gsap` `kotlin` `jetpack-compose` `android` `sms-gateway` `docker` `deployxa`

## Declarations (must match the README)

No AI in the product. The landing page's background video was generated with Google Flow; the demo video opens on the same footage. Claude Code helped with code, tests, documentation and research notes. APIs, libraries and licenses: README, section "Tool declaration".
