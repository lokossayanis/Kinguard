"""Hoax scenarios (#72), measured on the real API with an in-memory store.

    uv run python scripts/hoax_bench.py                      # table on the screen
    uv run python scripts/hoax_bench.py --json out.json      # raw numbers

Each scenario talks to ``POST /reports`` and the dispatcher routes only, like an attacker or
a witness would, through uvicorn's proxy middleware set as in the Dockerfile. The same
scenarios are the test suite (tests/hoax/test_hoax.py). Places are synthetic points around
Cotonou and addresses are made up: nothing leaves the process.
"""

from __future__ import annotations

import argparse
import itertools
import json
import logging
import math
import sys
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

if __name__ == "__main__":  # after PYTHONPATH, so that another checkout can be measured
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.config import Settings
from app.incidents.fusion import distance_m
from app.main import create_app
from app.state import build_state

ADMIN = "admin-token-for-the-hoax-bench-01"
HOME_WIFI, MOBILE, OTHER_MOBILE = "41.79.217.10", "41.85.160.20", "160.119.145.30"
ETOILE_ROUGE = (6.3654, 2.4183)
DANTOKPA = (6.3731, 2.4317)  # about 1.7 km away


def offset(place: tuple[float, float], north_m: float = 0, east_m: float = 0):
    lat, lon = place
    return lat + north_m / 111_320, lon + east_m / (111_320 * math.cos(math.radians(lat)))


