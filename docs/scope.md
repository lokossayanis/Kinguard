# Scope and positioning

## Differentiator (for the judges)

> Others locate a caller or dispatch a known incident; we confirm it first. KinGuard fuses independent, located reports from witnesses' phones into one confirmed incident on the dispatcher's map, without any operator agreement, and warns the receiving facility before the patient arrives.

**Tagline:** One tap, a confirmed and located emergency, and the hospital warned before you arrive.

**30-second pitch:** A motorbike crash at a Cotonou crossroads. Three people call, nobody can say exactly where, and the dispatcher cannot tell a real crash from a rumour. With KinGuard, two drivers tap "I'm a witness": on the SAMU map a grey dot turns red, *confirmed*, a few metres from the crash. The dispatcher assigns the nearest ambulance, the emergency room gets a pre-alert sheet, the victim's sister gets a link. Free for the SAMU, paid by the platforms whose drivers are on the road.

## Who needs it, who pays

Worldwide, an institution pays for emergency response, never the victim ([report](../reports/Urgences%20qui%20paie%20et%20pour%20qui.md)). Consumer emergency apps (Flare/Rescue.co, Emergency Response Africa) stayed small.

| Role | Who | Pays? |
|---|---|---|
| First buyer | A ride-hailing or moto-taxi platform (e.g. Gozem) or its insurer: drivers become trained witnesses, incidents open the insurance claim | Yes: a few hundred FCFA per driver per month (hypothesis to test) |
| Next buyers | Delivery fleets, road hauliers, mining and construction companies with a duty of care | Yes |
| Users, free | SAMU, fire brigade, the ministry's emergency alert platform | No: they are the impact showcase, like 911 centres for RapidSOS |
| Grants | UN Road Safety Fund, innovation prizes | One-off |

Gozem's interest is a hypothesis: no source shows an emergency button in its app. One contact with Gozem Bénin or Atlantique Assurances before Dec 18 is worth more than any slide.

## What is NOT new (do not present it as such)

| Feature | Already done by |
|---|---|
| Automatic caller location on emergency calls | AML / Android ELS / Apple (Europe, US, Brazil, Mexico…; no African country listed) |
| Dispatch software for equipped centres | CentralSquare, Hexagon, Carbyne, RapidSOS |
| Emergency platform with a call centre | Rescue.co (Kenya), 912Rwanda, Emergency Dispatch Africa, Beacon (Malawi 118 pilot) |
| Maternal emergency transport | m-mama (Tanzania, Lesotho, Kenya), UNFPA "Two Hours to Life" (Benin) |
| Crash detection | L-Guard (Rwanda, Imagine Cup 2026) |
| Address replacement by GPS codes | Plus Codes, SnooCODE (Ghana) |

**Our contribution:** confirmation of incidents from independent located reports (anti-hoax, anti-duplicate), working without any operator or government integration, plus the pre-alert sheet to the facility. Insist on *confirmation and dispatch*, not detection.

## Decisions

| Date | Decision | Why |
|---|---|---|
| Dec 1 | **The name "KinGuard" is kept.** Android `applicationId`: `io.github.lokossayanis.kinguard`. | Decision of the product lead. `com.kinguard.app` is taken on Google Play. |
| Dec 6 | **Pivot from anti-scam to emergency response**, theme Healthcare & Environmental. The anti-scam work stays in Git history. | The theme asks for health or environment impact; anti-scam is crowded and consumers will not pay for it. Research: [health systems](../reports/Urgences%20qui%20paie%20et%20pour%20qui.md). |
| Dec 6 | **Build the responder side (variant A).** Pre-registration of people at risk (variant B) is only an optional field of the incident. | A has a buyer (platforms, insurers) and a documented gap; B is covered by m-mama and its only buyer is a donor. |
| Dec 6 | **No app to download for witnesses: a PWA**, plus a native Android app for partner drivers and people at risk. | Answers "people won't install it": a link on WhatsApp is enough. Android adds SMS fallback, saved places and updates in the background. |
| Dec 6 | **Saved places chosen by the user**, stored on the phone, sent only with an alert. | GPS is weak indoors and addresses do not exist; a landmark the person wrote is what dispatchers ask for. |
| Dec 6 | **No LLM in the product.** | Fusion and confirmation must be deterministic and explainable; no medical advice is generated. |
| Dec 6 | **Demo data: synthetic scenarios** around real Cotonou crossroads, simulated units. No real third-party data. | No consent to collect; replayable every Friday. |

