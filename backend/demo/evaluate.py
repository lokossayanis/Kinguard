"""Evaluation of incident fusion and hoax resistance (#78), on simulated days in Cotonou.

    cd backend
    uv run python -m demo.evaluate                 # the default study, prints Markdown
    uv run python -m demo.evaluate --days 5 --per-day 400 --seed 7

What it measures, and what it does not:
- Reports go through the **real store and fusion code** (``MemoryStore.record_report``,
  the same rules as Postgres) with a simulated clock. Nothing here is a field result.
- The ground truth is known because we generate it: each report belongs to a scene.
  A scene is "fused" when all its reports land in one incident that holds no other
  scene. A "false merge" is an incident holding reports from two different scenes.
- GPS error follows the accuracy the phone reports (68 % of fixes within it, as
  Android documents ``getAccuracy``), mixed with urban-canyon fixes and network fixes.
- API latency is measured in-process (no network): server code only.
The assumptions are module constants below, so a reader can change them and rerun.
"""

from __future__ import annotations

import argparse
import logging
import math
import random
import statistics
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from app.incidents.fusion import FusionParams
from app.store.memory import MemoryStore
from app.store.models import Incident, Position, Report

# Cotonou, roughly Fidjrossè to Akpakpa and the lagoon to Godomey (~110 km²).
CITY = (6.345, 6.420, 2.340, 2.470)  # min lat, max lat, min lon, max lon
TYPES = (("road_crash", 0.60), ("injury", 0.10), ("fire", 0.10), ("childbirth", 0.10),
         ("flood", 0.05), ("other", 0.05))  # fmt: skip
# How many people report the same scene (1 = a lone witness, never confirmed alone).
WITNESSES = ((1, 0.20), (2, 0.35), (3, 0.30), (4, 0.10), (6, 0.05))
WITNESS_DELAY_MEAN_S = 90  # second and later witnesses, exponential, capped below
WITNESS_DELAY_MAX_S = 14 * 60
# Fix quality: (share, source, accuracy range in metres).
FIXES = ((0.70, "gps", (5, 30)), (0.20, "gps", (30, 100)), (0.10, "network", (100, 800)))
# Witnesses of a crash do not all name it the same way.
CRASH_NAMES = (("road_crash", 0.75), ("injury", 0.20), ("other", 0.05))
HOAX_REPEATS = (1, 5)  # one sender, this many reports within 5 minutes
DAY = timedelta(hours=24)
START = datetime(2026, 12, 1, tzinfo=UTC)


def pick(rng: random.Random, table):
    values, weights = zip(*table, strict=True)
    return rng.choices(values, weights)[0]


@dataclass(frozen=True)
class Sent:
    scene: str  # "d0s12" a real scene, "d0h3" a hoax (day 0)
    witnesses: int  # distinct senders the scene has (hoax: 1)
    report: Report


def displaced(rng: random.Random, lat: float, lon: float, accuracy: float) -> tuple[float, float]:
    """A fix whose error is Rayleigh distributed, 68 % of draws within ``accuracy``."""
    sigma = accuracy / math.sqrt(-2 * math.log(1 - 0.68))
    r, angle = rng.weibullvariate(sigma * math.sqrt(2), 2), rng.uniform(0, 2 * math.pi)
    dlat = r * math.cos(angle) / 111_320
    dlon = r * math.sin(angle) / (111_320 * math.cos(math.radians(lat)))
    return lat + dlat, lon + dlon


def report(rng: random.Random, key: str, kind: str, lat: float, lon: float, at: datetime):
    _, source, (lo, hi) = rng.choices(FIXES, [f[0] for f in FIXES])[0]
    accuracy = rng.uniform(lo, hi)
    flat, flon = displaced(rng, lat, lon, accuracy)
    position = Position(flat, flon, accuracy, source, at)
    return Report(f"rep_{uuid.uuid4().hex[:16]}", key, str(uuid.uuid4()), kind, "witness",
                  position, at)  # fmt: skip


