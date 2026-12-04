# Scope and positioning

## Differentiator (for the judges)

> Others judge messages; we follow scams. One case file links the same phone number, link or payment account seen across WhatsApp, SMS and Telegram, recognizes the shift from trust to isolation to urgency, and alerts the person you chose before the money leaves.

**Tagline:** We follow the scam, not the message, and we stop you at the moment you pay.

**30-second pitch:** Mobile money fraud is reported by 97% of countries in INTERPOL's 2026 Africa assessment. It never arrives as one bad message: a friendly WhatsApp, a story you trust, then pressure, then "send it now". Filters judge messages one by one. KinGuard follows the whole scam across WhatsApp, SMS and Telegram, and when you open your mobile money app while that scam is at its peak, it stops you: "This payment matches case #3. Call Awa first." Awa already knows. We grew up where these scripts are written. We're on the other side.

## What is NOT new (do not present it as such)

| Feature | Already done by |
|---|---|
| Automatic multichannel | Bitdefender Scam Copilot, Norton, McAfee |
| Reading chat notifications on Android | Google (Pixel 6+, 10 countries, none in Africa), Bitdefender, Trend Micro |
| Conversation analysis | Google Messages (since March 2025) |
| Family alerts | Trend Micro Family Circle, Truecaller Family Protection (incl. Kenya), EverSafe, Carefull |
| WhatsApp forwarding bot | Bitdefender Scamio |
| Anti-phishing extension | Guardio, Malwarebytes |
| Scam-awareness games | Google ShieldUp! (India), IPA's IVR game for mobile money users (Uganda) |

**Our contribution:** correlating one scam across channels + stage tracking + trusted-person alerts triggered by the scam's stage + drills fed by the scams the engine actually detects. Evidence: [research report](../reports/Arnaques%20en%20Afrique%20et%20concurrence.md), section "Ce que personne ne fait encore".

## Decisions

