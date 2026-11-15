# Scope and positioning

## Differentiator (for the judges)

> Others judge messages; we follow scams. One case file links the same phone number, link or payment account seen in your email, your browser and WhatsApp, recognizes the shift from trust to isolation to urgency, and alerts the person you chose before the money leaves.

## What is NOT new (do not present it as such)

| Feature | Already done by |
|---|---|
| Automatic multichannel | Bitdefender Scam Copilot, Norton, McAfee |
| Conversation analysis | Google Messages (since March 2025) |
| Family alerts | Trend Micro ScamCheck, EverSafe, Carefull |
| WhatsApp forwarding bot | Bitdefender Scamio |
| Anti-phishing extension | Guardio, Malwarebytes |

**Our contribution:** correlating one scam across channels + trajectory tracking + trusted-person alerts triggered by the scam's phase.

## In / out

**In:** Gmail (read-only), Chrome extension, WhatsApp (manual forwarding), case engine, trajectory, trusted-person alert, dashboard, EN + FR.

**Out (unless the project owner explicitly decides otherwise):** native Android, iOS, Outlook, Fon audio, weekly summary (mockup only), calls and deepfakes, automatic actions, mobile money API, fine-tuning, real third-party data.

## Open questions (to settle before Nov 18)

1. **Video hero:** parent 60+ / adult child pair (recommended) or SME facing business email compromise (BEC)?
2. **Android:** out (recommended), unless the team has native Android experience.
3. **Demo data:** 100% synthetic + ScamBench, or real scams with written consent?

## Communication rules

- Figures in the video: **sourced or measured only**.
- Never claim a competitor fails without having tested it.
- Do not cite "GMaint-KM" or a "WHO evaluation of 10/11/2026" (could not be found).
- The FBI figure of $17.6B is **not** the total ($20.877B).
- Check that the name "KinGuard" is available (stores, GitHub) before locking it in.

## This week's task (1 h)

Test Bitdefender Mobile Security (trial), then Scamio, Norton Genie and ScamCheck, on 3 scenarios:
1. a phishing link on WhatsApp;
2. a **link-free** scam escalating to "send it to this wallet";
3. the **same scammer** by email, then on WhatsApp.

Document the results for the video and Devpost. If Bitdefender already detects 2 and 3, reframe before coding.