def simulate_day(rng: random.Random, day: int, per_day: int, hoaxes: int) -> list[Sent]:
    sent: list[Sent] = []
    start = START + day * DAY
    for n in range(per_day):
        sid = f"d{day}s{n}"
        kind = pick(rng, TYPES)
        lat, lon = rng.uniform(*CITY[:2]), rng.uniform(*CITY[2:])
        t = start + timedelta(seconds=rng.uniform(0, DAY.total_seconds()))
        k = pick(rng, WITNESSES)
        for w in range(k):
            delay = 0 if w == 0 else min(rng.expovariate(1 / WITNESS_DELAY_MEAN_S),
                                         WITNESS_DELAY_MAX_S)  # fmt: skip
            said = pick(rng, CRASH_NAMES) if kind == "road_crash" else kind
            at = t + timedelta(seconds=delay)
            sent.append(Sent(sid, k, report(rng, f"web:{sid}w{w}", said, lat, lon, at)))
    for n in range(hoaxes):
        hid = f"d{day}h{n}"
        lat, lon = rng.uniform(*CITY[:2]), rng.uniform(*CITY[2:])
        t = start + timedelta(seconds=rng.uniform(0, DAY.total_seconds()))
        for _ in range(rng.randint(*HOAX_REPEATS)):
            at = t + timedelta(seconds=rng.uniform(0, 300))
            sent.append(Sent(hid, 1, report(rng, f"web:{hid}", pick(rng, TYPES), lat, lon, at)))
    return sorted(sent, key=lambda s: s.report.received_at)


@dataclass
class Result:
    multi: int  # real scenes with 2+ witnesses
    fused: int  # ... whose reports all landed in one incident holding no other scene
    split: int  # ... spread over 2+ incidents
    incidents: int
    false_merges: int  # incidents holding reports from 2+ scenes
    lone: int  # real scenes with one witness, plus hoaxes
    lone_confirmed: int  # ... that reached "confirmed" on their own
    delays_s: list[float]  # first report -> confirmation, for fused scenes
    network_reports: int
    network_joined: int  # network fixes whose scene still ended in a single incident
    gps_multi: int  # multi-witness scenes where every fix is GPS
    gps_fused: int


def run(per_day: int, hoaxes: int, days: int, seed: int, params: FusionParams) -> Result:
    rng = random.Random(seed)
    incidents_of: dict[str, set[str]] = defaultdict(set)  # scene -> incident ids
    scenes_in: dict[str, set[str]] = defaultdict(set)  # incident -> scene ids
    witnesses: dict[str, int] = {}
    hoax: set[str] = set()
    first_at: dict[str, datetime] = {}
    confirmed_at: dict[str, datetime] = {}
    network_scenes: list[str] = []
    with_network: set[str] = set()
    for day in range(days):
        store = MemoryStore()  # one store per day keeps the O(n²) memory store fast
        for s in simulate_day(rng, day, per_day, hoaxes):
            r = s.report
            new = Incident(f"inc_{uuid.uuid4().hex[:16]}", r.type, "reported",
                           r.position.lat, r.position.lon, r.position.accuracy_m, 0.0,
                           r.received_at, r.received_at)  # fmt: skip
            inc = store.record_report(r, new, params).incident
            incidents_of[s.scene].add(inc.id)
            scenes_in[inc.id].add(s.scene)
            witnesses[s.scene] = s.witnesses
            if "h" in s.scene:
                hoax.add(s.scene)
            first_at.setdefault(s.scene, r.received_at)
            if inc.state != "reported":
                confirmed_at.setdefault(inc.id, r.received_at)
            if r.position.source == "network":
                network_scenes.append(s.scene)
                with_network.add(s.scene)

    def alone(scene: str) -> str | None:
        """The scene's incident if the scene is exactly one incident holding only it."""
        ids = incidents_of[scene]
        if len(ids) != 1:
            return None
        inc = next(iter(ids))
        return inc if scenes_in[inc] == {scene} else None

    multi = [s for s in incidents_of if s not in hoax and witnesses[s] >= 2]
    lone = [s for s in incidents_of if s in hoax or witnesses[s] == 1]
    fused = {s: inc for s in multi if (inc := alone(s))}
    return Result(
        multi=len(multi),
        fused=len(fused),
        split=sum(1 for s in multi if len(incidents_of[s]) > 1),
        incidents=len(scenes_in),
        false_merges=sum(1 for ss in scenes_in.values() if len(ss) > 1),
        lone=len(lone),
        lone_confirmed=sum(1 for s in lone if (i := alone(s)) and i in confirmed_at),
        delays_s=[(confirmed_at[i] - first_at[s]).total_seconds()
                  for s, i in fused.items() if i in confirmed_at],
        network_reports=len(network_scenes),
        network_joined=sum(1 for s in network_scenes if len(incidents_of[s]) == 1),
        gps_multi=sum(1 for s in multi if s not in with_network),
        gps_fused=sum(1 for s in fused if s not in with_network),
    )  # fmt: skip