| Date | Decision | Why |
|---|---|---|
| Nov 30 | **Primary user:** Android user aged 25–45 using mobile money and WhatsApp, with a trusted person. Older relatives become a secondary mode. | In Africa, working adults lose money most often; older people get more attempts but lose less often (IPA Kenya 2025). |
| Nov 30 | **Android is in scope** (notification listener + SMS). | It is the only way to see the early, harmless-looking messages automatically; the team has shipped native Android before. Ship through Google Play testing tracks: Play Protect blocks sideloaded apps asking for notification or SMS access in Kenya, Nigeria and South Africa. Android 15 hides OTPs from third-party apps. |
| Nov 30 | **Scam drills are in scope, in a light form** (see below). | Practice-based games have measured effects on mobile money fraud; surprise simulated attacks do not. |
| Dec 1 | **Key feature: payment guard.** While a case is at urgency or payment, opening a mobile money app shows a pause screen and alerts the trusted person. Go/no-go Dec 3 after a half-day spike (#45); plan B: community radar. | Nobody steps in at the moment of transfer *because* a suspicious conversation is ongoing. Not covered: USSD payments (say so, give no coverage %). |
| Dec 1 | **Demo uses a fictional wallet app (DemoPay).** | No real brand, no real money. |
| Nov 30 | **Gmail and the Chrome extension are dropped.** Victor builds the Android app; the web part shrinks to a read-only case page for the trusted person. | 18 days of development left; email weighs little in African scams and the target user is on mobile. |
| Dec 1 | **Hero scam for the video: the long task/job scam across SMS → WhatsApp → Telegram**, with the fake "send it back" mobile money scam shown briefly to demonstrate the fast path. (#1) | The long scam is the only one that shows our differentiator, one case file across channels and stages. The fast scam is the most frequent one, so it stays in the video, but short. |
| Dec 1 | **Demo and evaluation data: 100% synthetic** (team-written scenarios, #8) **plus public benchmarks** (Gressel et al., CC BY 4.0). No real third-party messages. (#1) | No consent to collect, no personal data in the repo or the video, and the scenarios can be replayed identically every Friday (#17). |
| Dec 1 | **The name "KinGuard" is kept**, knowing it is not unique (see [Name check](#name-check-3)). Android `applicationId`: `io.github.lokossayanis.kinguard`. (#3) | Decision of the product lead. `com.kinguard.app` is already used on Google Play, so the package name must differ. |
| Dec 1 | **No SMS permission (`READ_SMS`/`RECEIVE_SMS`)**: SMS are read from the SMS app's notifications, like WhatsApp and Telegram. (#35) | Google Play only grants SMS permissions to the default SMS app; the exceptions need a declaration form, Play review and, for anti-phishing, "a track record of significant protection for users" ([policy](https://support.google.com/googleplay/android-developer/answer/10208820)). Notifications give the same text without that risk. |

## Scam drills

Short practice scenarios inside the app ("side quests"), chosen by a drill engine and rewarded with points.

**How drills are chosen**
1. Prevalence: the most common scams in the user's country (fake "send it back" transfer, fake agent asking for a PIN or code, WhatsApp code takeover, task and job scams, fake investment groups).
2. The user's weak spots: types of drills they got wrong before come back more often.
3. What the engine sees: anonymized patterns from real cases (templates and stages, never raw content) become new drills. Detection feeds prevention.

**Rules**
- Drills live **inside the app**, clearly labeled as practice. No surprise fake messages, no fake APK or "trojan" tests, no impersonation of real brands (fictional operators only).
- Written from templates by the team; the LLM is not needed at runtime.
- Points are displayed only in the MVP. Converting them to airtime, data or a subscription is **out of scope** (it needs a partner such as an operator).

**Evidence**
- Randomized trial with 27,162 mobile money users in Uganda: an interactive phone game made trained users **20% less likely to lose money to fraud** 6 to 9 months later; small rewards per level; SMS reminders alone had no effect ([IPA](https://poverty-action.org/study/can-interactive-mobile-phone-games-help-consumers-detect-and-prevent-fraud-uganda), [GASA brief](https://gasa.org/knowledge-base/blog/what-ugandas-ivr-trial-shows-about-practice-based-scam-prevention)). Authors' own evaluation: check the full paper before quoting it in the video.
- Google's ShieldUp! scam inoculation game was tested in a 3,000-person randomized trial in India ([arXiv 2503.12341](https://arxiv.org/abs/2503.12341)).
- Surprise simulated phishing in companies shows little or no benefit: about 2% fewer clicks ([Ho et al., IEEE S&P 2025](https://arxiv.org/abs/2506.19899)), and possible side effects ([Lain et al., IEEE S&P 2022](https://arxiv.org/abs/2112.07498)). This is why drills are announced practice, not traps.

## In / out

**In:** Android app (WhatsApp/Telegram/SMS notifications, warning screen, payment guard, drills), WhatsApp bot (manual forwarding), case engine, trajectory with fast path, trusted-person alert, read-only web case page, scam drills with displayed points, EN + FR.

**Out (unless the project owner explicitly decides otherwise):** Gmail, Chrome extension, iOS, Outlook, Fon audio, weekly summary (mockup only), calls and deepfakes, automatic actions, mobile money API, fine-tuning, real third-party data, converting points to rewards, surprise simulated attacks.

## Open questions

1. ~~**Hero scam for the video**~~: decided Dec 1, see [Decisions](#decisions).
2. ~~**Demo data**~~: decided Dec 1, see [Decisions](#decisions).
3. **Eligibility:** confirm in writing with the organizers that Benin is eligible. *Dec 1: email to projectdextera@gmail.com drafted by Victor; paste the answer in #1 when it arrives.* The official rules allow "any country or territory, except those covered by Devpost's standard exceptions", and no exception list found names Benin ([research notes](../research_notes/Arnaques%20en%20Afrique%20et%20concurrence/genhacks_rules_and_winners.md)).

## Communication rules

- Figures in the video: **sourced or measured only**.
- Never claim a competitor fails without having tested it.
- Do not cite "GMaint-KM" or a "WHO evaluation of 10/11/2026" (could not be found).
- The FBI figure of $17.6B is **not** the total ($20.877B).
- Say "we grew up where these scripts are written, and we're on the other side", not "we know the threat from the inside". Never use the word "gaymen".
- The name "KinGuard" is not unique (see below): never claim we invented the name, and always show our logo and tagline with it so judges do not confuse us with the other KinGuard apps.

## Competitor test (1 h)

Test Bitdefender Mobile Security (trial), then Scamio, Norton Genie, Trend Micro ScamCheck and Truecaller, on 3 scenarios:
1. a phishing link on WhatsApp;
2. a **link-free** scam escalating to "send it to this wallet";
3. the **same scammer** by SMS or email, then on WhatsApp.

Document the results for the video and Devpost. If a competitor already links scenario 3 into one case, reframe before coding.

## Name check (#3)

Checked on Dec 1, 2026. **Decision: keep "KinGuard"** (product lead), with a distinct Android package name.

| Where | Result |
|---|---|
| Google Play | **Taken in our field:** "KinGuard" (`com.kinguard.app`), scam protection for parents and grandparents with a family member in the loop, Hindi/Telugu/English ([listing](https://play.google.com/store/apps/details?id=com.kinguard.app), [repo](https://github.com/mykulkarvt/KinGuard)). |
| Chrome Web Store | "KinGuard – Ad, Popup & Scam blocker" extension, v2.6.1, updated Nov 24, 2026 ([listing](https://chromewebstore.google.com/detail/kinguard-%E2%80%93-ad-popup-scam/dppfcefbkgomfpgifneicnlfjghhhnpp)). |
| App Store | No "KinGuard"; closest is "KinShieldGuard", a paid scam checker for older adults ([listing](https://apps.apple.com/ca/app/kinshieldguard/id6758412583)). |
| GitHub | ~20 repositories named kinguard, including several 2026 anti-scam hackathon projects for older parents (e.g. [PrinceXDev/kinguard](https://github.com/PrinceXDev/kinguard), [pwill0217/kinguard](https://github.com/pwill0217/kinguard), [lashh55/kinguard](https://github.com/lashh55/kinguard) with getkinguard.com), and The Kinguard Project, a Debian-based privacy suite ([kinguardproject.org](https://www.kinguardproject.org/)). |
| Trademarks | No "Kinguard" registration found in web searches; closest is KINEGUARD (OVD Kinegram AG), expired Jan 2021. A WIPO Global Brand Database / USPTO search was not run. |
| Domains | Not checked (no `whois` on the dev machine). getkinguard.com is used by another project. |

Consequences:
- Android `applicationId` = `io.github.lokossayanis.kinguard` (final once uploaded to Play).
- On Devpost and in the video, always pair the name with our tagline and logo.
- Alternatives found free on Dec 1 if the team changes its mind before the video assets are final: **ScamTrail** (no app found, 6 small repos), **Sentikin** (no app, no repo), **Pisteur** (FR, 11 repos).