def grid(n: int) -> list[tuple[float, float]]:
    """``n`` places 2 km apart: never the same incident."""
    return [offset(ETOILE_ROUGE, 2_000 * (i // 12), 2_000 * (i % 12)) for i in range(n)]


class Town:
    """The API, and people with phones and browsers around it."""

    def __init__(self, store=None, **settings) -> None:
        values = {"env": "test", "secret_key": "s" * 40, "admin_token": ADMIN} | settings
        config = Settings(_env_file=None, **values)
        self.state = build_state(config, store=store)
        self.app = ProxyHeadersMiddleware(create_app(config, self.state), trusted_hosts="*")
        self._ports = itertools.count(20_000)
        self.sent = self.refused = 0

    def http(self, ip: str, forwarded: str | None = None) -> TestClient:
        """A connection from ``ip``. ``forwarded``: an X-Forwarded-For the client forges; the
        proxy appends the real address to it."""
        headers = {"X-Forwarded-For": f"{forwarded}, {ip}" if forwarded else ip}
        return TestClient(self.app, headers=headers, client=("10.0.0.1", next(self._ports)))

    def browser(self, ip: str, forwarded: str | None = None) -> Sender:
        return Sender(self, ip, client_id=f"pwa_{uuid.uuid4().hex}", forwarded=forwarded)

    def phone(self, ip: str, role: str | None = None, account: str | None = None) -> Sender:
        """Pair a phone, on a new account unless ``account`` is given."""
        admin = {"X-Admin-Token": ADMIN}
        body = {"name": "Test"} | ({"user_id": account} if account else {})
        http = self.http(ip)
        code = http.post("/admin/pairing-codes", json=body, headers=admin).json()
        device = {"model": "T", "os_version": 34, "app_version": "0.1.0", "locale": "fr-BJ"}
        paired = http.post("/pair", json={"code": code["code"], "device": device}).json()
        if role:
            path = f"/admin/devices/{paired['device_id']}/role"
            assert http.put(path, json={"role": role}, headers=admin).status_code == 204
        return Sender(self, ip, token=paired["device_token"], account=code["user_id"])

    def dismiss(self, incident_id: str, reason: str = "hoax") -> dict:
        return self._act(incident_id, "dismiss", {"reason": reason})

    def confirm(self, incident_id: str) -> dict:
        return self._act(incident_id, "confirm", None)

    def _act(self, incident_id: str, action: str, body: dict | None) -> dict:
        dispatcher = self.phone(OTHER_MOBILE, role="dispatcher")
        path = f"/incidents/{incident_id}/{action}"
        r = self.http(OTHER_MOBILE).post(path, json=body, headers=dispatcher.headers)
        assert r.status_code == 200, r.text
        return r.json()

    def incidents(self) -> list:
        every = ("reported", "confirmed", "assigned", "en_route", "arrived", "closed", "dismissed")
        return [d.incident for d in self.state.store.list_incidents(every, 10_000)]


@dataclass
class Sender:
    town: Town
    ip: str
    client_id: str | None = None
    token: str | None = None
    account: str | None = None
    forwarded: str | None = None

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def report(self, place=ETOILE_ROUGE, *, accuracy: float = 15, ip: str | None = None) -> dict:
        """Send a report; the answer, or ``{}`` when the API refuses it (429)."""
        body = {
            "type": "road_crash",
            "position": {
                "lat": place[0], "lon": place[1], "accuracy_m": accuracy, "source": "gps",
                "fixed_at": datetime.now(UTC).isoformat(),
            },
            "client_report_id": str(uuid.uuid4()),
            "client_id": self.client_id,
        }  # fmt: skip
        http = self.town.http(ip or self.ip, self.forwarded)
        r = http.post("/reports", json=body, headers=self.headers)
        self.town.sent += 1
        if r.status_code == 429:
            self.town.refused += 1
            return {}
        assert r.status_code == 201, r.text
        return r.json()


@dataclass(frozen=True)
class Result:
    sent: int
    refused: int  # 429
    incidents: int  # opened, on the dispatcher's map
    confirmed: int  # confirmed by the server alone, before any dispatcher action
    note: str = ""


def _measure(town: Town, note: str = "") -> Result:
    found = town.incidents()
    confirmed = sum(
        any(s == "confirmed" for s, _, _ in town.state.store.events_of(i.id)) for i in found
    )
    return Result(town.sent, town.refused, len(found), confirmed, note)


# attacks: one person ---------------------------------------------------------------------------
def one_phone_spamming(town: Town) -> Result:
    phone = town.phone(MOBILE)
    for _ in range(100):
        phone.report()
    return _measure(town)


def private_windows(town: Town) -> Result:
    for _ in range(30):
        town.browser(HOME_WIFI).report()
    return _measure(town)


def app_and_browser(town: Town) -> Result:
    town.phone(MOBILE).report()
    town.browser(MOBILE).report()
    return _measure(town)


def two_phones_one_person(town: Town) -> Result:
    first = town.phone(HOME_WIFI)
    first.report()
    town.phone(MOBILE, account=first.account).report()
    return _measure(town)


def browser_changing_network(town: Town) -> Result:
    browser = town.browser(HOME_WIFI)
    browser.report()
    browser.report(ip=MOBILE)
    return _measure(town)


def forged_addresses(town: Town) -> Result:
    for i in range(30):
        town.browser(HOME_WIFI, forwarded=f"8.8.{i}.8").report()
    return _measure(town)


# attacks: the map --------------------------------------------------------------------------
def one_phone_painting_the_map(town: Town) -> Result:
    phone = town.phone(MOBILE)
    for place in grid(20):
        phone.report(place)
    return _measure(town)


def one_laptop_painting_the_map(town: Town) -> Result:
    for place in grid(120):
        town.browser(HOME_WIFI).report(place)
    return _measure(town)


def far_away_reports(town: Town) -> Result:
    """Two networks, 1.7 km apart, the second claiming a fix precise to 100 km."""
    town.browser(HOME_WIFI).report(ETOILE_ROUGE)
    town.browser(MOBILE).report(DANTOKPA, accuracy=100_000)
    return _measure(town)


def dragging_the_centroid(town: Town) -> Result:
    """A real witness, then one phone repeating a wrong position 140 m away."""
    town.browser(HOME_WIFI).report(accuracy=15)
    liar = town.phone(MOBILE)
    wrong = offset(ETOILE_ROUGE, east_m=140)
    for _ in range(19):
        liar.report(wrong, accuracy=15)
    (incident,) = town.incidents()
    moved = distance_m(*ETOILE_ROUGE, incident.lat, incident.lon)
    return _measure(town, f"incident moved by {moved:.0f} m")


# attacks: accomplices ----------------------------------------------------------------------
def accomplices(town: Town) -> Result:
    """Two people, two phones, two networks: a true conspiracy, dismissed each time."""
    pair = town.phone(HOME_WIFI), town.phone(MOBILE)
    states = []
    for place in grid(3):
        pair[0].report(place)
        out = pair[1].report(place)
        states.append(out["incident_state"])
        town.dismiss(out["incident_id"])
    return _measure(town, "attempts: " + ", ".join(states))


# what must keep working --------------------------------------------------------------------
def two_real_witnesses(town: Town) -> Result:
    town.browser(HOME_WIFI).report()
    town.browser(MOBILE).report(offset(ETOILE_ROUGE, north_m=60))
    return _measure(town)


def two_paired_phones_on_one_wifi(town: Town) -> Result:
    town.phone(HOME_WIFI).report()
    town.phone(HOME_WIFI).report()
    return _measure(town)


def partner_driver_alone(town: Town) -> Result:
    town.phone(MOBILE, role="partner").report()
    return _measure(town)


def witness_joining_behind_a_flooded_address(town: Town) -> Result:
    """A spammer uses up what their shared carrier address may open; a person on the same
    address still confirms a crash seen by someone else."""
    town.browser(HOME_WIFI).report()
    for place in grid(41)[1:]:
        town.browser(MOBILE).report(place)
    town.browser(MOBILE).report()
    return _measure(town)


def two_web_witnesses_on_one_wifi(town: Town) -> Result:
    """The price: they count as one until a third person or the dispatcher."""
    town.browser(HOME_WIFI).report()
    out = town.browser(HOME_WIFI).report()
    result = _measure(town)
    after = town.confirm(out["incident_id"])
    note = f"{after['reports_count']} reports on the map, {after['state']} by the dispatcher"
    return Result(**(asdict(result) | {"note": note}))


@dataclass(frozen=True)
class Scenario:
    title: str
    run: Callable[[Town], Result]
    confirmed: int  # what the server must confirm by itself
    settings: dict


ATTACKS = [
    Scenario("One phone, 100 reports of the same crash", one_phone_spamming, 0, {}),
    Scenario("One laptop, 30 private windows", private_windows, 0, {}),
    Scenario("The app and the browser of one phone", app_and_browser, 0, {}),
    Scenario("Two phones of the same person, two networks", two_phones_one_person, 0, {}),
    Scenario("One browser, Wi-Fi then mobile data", browser_changing_network, 0, {}),
    Scenario(
        "30 private windows, each with a forged X-Forwarded-For",
        forged_addresses, 0, {"proxy_hops": 1},
    ),
    Scenario("One phone, 20 different places", one_phone_painting_the_map, 0, {}),
    Scenario("One laptop, 120 windows, 120 places", one_laptop_painting_the_map, 0, {}),
    Scenario("Two reports 1.7 km apart, one claiming 100 km accuracy", far_away_reports, 0, {}),
    Scenario("A witness, then one phone repeating a wrong place", dragging_the_centroid, 1, {}),
    Scenario("Two accomplices, three hoaxes, each dismissed", accomplices, 1, {}),
]  # fmt: skip
HONEST = [
    Scenario("Two web witnesses, two networks", two_real_witnesses, 1, {}),
    Scenario("Two paired phones (two accounts) on one Wi-Fi", two_paired_phones_on_one_wifi, 1, {}),
    Scenario("A partner driver alone", partner_driver_alone, 1, {}),
    Scenario(
        "A witness on the same carrier address as a spammer",
        witness_joining_behind_a_flooded_address, 1, {},
    ),
    Scenario("Two web witnesses on one Wi-Fi", two_web_witnesses_on_one_wifi, 0, {}),
]  # fmt: skip


def run(scenario: Scenario, store=None) -> Result:
    return scenario.run(Town(store, **scenario.settings))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, help="also write the raw numbers here")
    args = parser.parse_args()
    logging.disable(logging.WARNING)
    rows = []
    for kind, scenarios in (("attack", ATTACKS), ("honest", HONEST)):
        print(f"\n{kind:<58} sent  429  opened  confirmed")
        for s in scenarios:
            r = run(s)
            rows.append({"kind": kind, "title": s.title} | asdict(r))
            print(
                f"{s.title:<58}{r.sent:>4}{r.refused:>5}{r.incidents:>8}{r.confirmed:>11}  {r.note}"
            )
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