def latency_ms(n: int = 300) -> tuple[float, float]:
    """``POST /reports`` through the whole app (validation, limits, fusion), memory store,
    in-process. Returns (median, p95) in milliseconds."""
    from fastapi.testclient import TestClient

    from app.core.config import Settings
    from app.main import create_app

    logging.getLogger("kinguard").setLevel(logging.ERROR)  # no relative to alert here

    settings = Settings(_env_file=None, env="test", secret_key="e" * 40,
                        reports_per_10_min_ip=10_000,
                        incidents_per_10_min_ip=10_000)  # fmt: skip
    client = TestClient(create_app(settings))
    rng = random.Random(1)
    took = []
    for i in range(n):
        body = {
            "type": "road_crash", "client_report_id": str(uuid.uuid4()),
            "client_id": f"latency-client-{i:06d}",
            "position": {"lat": rng.uniform(*CITY[:2]), "lon": rng.uniform(*CITY[2:]),
                         "accuracy_m": 20, "source": "gps",
                         "fixed_at": datetime.now(UTC).isoformat()},
        }  # fmt: skip
        t = time.perf_counter()
        assert client.post("/reports", json=body).status_code == 201
        took.append((time.perf_counter() - t) * 1000)
    took.sort()
    return statistics.median(took), took[int(0.95 * len(took)) - 1]


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.1f} %" if b else "n/a"


def table(rows: list[tuple[str, Result]], first: str) -> str:
    lines = [
        f"| {first} | Multi-witness scenes fused | ... GPS fixes only | Split in 2+ incidents "
        "| False merges | Lone senders and hoaxes confirmed |",
        "|---|---|---|---|---|---|",
    ]
    for label, r in rows:
        lines.append(
            f"| {label} | {pct(r.fused, r.multi)} ({r.fused}/{r.multi}) "
            f"| {pct(r.gps_fused, r.gps_multi)} | {pct(r.split, r.multi)} "
            f"| {pct(r.false_merges, r.incidents)} of incidents | {r.lone_confirmed}/{r.lone} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--per-day", type=int, action="append", help="real scenes per day")
    ap.add_argument("--hoaxes", type=int, default=20, help="hoax senders per day")
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--radius", type=float, action="append", help="radii to compare (m)")
    ap.add_argument("--no-latency", action="store_true")
    args = ap.parse_args(argv)
    params = FusionParams()
    print(f"{args.days} simulated days in Cotonou, {args.hoaxes} hoax senders per day, "
          f"seed {args.seed}. Default fusion: radius {params.radius_m:.0f} m widened by the "
          f"report's accuracy up to {params.max_widen_m:.0f} m, window "
          f"{params.window.total_seconds() / 60:.0f} min.\n")  # fmt: skip
    rows = [(str(n), run(n, args.hoaxes, args.days, args.seed, params))
            for n in (args.per_day or [50, 200, 800])]  # fmt: skip
    print(table(rows, "Scenes per day"))
    r = rows[0][1]
    print(f"\nNetwork fixes (100-800 m) whose scene still ended as one incident: "
          f"{pct(r.network_joined, r.network_reports)} at {rows[0][0]} scenes per day.\n")  # fmt: skip
    density = args.per_day[0] if args.per_day else 200
    radii = [(f"{m:.0f} m", run(density, args.hoaxes, args.days, args.seed,
                                replace(params, radius_m=m)))
             for m in args.radius or [100, 150, 250, 400]]  # fmt: skip
    print(f"Radius sensitivity at {density} scenes per day:\n")
    print(table(radii, "Radius"))
    if not args.no_latency:
        med, p95 = latency_ms()
        print(f"\nPOST /reports in-process (memory store, this machine): "
              f"median {med:.1f} ms, p95 {p95:.1f} ms.")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
