# Video (#30): 3:00 script and edit plan

The video carries the judging: no live pitch. English voice-over (or French voice with English captions), captions burned in, ≤ 3:00. Every figure on screen is sourced or measured ([evaluation.md](../evaluation.md)). Never "saves lives", never "integrated with the 112".

## Final cut (Dec 25)

[youtu.be/-RpDs9sif-s](https://youtu.be/-RpDs9sif-s), unlisted, 2:43, English voice-over and English captions burned in. It replaces two uploads of the same day: a first cut whose logo cards rendered blank, then a silent cut (2:39).

- Recorded by a script, not by hand: Playwright drives a dispatch console (1600×900) and three phone browsers (430×932, GPS set by the browser) against a local API on the memory store, then ffmpeg composes the shots and the captions. Every state on screen comes from the real code.
- While the grey dot appears, turns red and stays grey for the hoax, a green-framed inset magnifies the Étoile Rouge / Dantokpa area over the empty lake, so the dot is readable on a phone screen.
- The local API ran with `KINGUARD_FUSION_ONE_WITNESS_PER_NETWORK=false`: the two witness phones share the laptop's connection, where real phones would use two. See [demo.md](../demo.md).
- The SMS scene posts a signed `sms:received` event to `/sms/inbound`, as SMSGate would; the phone on screen is a drawn mock-up showing the real reply text, labelled "SMS gateway simulated in this take".
- The voice-over is synthetic: Kokoro (open-weight text-to-speech model, Apache 2.0), voice `am_puck`, generated offline from the script, one take per shot, mixed with ffmpeg and normalised to -16 LUFS. The words match the captions.
- Opening shot: the landing page footage (generated with Google Flow, see the tool declaration). The ambulances are simulated, as the closing card says.
- Not shot: the relative's SMS on a real phone and airplane mode on the Android app (no free Android device and no gateway online on Dec 25).

| Time | Shot |
|---|---|
| 0:00 | Hook over the landing footage: a moto crash at a crossroads, nobody can say where |
| 0:09 | The problem, sourced: Benin's 15-minute target (WHO), 9 of 25 countries pass the caller's location (World Bank) |
| 0:21 | Logo and tagline |
| 0:28 | Witness A reports a road crash: grey dot |
| 0:45 | Witness B, a few metres away: the dot turns red; a crash 3 km away stays separate |
| 1:04 | The dispatcher opens the incident and assigns the nearest unit; timers run |
| 1:20 | The facility opens the signed pre-alert sheet |
| 1:32 | SMS report `KG BEBE <plus code> <landmark>` (gateway simulated) |
| 1:47 | Hoax: one phone sends "fire" three times, stays grey, dismissed |
| 2:18 | Results (simulation) and closing card |

## Original plan (Dec 18)

The demo shots come from [demo.md](../demo.md): run the replay at speed 1 and film the map and the phones. Keep a screen recording of every step as a backup take.

## Storyboard

| Time | Picture | Voice / caption |
|---|---|---|
| 0:00–0:15 | Cotonou crossroads at night, moto-taxis (our footage or the landing video). A phone screen: "Where are you?" | "A moto crash at Étoile Rouge. Three people call the SAMU. Nobody can say exactly where." |
| 0:15–0:30 | Plain cards: *No position. No address. No confirmation.* Source captions | "Benin's target: 15 minutes from a serious crash to professional care, by 2030 (WHO). Of 25 Sub-Saharan countries surveyed by the World Bank, only 9 pass the caller's location or identity to responders." |
| 0:30–0:40 | Logo + tagline | "KinGuard: one tap, a confirmed and located emergency, and the hospital warned before you arrive." |
| 0:40–1:05 | Split screen: phone on the PWA → map. First report: **grey dot** | "A witness opens a link, taps 'road crash'. Position and accuracy go with it. On the dispatcher's map: a grey dot. Not confirmed: it could be a rumour." |
| 1:05–1:25 | Second phone reports → **the dot turns red**, "2 witnesses" | "A second, independent witness. Red: confirmed. A crash 3 km away stays separate." |
| 1:25–1:45 | Dispatcher assigns: the nearest ambulance moves, the timers run | "The dispatcher sends the nearest ambulance. Every step is timed: report, confirmation, assignment, arrival." |
| 1:45–2:05 | Phone of the facility opens the pre-alert sheet; a second phone **receives the SMS** (the relative, a team member) | "The emergency room gets a pre-alert sheet before the patient arrives. The family gets a link." |
| 2:05–2:20 | Phone in airplane mode → SMS `KG CRASH …` → it appears on the map | "No data? The Android app sends an SMS, and it lands on the same map." |
| 2:20–2:35 | Hoax: one phone sends three times, the dot stays grey, dismissed | "One phone repeating itself stays one witness: it cannot confirm an incident alone." |
| 2:35–2:50 | Results card | "In our simulations through the real code: 0 of 800 lone senders confirmed; witnesses with GPS in one incident 98–100 % of the time. Simulated, not field data." |
| 2:50–3:00 | Team, Cotonou; who pays | "The ambulances in this demo are simulated; next is a pilot with real drivers. Free for the SAMU, paid by the platforms whose drivers are on the road. Built in Cotonou by five Epitech students. KinGuard." |

## Shots to have (check before editing)

- [ ] Night or street footage of a crossroads (ours, no identifiable faces without consent)
- [ ] PWA report on a real phone, screen recording
- [ ] Dispatch map during `crossroads` at speed 1: grey → red → assigned → en route (local API, or see "One network, one witness" in `docs/demo.md`)
- [ ] Second witness phone on mobile data, not the first phone's Wi-Fi: two browsers on one network count as one witness
- [ ] Pre-alert sheet opened on a phone
- [ ] Relative SMS received on a team member's phone (with `--relative-phone`)
- [ ] SMS fallback in airplane mode (needs the S10 gateway online)
- [ ] `hoax` scene: three reports, still grey
- [ ] Team shot

## Edit

- Captions burned in, 1080p, the map in full screen when the dot changes colour.
- No music over the voice in the demo part; the change of colour is the moment.
- Upload to YouTube (unlisted is fine), embedding on; paste the link in Devpost.

