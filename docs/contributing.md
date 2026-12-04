# Contributing to KinGuard

## Ground rules

1. **Commit daily.** It is the proof that the code was written during the hackathon.
2. **No code from before Nov 1, 2026.** We reuse know-how, not code (e.g. KIFEKOU is excluded).
3. **Declare every new tool** (model, API, library) in the "Tool declaration" section of the [README](../README.md).
4. **No secrets in Git** (API keys, device tokens, keystores, `.env`). Use a git-ignored local `.env` plus a `.env.example`.
5. **No real third-party data** without written consent.
6. **Respect the [scope](scope.md).** Propose out-of-scope ideas to the project owner first.
7. **The reader LLM never gets tools or secrets** (see [architecture](architecture.md)).

## Git workflow

- `main` branch: always demo-ready.
- One branch per task: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.
- Short pull requests, reviewed by at least one person before merging.
- Clear commit messages in English, imperative mood: `feat: add IBAN extraction`.
- End-to-end demo every **Friday** from W3.

## Who works on what

| Role | Member | Main folders |
|---|---|---|
| P1: product, Android app | Victor | `android/` |
| P2: backend | Shalom | `backend/` (API, WhatsApp, alerts), deployment |
| P3: AI, trajectory | Darel | `backend/` (pipeline), `eval/` |
| P4: security + Android support | Raoul | `backend/` (reputation, verdict), `android/` (onboarding, warning screen, payment guard), red team |
| P5: data, evaluation, drills, web, video | Yanis | `eval/`, `web/` (case page), `docs/`, drills content |

Each person's issues: [Victor](https://github.com/lokossayanis/Kinguard/issues?q=is%3Aopen+assignee%3AJean-Victor-vinksmark) · [Darel](https://github.com/lokossayanis/Kinguard/issues?q=is%3Aopen+assignee%3Adarel07) · [Raoul](https://github.com/lokossayanis/Kinguard/issues?q=is%3Aopen+assignee%3ARaoul-07) · [Yanis](https://github.com/lokossayanis/Kinguard/issues?q=is%3Aopen+assignee%3Alokossayanis) · Shalom: issues marked "Owner: Shalom" until the GitHub invitation is accepted.

## Key dates

- **Nov 18:** open questions settled.
- **Dec 18:** feature freeze.
- **Dec 19–20:** video filming (3 min max, in English).
- **Dec 25 before noon:** submission. Official deadline: Dec 26, 5:00 PM Eastern = 23:00 Benin time.
- **The day before filming:** reset demo data, check the app build and the deployed backend.

## Before submitting

- [ ] README with every tool declared
- [ ] Devpost page and video in English
- [ ] Video figures sourced or measured
- [ ] Honest competition table
- [ ] Injection test passed (the model cannot be hijacked)
- [ ] Deployed on Deployxa (bonus prize)
