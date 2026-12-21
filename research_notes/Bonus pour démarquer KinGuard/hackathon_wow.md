# What wins health / emergency hackathons on Devpost (2024–2026), and the "wow" moments judges reward: implications for KinGuard

Research date: 2026-12-21. About 20 tool calls. Several primary pages could not be fetched: genhacks.devpost.com, the JetBrains judging post, and a Devpost project page all returned HTTP 403. Those gaps are flagged below.

## Q1. Which emergency/health/disaster projects won major hackathons in 2024–2026, and what did their demo show in the first 30 s?

### Takeaway
Health and safety projects win often at the top level: TreeHacks 2026 grand prize, Google Solution Challenge 2024 (all three winners plus People's Choice). The public write-ups describe them by **one named user, one concrete problem and one mechanism**. None of the write-ups quotes measured results. I could not get frame-by-frame descriptions of their first 30 seconds from any source.

### Cited Findings
- TreeHacks 2026 (Stanford), grand prize: **Shepherd**, a "motorized smart cane for the visually impaired" that "can detect obstacles and steer its user using computer vision." Projects were scored on creativity, technological complexity and social impact. 14 prize categories. — [Stanford Daily, 2026-02-15](https://stanforddaily.com/2026/02/15/12th-annual-treehacks/)
- TreeHacks 2025, overall grand prize ($11,000): **Hawkwatch**, an intelligent video-surveillance project (safety-adjacent, not health). — [Stanford Daily, 2025-02-18](https://stanforddaily.com/2025/02/18/treehacks-awards-200000-in-prizes-to-students-from-around-the-world/)
- TreeHacks 2025 Healthcare track prompt was the "Terra Super Soldier Program", a performance-enhancement theme. I found no named 2025 healthcare winner. — [TreeHacks 2025 prize list (Google Doc)](https://docs.google.com/document/d/e/2PACX-1vQUJ48neTjBmwn6jNt2GsRiY3Ylp-3SAucrJfod1AijcWgAisK-8kVjwkafcml2tC4aBfGkFNKiBktp/pub)
- Google Solution Challenge 2024 winners, all health or safety:
  - **ATTI** (South Korea): voice assistant for people with mild dementia.
  - **Spoon Share** (India): map of free food locations, with listings verified by organizations and volunteers.
  - **Alpha-Eye** (Nigeria): AI app for early detection of eye disease in Sub-Saharan Africa.
  - **Saheli** (India, People's Choice): women's safety app with SOS alerts, safe navigation and offline access.
  - The official blog reports **no measured results or user tests** for any of the four.
  - Source: [Google blog, 2024-07-01](https://blog.google/technology/developers/meet-the-students-that-are-changing-the-world-through-technology/)
- An African team (Alpha-Eye, Nigeria) won a global top-3 slot with a problem framed regionally ("preventable vision impairment ... in Sub-Saharan Africa"). — [Google blog](https://blog.google/technology/developers/meet-the-students-that-are-changing-the-world-through-technology/)
- Other emergency/disaster winners found via search. I could not confirm the year or demo content for any of them:
  - **Sentinel**: voice AI for emergency calls that keeps working when networks fail. Described as the global winner of an ElevenLabs Worldwide Hackathon. — [transcript page](https://gotranscript.com/public/sentinel-the-hackathon-built-lifeline-for-disasters)
  - **SafeLink**: offline phone-to-phone help relay over BLE and Wi-Fi Direct. Listed as 2nd of 59 teams at the BeSmart Hackathon. — [Devpost](https://devpost.com/software/safelink-eplbcd) (page returned 403; seen only via a search snippet)
  - **Offline Movement**: peer-to-peer mesh for disasters, Grand Prize at the Global Developer Challenge. — [Devpost](https://global-dev-challenge.devpost.com/)
  - **FloodReadyAI**: 3rd place, DevFest Central Florida 2025. You enter an address and get a flood-risk breakdown and nearby evacuation centers. — [DevFest Florida](https://devfestflorida.netlify.app/devfest-gemjam-hackathon-winners)
- Recurring theme in emergency winners: **works when the network fails / offline / SMS**. It appears in Sentinel, SafeLink, Offline Movement and Saheli ("offline access"), per the sources above.

### Inferences
- Judges in this space reward resilience to low connectivity, and KinGuard's `KG <type> <plus code>` SMS path is exactly that. **It should be the first thing shown, not a footnote.**
- Winners are framed as "who + what breaks + mechanism" (e.g., "smart cane that steers the visually impaired"). KinGuard's equivalent could be "two strangers text one road crash; the dispatcher sees one confirmed incident."
- Winners got by without metrics, so KinGuard's measured numbers (evaluation on simulated days, PR #78) would be a differentiator rather than table stakes.

### Gaps
- None of the winner sources describe what the video showed in its first 30 s. That needs manual viewing of the YouTube videos on each Devpost page. Devpost blocked automated fetch (403).
- I found no verified 2024–2026 Devpost winner that does multi-witness fusion or dispatch for EMS. This looks like an open niche, but that is unverified.
- No named winners found for HackMIT or Hack the North 2024–2026 health tracks within the call budget.

## Q2. What do the judging rubrics of Devpost online hackathons weigh, and what makes a video stand out?

### Takeaway
Typical Devpost rubrics score 3–4 equally weighted axes on a 1–5 scale:
- impact
- idea quality / originality
- technical implementation
- design / UX

Judges spend about 5 minutes per project and are only required to watch about 3 minutes of video. The score is mostly set by the opening and by whether a working product is visible fast. **I could not retrieve the GenHacks 2026 rubric itself.**

### Cited Findings
- Rubric used by a large Devpost-hosted online hackathon (Bolt.new): Potential Impact, Quality of the Idea, Technological Implementation, Design & UX. — [Bolt blog](https://bolt.new/blog/hackathon-prizes-global-glory-regional-highlights)
- Okta's Devpost hackathon used three equally weighted criteria (creativity/originality, implementation, potential impact) and noted the criteria "may not apply to every Prize". — [Okta dev forum](https://devforum.okta.com/t/what-are-the-judging-criteria-for-the-hackathon/15842)
- Devpost criteria are commonly scored 1–5 per criterion. — [hackathon judging doc (Google Doc)](https://docs.google.com/document/d/1kob1aZ6VLQ0li-66onzF09WxdI9sjHPI-zHznm353tk/export?format=pdf)
- MLH judging plan: overall judging narrows the top teams first, then category fit is checked. Stack ranking normalizes for lenient versus strict judges. — [MLH guide, judging plan](https://guide.mlh.io/general-information/judging-and-submissions/judging-plan)
- Judges watch only 3 minutes, so "hook them fast": the hook goes in the first 15–20 s, proof within 60–90 s, then show the app working on the target device. "Proof first, polish second." Don't reduce the pitch to a feature list. — [RevenueCat (Shipaton on Devpost), 2025-09-05](https://www.revenuecat.com/blog/engineering/how-to-win-shipaton-part-4-pitching-your-app)
- Suggested Devpost description structure from the same source:
  - Logline: "For [who], [App] helps [job] by [distinct approach], so they can [outcome]."
  - Paragraph 1: problem, and why existing options fall short.
  - Paragraph 2: how it works and why it is different.
  - Paragraph 3: evidence (test results, feedback).
  - Source: [RevenueCat](https://www.revenuecat.com/blog/engineering/how-to-win-shipaton-part-4-pitching-your-app)
- A judge's year of notes (2026):
  - "The teams that scored well opened with a plain declarative: this is a tool that does X for Y."
  - "Rehearse the opening thirty seconds ... That is where the score is set."
  - "One complete path through the product beats four half-built paths."
  - Elaborate UI "past a point ... makes me wonder where the backend time went."
  - Teams that "say nothing breaks lose credibility instantly."
  - Name the user specifically, and be clear about what was built during the event.
  - Source: [Kurbaitaev, DEV, 2026](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)
- "One clear 'this is possible now' moment is much stronger than a tour of every feature." This is from a search snippet only; the page returned 403. — [JetBrains AI blog, June 2026](https://blog.jetbrains.com/ai/2026/06/how-to-win-a-hackathon-notes-from-the-judging-table/)
- On video format:
  - "Judges are looking for impressive working demos ... not professional video editing" and "Production quality does not affect your judging score."
  - Suggested structure: about 30 s overview, then 1–2 min on 3–5 features, 2–3 min total.
  - Show "actual functionality, not just slides."
  - Source: [AI Tinkerers video production guide](https://aitinkerers.org/docs/public/video_production_guide.md?markdown=1)
- Judges often have about 5 minutes per project, so front-load key information, keep Devpost's template headings, and address each published criterion directly. — [Biggin, DEV, edited 2023](https://dev.to/jacklynbiggin/how-to-make-your-devpost-submissions-not-suck-37i0)
- Pitch timing guide: hook of 15–20 s, then the solution in 30–40 s. Benefits over features. Limit on-screen text. — [dabit3 gist](https://gist.github.com/dabit3/caef5eee4753dd7d23767bc31e70da28)

### Inferences (proposed 3:00 structure for KinGuard)
1. **0:00–0:15, the declarative opening.** "KinGuard turns several witnesses' reports of one emergency into one confirmed incident on a dispatcher's map, even by plain SMS." Use a phone on camera, not a slide.
2. **0:15–0:35, the concrete Cotonou moment.** A road crash seen by two strangers, each with a different channel (PWA and SMS). Keep it to one or two recognizable beats, no statistics wall.
3. **0:35–1:30, one complete path, live and unedited.**
   - Witness 1 reports, and the map shows "pending".
   - The SMS `KG ...` from witness 2 arrives, and the map flips to "confirmed".
   - The nearest simulated ambulance is assigned.
   - The facility pre-alert link opens.
   - The relative's phone receives the SMS.
4. **1:30–1:55, the hoax beat** (see Q3): the same person sends 3 times and the incident never confirms.
5. **1:55–2:25, the evidence.** Numbers from the simulated-day evaluation, labelled "simulated", plus a quick architecture card. This beat also hosts the Deployxa shot (see Q4).
6. **2:25–3:00, honest limits and next steps.** Real ambulance integration is not done, the payer hypothesis is unverified, and the next step is a pilot. Close on the one sentence judges should repeat.
- Map that to the rubric: Impact (Cotonou, no operator deal needed), Originality (multi-witness confirmation, no LLM), Technical (fusion plus signed links plus SMS gateway plus Android), Design (dispatcher map).
- Do not spend time on framework choices (per Kurbaitaev). One architecture card is enough.

### Gaps
- **The GenHacks 2026 rubric, its weights and the exact video length limit could not be read** (genhacks.devpost.com returned 403, and no web index results). The team must read the "Judging" / "Rules" tab manually and map each criterion to a video timestamp and a Devpost heading.
- No official Devpost-authored "how to make a demo video" post was found in 2024–2026 results. Guidance above is from judges, sponsors and organizers.

## Q3. Which "shock" moments are effective and honest, and what backfires?

### Takeaway
The evidence favors a single live, visibly working "this is possible now" moment on a real device, plus an honest statement of limits. Overclaiming ("nothing breaks") is explicitly reported to cost credibility. I found **no source** that specifically measures the effect of "saves lives" phrasing; treat that part as inference.

### Cited Findings
- A live working demo beats an ambitious project shown as slides "almost every time". The only slide wanted is "one screenshot of the thing running". — [Kurbaitaev 2026](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)
- Prepare "an honest answer to what breaks first". Claiming nothing breaks loses credibility instantly. — [Kurbaitaev 2026](https://dev.to/kurbaitaev/what-judges-actually-score-notes-from-a-year-of-hackathon-judging-3p4l)
- The video "must show the app working on the target device". Use over-the-shoulder or screen captures, and show numbers if you have them. — [RevenueCat 2025](https://www.revenuecat.com/blog/engineering/how-to-win-shipaton-part-4-pitching-your-app)
- One "this is possible now" moment beats a feature tour (search snippet; page 403). — [JetBrains 2026](https://blog.jetbrains.com/ai/2026/06/how-to-win-a-hackathon-notes-from-the-judging-table/)
- Judges look for working demos, not cinematography. — [AI Tinkerers](https://aitinkerers.org/docs/public/video_production_guide.md?markdown=1)
- Offline / network-failure resilience recurs as the hook in emergency winners: Sentinel ("keeps working when networks fail"), SafeLink ("no towers, data, or Wi-Fi"). — [Sentinel transcript](https://gotranscript.com/public/sentinel-the-hackathon-built-lifeline-for-disasters); [SafeLink Devpost snippet](https://devpost.com/software/safelink-eplbcd)

### Inferences (honest wow candidates for KinGuard, ranked)
1. **Split screen, one continuous take with an on-screen clock:** a cheap Android phone sends the `KG` SMS, the gateway relays it, and the dispatcher map flips from pending to confirmed. Showing elapsed seconds on screen makes it measured, not claimed. It covers the offline/SMS theme and multi-witness fusion in one shot.
2. **The hoax refusal:** one phone spams 3 reports and the map stays "unconfirmed (1 independent source)". A second, different phone confirms it immediately. This shows the core differentiator in a few seconds, and few emergency projects show what their system *refuses* to do.
3. **Relative's phone buzzing on camera** with the signed link, and the facility page opening with the 72 h expiry visible. A human beat that is still real software.
4. **Simulated-day evaluation numbers** shown as a small labelled chart, with "simulated" written on it.
- Things to avoid:
  - "Saves X lives" or unsourced mortality statistics. Use a sourced Benin/WHO context number only if you have the citation on the Devpost page.
  - Implying real ambulances or real hospital partnerships. Say "simulated ambulances" on screen.
  - Faked or edited-together "live" moments. Keep one uncut take for the key beat.
  - Feature tours, slide decks, a long framework explanation.

### Gaps
- No source measures judges' reaction to "saves lives" phrasing or emotional openings in health hackathons specifically. That is inference from the credibility findings above.
- Whether GenHacks judges actually watch the full 3 minutes is unknown.

## Q4. How did past "Best Use of <sponsor>" winners showcase the sponsor tool?

### Takeaway
Sponsor prizes are judged mainly on depth and necessity of integration, and judges need it **explicitly stated and easy to find**. Say which product, why, and what it does in the project. I found no public Deployxa-specific rubric or past "Best Use of Deployxa" winner.

### Cited Findings
- For sponsor categories (example: Best Use of Google Cloud), state which products you used, why, and what each does in the project, and make it easy to find, since judges won't search. — [Biggin, DEV](https://dev.to/jacklynbiggin/how-to-make-your-devpost-submissions-not-suck-37i0)
- Justify why the sponsor tech is "necessary infrastructure for your project". — [dabit3 gist](https://gist.github.com/dabit3/caef5eee4753dd7d23767bc31e70da28)
- MLH "Best Use of" challenges are defined by using the sponsor's API or SDK in the project. Category fit is checked after overall judging narrows the field. — [MLH project challenges](https://guide.mlh.io/general-information/event-logistics/project-challenges); [MLH judging plan](https://guide.mlh.io/general-information/judging-and-submissions/judging-plan)
- Deployxa, per a directory listing (not independently verified):
  - Deploys from Git push, CLI (`@deployxa/cli`), API or an AI agent via an MCP server.
  - Auto-detects runtime and build commands.
  - Supports rollback, logs, env vars and custom domains.
  - Free tier: 3 projects, 512 MB RAM.
  - Source: [EveryDev listing](https://www.everydev.ai/tools/deployxa); [llms.txt](https://www.everydev.ai/tools/deployxa/llms.txt)
- GenHacks organizers' email: "Best Use" prizes are selected in the "Sponsor / Special Prizes" dropdown under "Additional Info", alongside the track. This comes from the user-provided pasted email, not from a web source.

### Inferences
- In the video, spend about 10–15 s on a Deployxa shot:
  - A `git push` or `deployxa deploy`, then the live URL the judge can open.
  - Show Deployxa logs or a rollback if that is real.
  - Say in one sentence why it mattered, e.g., "the 5-person team redeploys the backend in N seconds from Benin with no DevOps." Only state N if measured.
- On the Devpost page, add a dedicated **"How we used Deployxa"** heading listing:
  - which services run on it (API? dispatcher web? SMS webhook?)
  - which Deployxa features were used (CLI, env vars, logs, domains, MCP)
  - a link to the live deployment
- Do not claim Deployxa features you didn't use. Check the repo's actual deploy config before writing.
- Select both the Healthcare & Environmental track and "Best Use of Deployxa" in the dropdown, per the organizers' email.

### Gaps
- No past "Best Use of Deployxa" winners or Deployxa judging criteria found. The listing is third-party and unverified.
- Whether KinGuard is actually deployed on Deployxa (versus another host) was not checked here. The team must confirm before claiming it.
