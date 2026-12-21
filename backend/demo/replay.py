"""Replay the demo scenarios against a KinGuard API (#77).

    cd backend
    # local API with the admin token set (see backend/README.md):
    uv run python -m demo.replay --api http://localhost:8000 --all
    # one scene, slowed down for filming, with a consenting relative's phone:
    uv run python -m demo.replay --api $API --scenario childbirth --speed 0.5 \\
        --relative-phone +229XXXXXXXX

The admin token is read from ``KINGUARD_ADMIN_TOKEN`` (never pass it on the command
line: it would land in the shell history). The replay pairs its own phones and a
dispatcher console, parks the simulated ambulances, then plays each step at its time.
A step whose result differs from the scenario stops the run with an error: the demo
must never show something we have not checked.
"""

from __future__ import annotations

import argparse
import math
import os
import secrets
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx

from demo.scenarios import SCENARIOS, UNITS, Act, Report, Scenario

DEVICE = {"model": "KinGuard demo", "os_version": 34, "app_version": "demo", "locale": "fr-BJ"}


class ScenarioFailed(AssertionError):
    pass


@dataclass
class Run:
    """What one scenario produced: incident ids by letter, the share links, the log."""

    scenario: str
    incidents: dict[str, str] = field(default_factory=dict)
    links: list[str] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    final: dict[str, dict] = field(default_factory=dict)  # letter -> last IncidentOut


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