## In / out

**In:** witness PWA, Android app (SOS, witness, saved places, SMS fallback, position updates during an incident), report API, incident fusion and confirmation, dispatch map with simulated units and timers, pre-alert sheet (signed 72 h link), relative alert, buyer view (fleet incidents, median delays, export), EN + FR.

**Out (unless the project owner explicitly decides otherwise):** integration with the 112 or 166 call centres or AML reception, real fleet tracking, iOS, medical triage or advice, map of pregnant women or any permanent map of vulnerable people, continuous tracking, automatic crash detection, payments, real third-party data.

## Open questions (one contact each, before Dec 8 evening)

1. **The ministry's emergency alert platform** presented on Nov 17, 2026: what does it do? If it already confirms incidents from several reports, refocus on the pre-alert sheet and the driver network. Position: we *feed* it, we never replace it.
2. **The 166 today**: did the July 2025 outages get fixed? Who answers, from where?
3. **Gozem or its insurer**: is an emergency button for drivers of interest, and who decides?
4. **Eligibility:** written confirmation from the organizers that Benin is eligible (asked by Victor on Dec 1).

### Answers so far (#60)

**1. The ministry's platform (desk research by Victor, Dec 17).** The Minister of Health, Benjamin Hounkpatin, presented it at the Cyber Africa Forum in Cotonou on Nov 17, 2026, as part of a digital health plan. It is a project, not a running service: the government plans the infrastructure, standards and rules over 18 to 36 months. As described, it links **health facilities to each other**: a facility reports a patient who needs fast care and alerts the referral hospital so it can prepare. It must run on basic equipment, work with poor connectivity, and keep health data on servers in Benin. No source says it takes reports from the public, uses witness positions, or confirms an incident from several reports.
- **Decision: no refocus.** Fusion and confirmation of witness reports stay our core. Our pre-alert sheet covers the step *before* the first facility (scene → facility), which the ministry's plan does not cover. Position kept: we feed it, we never replace it. In the video, say it is "planned over the next 18 to 36 months" at most, never "it does not work".
- Constraints we share: KinGuard is built for cheap Android phones and any browser (not yet measured on real devices), and the SMS fallback without data (#76, Shalom) answers poor connectivity once it is merged. Hosting in Benin depends on where we deploy (#29): say it as done only if the servers are in Benin.
- Sources: [Agence Ecofin, Nov 17](https://www.agenceecofin.com/actualites-numerique/1711-143501-soigner-plus-vite-sauver-davantage-le-pari-numerique-dans-la-sante-au-benin), [Ecofin Agency (EN)](https://www.ecofinagency.com/news-services/1711-60893-benin-plans-digital-health-systems-over-3-years-to-cut-preventable-deaths). Still to do: a human contact to confirm it (Ministry of Health or SAMU).

**2. The emergency numbers (partial, a call by Raoul still needed).** The ARCEP list of short numbers (June 1, 2026) gives **112 to SAMU-BENIN**, 117 to the Police Républicaine, 118 to the fire brigade, 136 to the Ministry of Health and **166 to the Ministry of the Interior**. The CNSR page says the same: SAMU 112, police 117 "or 166, the national green line". Our call buttons said 166, the police line: they now dial **112**. Who answers the 112 and from where, and whether the July 2025 outages of the 166 and 117 were fixed, is still open.
- Sources: [ARCEP, short numbers, June 2026](https://arcep.bj/wp-content/uploads/2026/06/Num%C3%A9ros-courts-dacc%C3%A8s-aux-services-durgence-ou-dint%C3%A9r%C3%AAt-g%C3%A9n%C3%A9ral-et-aux-services-dassistance.pdf), [CNSR, numéros verts](https://cnsr.bj/contact/numeros-verts).

## Communication rules

- Figures in the video: **sourced or measured only**. Figures marked *[snippet]* in the report are checked against the original before use.
- Promise **minutes saved and a facility warned before arrival**, never "lives saved".
- Never claim to integrate with the 112 or 166 call centres, to receive AML in Benin, or to replace the ministry's platform. Say we work without operator agreements and feed public tools.
- Never claim a competitor fails without having checked it.
- The name "KinGuard" is not unique (other apps use it): always show our logo and tagline with it.
