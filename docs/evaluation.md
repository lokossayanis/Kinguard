# Evaluation

What we measured, how, and what it does **not** show. Only the figures on this page may appear in the video or on Devpost, with their conditions.

## 1. Fusion and hoax resistance on simulated days

**How.** [`backend/demo/evaluate.py`](../backend/demo/evaluate.py) generates days of emergencies in Cotonou: random scenes over ~110 km², 1 to 6 witnesses each, a hoax sender repeating the same report 1 to 5 times. Every report goes through the **real store and fusion code** (`MemoryStore.record_report`, the same rules as Postgres) with a simulated clock. We know which scene each report belongs to, so we can check where fusion put it.

```bash
cd backend && uv run python -m demo.evaluate      # about 30 s, deterministic (seed 2026)
```

**Assumptions** (constants at the top of the file, change them and rerun):

| | |
|---|---|
| Witnesses per scene | 1 (20 %), 2 (35 %), 3 (30 %), 4 (10 %), 6 (5 %) |
| Later witnesses | exponential delay, mean 90 s, capped at 14 min |
| Position fixes | 70 % GPS 5–30 m, 20 % GPS 30–100 m (urban canyon), 10 % network 100–800 m |
| GPS error | Rayleigh, 68 % of fixes within the reported accuracy (Android's definition of `getAccuracy`) |
| Crash witnesses | 75 % say "road crash", 20 % "injury", 5 % "other" |
| Hoaxes | 20 senders per day, each repeating 1–5 times within 5 min |

**Results** (3 simulated days per row, default fusion: 150 m + the report's accuracy up to 350 m, 15 min window):

| Scenes per day | Multi-witness scenes fused | … GPS fixes only | Split in 2+ incidents | False merges | Lone senders and hoaxes confirmed |
|---|---|---|---|---|---|
| 50 | 80.3 % (98/122) | 100.0 % | 19.7 % | 0.4 % of incidents | **0/88** |
| 200 | 84.8 % (413/487) | 100.0 % | 15.0 % | 0.1 % of incidents | **0/173** |
| 800 | 86.0 % (1652/1921) | 98.2 % | 12.7 % | 1.0 % of incidents | **0/539** |

Radius sensitivity at 200 scenes per day:

| Radius | Multi-witness scenes fused | … GPS fixes only | Split | False merges | Lone senders and hoaxes confirmed |
|---|---|---|---|---|---|
| 100 m | 81.5 % | 98.3 % | 18.3 % | 0.1 % | 0/173 |
| **150 m (default)** | 84.8 % | 100.0 % | 15.0 % | 0.1 % | 0/173 |
| 250 m | 89.7 % | 99.7 % | 9.9 % | 0.3 % | 0/173 |
| 400 m | 93.2 % | 99.4 % | 5.7 % | 0.6 % | 0/173 |

**What it says.**
- **No lone sender and no hoax was ever confirmed**: 0 out of 800 across the runs. A single phone or browser repeating itself stays one witness.
- **When witnesses have GPS, their reports land in one incident** (98–100 %), and two different scenes are rarely merged (≤ 1 % of incidents, at 800 scenes a day).
- **The splits come from network fixes.** A 600 m error puts a witness outside any reasonable radius. Only 35 % of network fixes stayed in their scene's single incident. A split is the safe failure (the dispatcher sees a second grey dot, confirmed by nobody), but it costs a dismissal.
- A wider radius cuts splits and slowly raises merges. We keep 150 m until real phone data says otherwise.

**What it does not show.** The hoaxes simulated are one sender repeating itself. Other attacks by one person (two phones on one account, private windows, a forged address) are played on the real API in [hoax-tests.md](hoax-tests.md): none of the ten confirms an incident, against four before #72. Two phones on two accounts, or two browsers on two internet connections, still count as two witnesses until the dispatcher dismisses a hoax. These are simulations under our assumptions, not field data. They say nothing about how many people would report, how fast, or about time saved for a patient. Real GPS in Cotonou (rain, tin roofs, cheap phones) may be worse than our mix.

## 2. API latency

`POST /reports` through the whole app (validation, rate limits, fusion), memory store, in-process, 300 reports: **median 8.7 ms, p95 11.1 ms** on a developer laptop. Server code only: the network and the hosting add to it.

## 3. Demo scenarios

The three scenes of [demo.md](demo.md) run in the test suite on memory and Postgres: the crash turns red at the second witness, a crash 3 km away stays separate, the nearest ambulance is assigned, the birth from a saved place waits for the dispatcher, the hoax stays grey through three reports.

## 4. Still to measure on real phones

To do with the Android build (#71) and the PWA, before any accuracy figure goes in the video. Protocol: stand at three known points (open street, between buildings, indoors), send 5 reports each from 2 phones and 1 browser, note the reported accuracy and the real distance to the point.

| Place | Phone / browser | Reported accuracy (median) | Real error (median) | Source |
|---|---|---|---|---|
| Open street | | | | |
| Between buildings | | | | |
| Indoors | | | | |

## Reproduce

```bash
cd backend
uv run pytest tests/demo -q                  # the claims above stay true (memory and Postgres)
uv run python -m demo.evaluate               # the tables
uv run python -m demo.evaluate --per-day 200 --radius 150 --radius 300 --days 5
```
