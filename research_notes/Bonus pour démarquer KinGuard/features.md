# Differentiating features KinGuard could add in ~3 days (evidence, effort, demo moment)

Scope note: research done 2026-12-21 with web search + one full-text fetch (Cotonou motorcyclist study). Effort estimates are my own engineering judgement for a 5-student team on the existing stack (FastAPI + PostGIS, Next.js dispatcher, Kotlin Android app, PWA, SMSGate gateway); they are not sourced. Where a statistic came only from a search-engine summary and not from a fetched page, it is marked "(search summary, not fetched)".

## 1. Benin / West Africa context that should drive the choice

### Takeaway
Road crashes in Cotonou are overwhelmingly motorcycle crashes, the people who witness them most are professional motorcycle-taxi drivers who nearly all own a phone, want first-aid training, but mostly do not know basic first-aid techniques. Smartphones are still under half of connections in Sub-Saharan Africa, so SMS/feature-phone paths remain relevant. Location precision and "who is already on scene" are the gaps worth attacking.

### Cited Findings
- Cotonou cross-sectional survey of 430 professional motorcyclists (Glèlè-Ahanhanzo et al., Open Access Emergency Medicine, vol. 13, published Jan 2021, data March–April 2019): 98.33% owned a mobile phone; 73.65% had already witnessed at least one road crash; of those, 32.27% said they gave first aid and 33.23% said they alerted emergency services; 49.53% knew at least one of 3 first-aid techniques evaluated (recovery/lateral safety position 21.60%, haemorrhage/injury management 13.15%, fracture management 32.86%); 62.56% knew at least one emergency number (police or fire); 93.22% were interested in first-aid training. Practices were self-reported (likely overestimated). — [Dovepress, OAEM](https://www.dovepress.com/can-professional-motorcyclists-be-an-asset-in-the-immediate-post-crash-peer-reviewed-fulltext-article-OAEM)
- A recent study reports motorcycle-involved crashes at 83.06% of cases in Benin; a WHO study on 2012 data cited ~1,000 deaths and 4,500 injured per year, with moto-taxi drivers among the most affected (search summary, not fetched; exact source among) — [Sage, Global Health Promotion 2024](https://journals.sagepub.com/doi/10.1177/17579759241279541); [PMC7797346](https://pmc.ncbi.nlm.nih.gov/articles/PMC7797346)
- WHO Global Status Report on Road Safety 2023: 1.19 million road deaths/year globally (−5% since 2010), but the WHO African Region recorded a 17% increase in road deaths between 2010 and 2021. — [WHO GSRRS 2023](https://www.who.int/publications/i/item/9789240086517); [WHO AFRO news](https://afro.who.int/news/road-traffic-deaths-rise-african-region-down-globally-who-report)
- Benin government received a first batch of 144 of 188 new ambulances for SAMU on 17 June 2024. — [gouv.bj](https://www.gouv.bj/article/2662/renforcement-performances-samu-benin-receptionne-premier-ambulances/)
- The French MFA travel page for Benin lists SAMU Cotonou numbers (e.g. +229 95 36 11 04) and a SAMU H24 regulation line; 112 was not shown in the search summary. — [diplomatie.gouv.fr contacts utiles](https://www.diplomatie.gouv.fr/fr/information-par-pays/benin/conseils-aux-voyageurs-contacts-utiles) (search summary, not fetched)
- ARCEP Bénin: 18.2 M mobile subscriptions and 11.7 M mobile-internet subscriptions at 30 Sept 2024 (64.25%); GSMA estimates ~7 M unique mobile-internet users end-2023 = 55.4% of population (corrects multi-SIM). — [ARCEP tableau de bord Internet déc. 2024](https://arcep.bj/wp-content/uploads/2025/04/TB_Internet_31-Décembre-2024.pdf); [GSMA Benin digital economy report](https://gsma.com/about-us/regions/sub-saharan-africa/wp-content/uploads/2024/12/BENIN_DigitalEconomy_Reflow_FR_R_Web.pdf) (search summary, not fetched)
- GSMA (SSA, 2023): smartphones are still less than half of connections; almost two-thirds of mobile-internet subscribers use a 3G smartphone or feature phone; 69% of smartphones used for mobile internet are 3G-only. — [GSMA SOMIC 2023 SSA](https://www.gsma.com/r/wp-content/uploads/2023/10/State-of-Mobile-Internet-Connectivity-2023-Sub-Saharan-Africa.pdf) (search summary, not fetched)
- DataReportal: 2.40 M active social-media user identities in Benin in Jan 2025 (16.4% of population); 2.50 M in Oct 2025. No WhatsApp-specific figure found. — [DataReportal Digital 2025 Benin](https://datareportal.com/reports/digital-2025-benin); [Digital 2026 Benin](https://datareportal.com/reports/digital-2026-benin)

### Inferences
- The "nobody else does this" angle for Benin is not another reporting channel; it is turning the zemidjan who is already at the scene into a guided, alerted first responder, and making location good enough that fusion does not split scenes.
- Social-media reach (16% of population) is much lower than the "WhatsApp is everywhere" assumption; SMS (already built) reaches more people than a WhatsApp bot would. This weakens the WhatsApp candidate.

### Gaps
- I could not confirm from an official Beninese source that 112 is the operational SAMU number; the French MFA page lists other numbers. The team should verify before claiming "112" on stage.
- No Cotonou SAMU response-time data found.
- No Benin-specific WhatsApp penetration figure found (DataReportal page not fetched to the platform level).

## 2. Candidate features: evidence, prior art, effort, risk, demo moment (ranked)

### Takeaway
The strongest evidence-backed, buildable, Benin-specific differentiator is a "nearby trained responder" alert aimed at moto-taxi drivers (local LFR model, cost-effective per peer-reviewed data, plus GoodSAM/PulsePoint-style smartphone activation with meta-analytic support). Second is an accuracy-aware location fix that directly attacks KinGuard's own measured failure mode. Automatic crash detection, Fon voice/IVR, USSD with a real short code, and Bluetooth mesh are poor fits for 3 days.

### Cited Findings

**Bystander / lay-responder dispatch (GoodSAM, PulsePoint, Sweden SMS-lifesaver, LFR International)**
- Meta-analysis (Scquizzato et al., Eur J Emerg Med 2022; 10 studies, 23,351 OHCA patients): activating citizen first responders by phone associated with higher survival to discharge/30 days (OR 1.45), more ROSC and more bystander CPR (65% vs 53%); neurologically intact survival not significantly different (3 studies). Evidence is mostly observational. — [PubMed 36449309](https://pubmed.ncbi.nlm.nih.gov/36449309/) (search summary; PMID-to-paper mapping not verified by fetch)
- Counter-evidence: SAMBA RCT (JAMA Cardiology 2023) found no significant increase in volunteer AED use when volunteers were sent to fetch AEDs; a 2023 EHJ-ACC study found 30-day survival not significantly higher when volunteers arrived before EMS. — [boris.unibe.ch 167401](https://boris.unibe.ch/167401); [Nature Sci Rep 2023 review](https://www.nature.com/articles/s41598-023-35735-y.pdf) (search summary, not fetched)
- Relevance caveat: this evidence is for cardiac arrest, not road trauma.
- Lay First Responder programme (Delaney et al., Injury vol. 55, 2024): 1,291 existing motorcycle-taxi drivers trained across 3 sub-Saharan pilot sites (West, Central, East Africa); cost per DALY averted USD 51.65 ("highly cost-effective" per WHO-CHOICE); first-aid kit materials USD 6.54/participant; 75% still voluntarily involved 3 years later. — [Oxford ORA record](https://ora.ox.ac.uk/objects/uuid:d64a4b15-cc6e-4f5e-83e9-7c8069818bea); [AMiner](https://aminer.org/pub/65fbb5f813fb2c6cf69e1605/leveraging-transportation-providers-to-deploy-lay-first-responder-lfr-programs-in-three) (search summary, not fetched)
- Cameroon preprint: prehospital care associated with lower ED mortality (OR 0.14) after adjustment — not peer reviewed. — [medRxiv 2024.01.16.24301355](https://medrxiv.org/content/10.1101/2024.01.16.24301355v1.full)
- Cameroon "Data-Driven Lay First Responder Program" registered trial NCT07581327 — [ClinicalTrials.gov protocol PDF](https://cdn.clinicaltrials.gov/large-docs/27/NCT07581327/Prot_SAP_000.pdf)
- Cotonou motorcyclists: 98% phone ownership, 74% have witnessed a crash, 93% want training (see section 1). — [Dovepress](https://www.dovepress.com/can-professional-motorcyclists-be-an-asset-in-the-immediate-post-crash-peer-reviewed-fulltext-article-OAEM)

**Location accuracy (landmark / pin-drag / accuracy-aware fusion)**
- EENA AML report card 2023: where handset-derived AML location was received, 81–94% of fixes had an accuracy estimate ≤100 m, 69–85% ≤50 m, 36–79% ≤30 m (ranges across countries); AML received for 30–97% of mobile emergency communications. EU rules require smartphones sold since March 2022 to support handset-derived location for emergency calls. — [EENA AML Report Card 2023 presentation](https://eena.org/wp-content/uploads/AML-Report-Card-2023-Update-Presentation.pdf); [EENA AML](https://eena.org/advanced-mobile-location/) (search summary, not fetched)
- EENA draft recommendation proposed 50 m horizontal accuracy for 80% of mobile emergency communications (final v1.0 Sept 2023 threshold not confirmed). — [CEPT/EENA recommendation](https://cept.org/documents/nan3/79818/nan3-2023-09-009_eena-recommendation-on-location-criteria-v1_0)

**Ambulance-hailing / live ETA tracking (Flare / Rescue.co, Kenya)**
- Rescue.co case study (authors are company staff, so not independent): average response time cut from >160 min to 13 min urban, <30 min rural; dispatcher sends closest appropriate ambulance regardless of provider affiliation. — [PMC12418930](https://pmc.ncbi.nlm.nih.gov/articles/PMC12418930/)
- Company/press figures vary: 162 → 21 min network-wide (−87%), 15 min Nairobi average, 69 min after first year. Treat as marketing. — [MIT Solve](https://solve.mit.edu/solutions/10155); [MIT Alumni](https://alum.mit.edu/node/106471)

**Facility pre-alert acknowledgment / readiness**
- Ottawa level-1 centre (2023, 40 months): prehospital trauma-team activation shortened time to emergency procedure, CT and transfusion and ED length of stay; no significant change in 24 h mortality. — [CJEM 2023, Springer](https://link.springer.com/article/10.1007/s43678-023-00604-0)
- Trondheim (2012): pre-notification itself had no effect on time to chest X-ray (P=0.474) or length of stay; benefit came from early team activation. Helsinki: 61% of 700 pre-notified patients triggered trauma-team activation. — [PMC3430097](https://pmc.ncbi.nlm.nih.gov/articles/PMC3430097); [PMC2612016](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2612016/)

**Bystander guidance / first-aid cards**
- Lay CPR-app evidence is mixed: Metelmann et al. 2021 simulation RCT described app benefit as "ambivalent"; Kalz et al. JMIR 2014 found many CPR apps fail minimal medical content criteria. — [PMC8173850](https://pmc.ncbi.nlm.nih.gov/articles/PMC8173850); [JMIR 2014](https://www.jmir.org/2014/3/e89)
- IFRC Global Disaster Preparedness Center comparative review of first-aid apps (2016) includes the British Red Cross app. — [GDPC review PDF](https://preparecenter.org/sites/default/files/gdpc_first_aid_app_review_d5_final_trilateral.pdf)
- No independent outcome evaluation of the Red Cross First Aid app found.

**Automatic crash detection (Pixel, Apple)**
- Google says Pixel Car Crash Detection targets severe crashes; its support page warns high-impact activities can trigger it. — [Google Store](https://store.google.com/us/magazine/car-crash-detection?hl=en-US); [Pixel help](https://support.google.com/pixelphone/answer/7055029)
- Apple false positives: Summit County CO dispatch took 71 automated crash notifications in one weekend, none real (later 185 in a week reported); Cook County MN ~700 false calls in 2022; Charleston County 205 of 478 automatic crash notifications unfounded (~43%). — [MacRumors Jan 2023](https://www.macrumors.com/2023/01/14/apple-feedback-on-false-911-calls/); [ABC News 4](https://abcnews4.com/news/local/story/apple-911-calls-save-lives-but-can-also-slow-down-first-responders-wciv-abc-news-4-tri-county-charleston-county-berkeley-county-dorchester-county-911-emergency-response-dispatch-smartphone-automatic-notification)

**WhatsApp reporting**
- Health-ministry WhatsApp bots in Africa were mostly COVID information/registration tools (Malawi ~10,000 users May 2020–May 2023; Niger with UNICEF/Facebook); Benin set up an interactive WhatsApp system during COVID. No African emergency-reporting WhatsApp channel found. — [JMIR 2026 e80960](https://www.jmir.org/2026/1/e80960); [UNICEF Niger](https://www.unicef.org/niger/press-releases/niger-launches-chatbot-whatsapp-answer-covid-19-queries); [WHO Benin feature](https://www.who.int/news-room/feature-stories/detail/benin-goes-on-digital-offensive-against-covid-19)

**Blackspot heatmap / open data**
- WHO AFRO 17% rise in road deaths 2010–2021 and motorcycles dominating Benin crashes (above) give a public-health reason for crash-location data; the WHO GSRRS data are downloadable. — [WHO GSRRS 2023 page](https://www.who.int/teams/social-determinants-of-health/safety-and-mobility/global-status-report-on-road-safety-2023)

### Inferences — ranked shortlist (effort = my estimate)

| # | Feature | Who already does it | Evidence strength | Effort (layer) | Risk / ethics | Demo moment |
|---|---|---|---|---|---|---|
| 1 | **"Zem responder" alert**: registered, trained moto-taxi drivers (or any volunteer with first-aid cert) get an SMS/app push when an incident within ~1 km is created/confirmed; reply `OUI`/`NON`; dispatcher map shows responder en route. Fire on 1st report for life-threat types, else on confirmation (keeps hoax rule). | GoodSAM, PulsePoint (cardiac, HICs); LFR International trains moto drivers but I found no app-based dispatch of them | Good: meta-analysis for phone activation (cardiac); peer-reviewed LFR cost-effectiveness with moto drivers; Cotonou survey shows 98% phones, 93% want training | 10–14 h: PostGIS `responders` table + last location (app) or home zone (SMS), nearest-N query, SMSGate send, reply parser, map layer | Responder safety (traffic), liability, verifying training, location privacy of responders; alerts to a hoax scene. Mitigate: opt-in, only verified-trained, "do not move victim" guidance, no victim identity in SMS | A feature phone on the table buzzes "KG ALERTE: accident moto 250 m, Carrefour X. Répondez OUI", presenter replies, a green dot moves on the dispatcher map |
| 2 | **Accuracy-aware location**: when fix accuracy >50–100 m, prompt "confirm on map" pin-drag or pick a landmark (market, carrefour, église) from a short OSM list; fusion uses the accuracy circle (merge if circles overlap + same type + time window) instead of a fixed radius | AML/ELS (handset GNSS to PSAP, Europe); what3words used by UK services (not verified here) | Medium-direct: EENA shows handset GNSS ≤50 m in 69–85% of cases, i.e. network-only fixes are the outlier; KinGuard's own eval shows 100–800 m fixes split scenes | 8–12 h: Android/PWA pin-drag sheet, `accuracy_m` already captured presumably; backend fusion change + re-run own evaluation | Low ethics risk; risk of over-merging two real nearby crashes; measure with existing eval harness | Replay the eval day: before = 2 incidents for one scene, after = 1; show the number on a slide |
| 3 | **Guidance-while-waiting cards** (offline, French + recorded Fon audio): after sending, show 3–4 cards tied to the type: don't remove helmet, stop the bleed (direct pressure), recovery position, secure the scene; SMS reporters get a 1-SMS reply version | Red Cross First Aid app; GoodSAM/PulsePoint CPR prompts | Mixed for apps generically; but strong need locally: only 21.6% know recovery position, 13.2% haemorrhage management in Cotonou survey | 6–10 h: static content + audio files in Android/PWA, SMS template; content must be checked against a first-aid guideline (Red Cross/IFRC) | Medical liability: content must be from a recognised guideline, not invented; Fon audio needs a native speaker | After pressing "Envoyer", phone switches to a big card "Appuyez fort sur la plaie" with Fon audio playing |
| 4 | **Live ETA link for relative and facility** (extend existing 72 h signed link): simulated ambulance position + OSRM route ETA, auto-refresh | Flare / Rescue.co (Kenya), Uber-style | Weak-to-medium: company-authored case study (160 → 13 min) is about dispatch, not ETA sharing; no evidence ETA links improve outcomes | 6–10 h: OSRM route call (public demo server is fine for demo, not production), front page on existing link | Location exposure of crews; relative may rush to scene; keep coarse | Relative's phone shows "Ambulance à 6 min" moving on map |
| 5 | **Facility "ready" acknowledgment** on the pre-alert sheet (button: reçu / équipe prête / pas de place → redirect) shown back on dispatcher map | Pulsara (US, not verified here) | Medium: earlier activation shortens time to CT/transfusion (Ottawa 2023); mortality effect inconsistent | 3–5 h: one endpoint + status chip | Low | Dispatcher map turns hospital icon green "équipe prête" seconds after facility clicks |
| 6 | **Blackspot heatmap + open-data export** (GeoJSON/CSV, aggregated by hex cell, no personal data) for city/road-safety NGOs | iRAP, WHO data portal (not verified here) | Context only (WHO AFRO +17%); no evidence a crowd-reported map changed policy | 5–8 h: PostGIS hexbin + map layer + download endpoint | Re-identification if cells too small: aggregate, min count k≥5, drop timestamps to day | Toggle heatmap over Cotonou, show the hotspot carrefour |
| 7 | **USSD menu** (`*xxx#` → type → zone) | Common in African fintech; no Benin emergency USSD found | GSMA: feature/3G phones dominate SSA | 10–16 h with an aggregator sandbox; real short code needs operator agreement — not feasible live | Can't go live in 3 days; demo is a simulator only | Weak: simulator screen |
| 8 | **WhatsApp reporting** (location pin + photo) | COVID bots (Malawi, Niger, Benin) — info, not emergencies | Weak for Benin: 16% social-media reach; no WhatsApp figure | 8–12 h (Cloud API test number) | Data goes through Meta; test number limits; business verification | Send a location pin in WhatsApp, incident appears |
| 9 | **Automatic crash detection** (accelerometer) | Pixel, Apple, Samsung | Negative signal: 43% unfounded in Charleston; ski false positives | 16–24 h, unreliable to demo | Hoax-like false alarms; but KinGuard's 2-witness rule would contain them (it could count as a "witness" that never confirms alone) | Shaking a phone — judges have seen it |
| 10 | **Fon voice / IVR reporting** | None found for emergencies in Benin | Strong need (literacy), no evidence base found | Real ASR for Fon not feasible in 3 days; recorded-prompt IVR needs telephony provider | Misrecognition in an emergency | — |
| 11 | **Bluetooth mesh relay** | Bridgefy etc. (not verified here) | None found | 20 h+, Android BLE background limits | Unreliable | — |
| 12 | **Hospital bed/capacity board** | Various HIS | None found for Benin | 6–8 h, but needs data entry by hospitals that won't exist in demo | Stale data misleads dispatch | — |

### Gaps
- PulsePoint/GoodSAM-specific papers (e.g. Ringh NEJM 2015) were not fetched; the meta-analysis numbers come from a search summary.
- No evidence found on whether ETA-sharing links to relatives improve outcomes or satisfaction.
- No evaluation of the Red Cross First Aid app's real-world impact found.
- whether an SMS aggregator offers USSD in Benin (e.g. Africa's Talking country coverage) not checked.
- what3words / Plus Codes accuracy-in-emergencies studies not searched (budget).

## 3. Top 3 recommendation

### Takeaway
Build (1) the zem/volunteer responder alert, (2) accuracy-aware location with pin-drag/landmark and fusion using the accuracy circle, (3) guidance cards with Fon audio; add (5) facility "ready" acknowledgment if time remains (3–5 h, cheap and visible).

### Cited Findings
- Responder alert rests on: citizen-responder activation meta-analysis (OR 1.45 survival, cardiac) — [PubMed 36449309](https://pubmed.ncbi.nlm.nih.gov/36449309/); moto-driver LFR cost-effectiveness USD 51.65/DALY — [Oxford ORA](https://ora.ox.ac.uk/objects/uuid:d64a4b15-cc6e-4f5e-83e9-7c8069818bea); Cotonou motorcyclist survey (98% phones, 74% witnessed a crash, 93% want training) — [Dovepress](https://www.dovepress.com/can-professional-motorcyclists-be-an-asset-in-the-immediate-post-crash-peer-reviewed-fulltext-article-OAEM)
- Location fix rests on: EENA AML stats (handset fixes ≤50 m in 69–85%) — [EENA](https://eena.org/wp-content/uploads/AML-Report-Card-2023-Update-Presentation.pdf); plus KinGuard's own evaluation (internal).
- Guidance cards rest on: local first-aid knowledge gaps (recovery position 21.6%, haemorrhage 13.15%) — [Dovepress](https://www.dovepress.com/can-professional-motorcyclists-be-an-asset-in-the-immediate-post-crash-peer-reviewed-fulltext-article-OAEM); app evidence mixed — [PMC8173850](https://pmc.ncbi.nlm.nih.gov/articles/PMC8173850)

### Inferences
- Together these tell one story for the judges: "the zem who sees the crash reports it, the zem nearby is alerted and guided, the location is exact enough to merge their reports, the hospital says it's ready". Each reuses existing pieces (SMSGate, PostGIS fusion, signed links), so ~25–35 h total across 5 people is realistic.
- The responder alert fits KinGuard's "no LLM decides" and hoax rule: trigger on confirmation (2nd independent witness) by default, optionally on 1st report for the most severe type.
- Pitch honestly: the survival evidence is for cardiac arrest in high-income settings; for road trauma in Africa the evidence is cost-effectiveness and observational (LFR), not RCT.

### Gaps
- No study evaluates app-based alerting of moto-taxi LFRs specifically — that is the novelty claim, and also an untested one.
- 112 as Benin SAMU number unverified (see section 1).