class Replay:
    def __init__(
        self,
        http: httpx.Client,
        admin_token: str,
        *,
        speed: float = 1.0,
        relative_phone: str | None = None,
        say: Callable[[str], None] = print,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.http = http
        self.admin = {"X-Admin-Token": admin_token}
        self.speed = speed
        self.relative_phone = relative_phone
        self.say = say
        self.sleep = sleep
        self._dispatcher: dict[str, str] | None = None

    # setup -----------------------------------------------------------------------------
    def _call(self, method: str, path: str, expect: int, **kwargs) -> dict:
        r = self.http.request(method, path, **kwargs)
        if r.status_code != expect:
            raise ScenarioFailed(f"{method} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if r.content else {}

    def pair(self, name: str, role: str | None = None) -> dict[str, str]:
        code = self._call("POST", "/admin/pairing-codes", 201, json={"name": name},
                          headers=self.admin)  # fmt: skip
        out = self._call("POST", "/pair", 201, json={"code": code["code"], "device": DEVICE})
        if role:
            self._call("PUT", f"/admin/devices/{out['device_id']}/role", 204,
                       json={"role": role}, headers=self.admin)  # fmt: skip
        return {"Authorization": f"Bearer {out['device_token']}"}

    @property
    def dispatcher(self) -> dict[str, str]:
        if self._dispatcher is None:
            self._dispatcher = self.pair("Demo dispatcher", "dispatcher")
        return self._dispatcher

    def park_units(self) -> None:
        for unit in UNITS:
            body = {"name": unit.name, "lat": unit.lat, "lon": unit.lon, "available": True}
            self._call("PUT", f"/admin/units/{unit.id}", 200, json=body, headers=self.admin)

    def _actors(self, scenario: Scenario) -> dict[str, dict]:
        """Headers (phones) or a client id (browsers). New ones on every run, so a rerun
        against the same database never counts yesterday's browser as today's witness."""
        actors: dict[str, dict] = {}
        for name, kind in scenario.actors.items():
            if kind == "web":
                actors[name] = {"client_id": secrets.token_urlsafe(18)}
                continue
            headers = self.pair(f"Demo {name}", "partner" if kind == "partner" else None)
            actors[name] = {"headers": headers}
            if name in scenario.has_relative and self.relative_phone:
                trusted = {"name": "Relative", "phone": self.relative_phone}
                body = {"country": "BJ", "language": "fr", "trusted_person": trusted}
                self._call("PUT", "/devices/me/settings", 200, json=body, headers=headers)
        return actors

    # steps -----------------------------------------------------------------------------
    def _report(self, step: Report, actor: dict, run: Run) -> None:
        position = {
            "lat": step.lat, "lon": step.lon, "accuracy_m": step.accuracy_m,
            "source": step.source, "fixed_at": datetime.now(UTC).isoformat(),
        }  # fmt: skip
        body = {
            "type": step.type, "position": position, "landmark": step.landmark,
            "saved_place": step.saved_place, "role": step.role,
            "client_report_id": str(uuid.uuid4()),
        }  # fmt: skip
        if "client_id" in actor:
            body["client_id"] = actor["client_id"]
        out = self._call("POST", "/reports", 201, json=body, headers=actor.get("headers", {}))
        self._check_incident(step.incident, out["incident_id"], run)
        self._check(step.expect_state, out["incident_state"], f"report {step.incident}")
        self._check(step.expect_confirmations, out["confirmations"], "confirmations")
        run.log.append(f"{step.actor} reports {step.type} -> {step.incident} "
                       f"{out['incident_state']} ({out['confirmations']} witness(es))")  # fmt: skip

    def _act(self, step: Act, run: Run) -> None:
        incident_id = run.incidents[step.incident]
        base = f"/incidents/{incident_id}"
        if step.action == "share":
            link = self._call("POST", f"{base}/share", 201, json={"audience": "facility"},
                              headers=self.dispatcher)  # fmt: skip
            run.links.append(link["path"])
            run.log.append(f"facility link {link['path'][:24]}...")
            return
        if step.action == "assign":
            unit = self.nearest_unit(incident_id)
            out = self._call("POST", f"{base}/assign", 200, json={"unit_id": unit},
                             headers=self.dispatcher)  # fmt: skip
        elif step.action in ("confirm", "dismiss"):
            out = self._call("POST", f"{base}/{step.action}", 200, headers=self.dispatcher)
        else:
            out = self._call("POST", f"{base}/state", 200, json={"state": step.action},
                             headers=self.dispatcher)  # fmt: skip
        self._check(step.expect_state, out["state"], f"{step.action} {step.incident}")
        run.final[step.incident] = out
        run.log.append(f"dispatcher {step.action} {step.incident} -> {out['state']}")

    def nearest_unit(self, incident_id: str) -> str:
        inc = self._call("GET", f"/incidents/{incident_id}", 200, headers=self.dispatcher)
        units = self._call("GET", "/units", 200, headers=self.dispatcher)["units"]
        free = [u for u in units if u["available"] and u["lat"] is not None]
        if not free:
            raise ScenarioFailed("no available unit: run with a fresh store or park units")
        return min(free, key=lambda u: distance_m(inc["lat"], inc["lon"], u["lat"], u["lon"]))["id"]

    @staticmethod
    def _check(expected, got, what: str) -> None:
        if expected is not None and expected != got:
            raise ScenarioFailed(f"{what}: expected {expected!r}, got {got!r}")

    @staticmethod
    def _check_incident(letter: str, incident_id: str, run: Run) -> None:
        known = run.incidents.get(letter)
        if known is not None and known != incident_id:
            raise ScenarioFailed(f"incident {letter}: split into {known} and {incident_id}")
        for other, other_id in run.incidents.items():
            if other != letter and other_id == incident_id:
                raise ScenarioFailed(f"incidents {letter} and {other} were merged")
        run.incidents[letter] = incident_id

    # run -------------------------------------------------------------------------------
    def run(self, scenario: Scenario) -> Run:
        run = Run(scenario.name)
        actors = self._actors(scenario)
        self.say(f"\n== {scenario.title}")
        clock = 0.0
        for step in scenario.steps:
            wait = (step.at - clock) * self.speed
            if wait > 0:
                self.sleep(wait)
            clock = step.at
            if isinstance(step, Report):
                self._report(step, actors[step.actor], run)
            else:
                self._act(step, run)
            note = f"   ({step.note})" if step.note else ""
            self.say(f"  t+{step.at:>4.0f}s  {run.log[-1]}{note}")
        for letter, incident_id in run.incidents.items():
            run.final[letter] = self._call("GET", f"/incidents/{incident_id}", 200,
                                           headers=self.dispatcher)  # fmt: skip
        return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), action="append")
    parser.add_argument("--all", action="store_true", help="play every scenario")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="1 = real time, 0 = no waiting, 0.5 = twice as fast")  # fmt: skip
    parser.add_argument("--relative-phone", help="E.164 number of a consenting team member")
    parser.add_argument("--web", default="", help="web origin to print full pre-alert links")
    args = parser.parse_args(argv)

    token = os.environ.get("KINGUARD_ADMIN_TOKEN")
    if not token:
        print("Set KINGUARD_ADMIN_TOKEN (the API's admin token).", file=sys.stderr)
        return 2
    names = sorted(SCENARIOS) if args.all or not args.scenario else args.scenario
    with httpx.Client(base_url=args.api, timeout=15) as http:
        replay = Replay(http, token, speed=args.speed, relative_phone=args.relative_phone)
        replay.park_units()
        try:
            for name in names:
                run = replay.run(SCENARIOS[name])
                for path in run.links:
                    print(f"  pre-alert sheet: {args.web.rstrip('/') or '<web>'}{path}")
        except ScenarioFailed as exc:
            print(f"\nFAILED: {exc}", file=sys.stderr)
            return 1
    print("\nAll scenarios played as expected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
