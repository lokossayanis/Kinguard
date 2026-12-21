"""Demo scenarios (#77): synthetic scenes around Cotonou, written as data.

Every person, phone and ambulance here is invented. Unit positions are near real
hospitals so the map reads true, but they are **simulated**: KinGuard is not connected
to any SAMU fleet. Times are seconds from the start of the scene, at speed 1.

Each report names the incident it should land in (``incident="A"``). The replay checks
it: two reports with the same letter must share an incident id, two different letters
must not. That turns every scene into a test of the fusion as well as a demo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

# Who sends a report. "web" is a browser on the PWA (no account), "phone" a paired
# Android phone, "partner" a paired phone whose device has the partner role (a trained
# driver: one report from it confirms an incident).
ActorKind = Literal["web", "phone", "partner"]
Action = Literal["confirm", "dismiss", "assign", "en_route", "arrived", "closed", "share"]


@dataclass(frozen=True)
class Unit:
    id: str
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Report:
    at: float
    actor: str
    incident: str
    type: str
    lat: float
    lon: float
    accuracy_m: float
    source: str = "gps"
    landmark: str | None = None
    saved_place: str | None = None
    role: str = "witness"
    expect_state: str | None = None
    expect_confirmations: int | None = None
    note: str = ""


@dataclass(frozen=True)
class Act:
    """What the dispatcher does. ``assign`` picks the nearest available unit."""

    at: float
    incident: str
    action: Action
    expect_state: str | None = None
    note: str = ""


@dataclass(frozen=True)
class Scenario:
    name: str
    title: str
    actors: dict[str, ActorKind]
    steps: tuple[Report | Act, ...]
    # Phones whose owner has a relative to alert (the replay sets it when it is given a
    # number with --relative-phone; never a real third party without their consent).
    has_relative: tuple[str, ...] = field(default=())


# Simulated ambulances, parked near hospitals (approximate positions).
UNITS: tuple[Unit, ...] = (
    Unit("amb-cnhu", "Ambulance CNHU", 6.3585, 2.4318),
    Unit("amb-suru-lere", "Ambulance Suru-Léré", 6.3762, 2.4462),
    Unit("amb-menontin", "Ambulance Mènontin", 6.3990, 2.3790),
    Unit("amb-calavi", "Ambulance Abomey-Calavi", 6.4478, 2.3561),
)

# 1. A crash at a crossroads: three witnesses within a minute, a second crash 3 km away.
CROSSROADS = Scenario(
    name="crossroads",
    title="Moto crash at Étoile Rouge, three witnesses",
    actors={"kossi": "web", "mariam": "web", "driver": "partner", "bio": "web"},
    steps=(
        Report(
            0,
            "kossi",
            "A",
            "road_crash",
            6.37271,
            2.41720,
            18,
            landmark="Étoile Rouge, side of the fuel station",
            expect_state="reported",
            expect_confirmations=1,
            note="first witness: grey dot, not confirmed yet",
        ),
        Report(
            20,
            "mariam",
            "A",
            "injury",
            6.37290,
            2.41702,
            35,
            source="network",
            expect_state="confirmed",
            expect_confirmations=2,
            note="second independent witness: the incident turns red",
        ),
        Report(
            30,
            "bio",
            "B",
            "road_crash",
            6.38710,
            2.39280,
            20,
            landmark="Vèdoko crossroads",
            expect_state="reported",
            note="another crash 3 km away stays a separate incident",
        ),
        Report(
            40,
            "driver",
            "A",
            "road_crash",
            6.37262,
            2.41741,
            12,
            expect_state="confirmed",
            expect_confirmations=3,
            note="partner driver on the scene: same incident, one more witness",
        ),
        Act(55, "A", "assign", expect_state="assigned", note="nearest ambulance"),
        Act(60, "A", "share", note="pre-alert sheet link for the receiving facility"),
        Act(70, "A", "en_route", expect_state="en_route"),
        Act(150, "A", "arrived", expect_state="arrived"),
    ),
)

# 2. A birth at home: the mother taps SOS, her GPS is weak, she picks her saved place.
CHILDBIRTH = Scenario(
    name="childbirth",
    title="Labour at home in Fidjrossè, saved place",
    actors={"afi": "phone"},
    has_relative=("afi",),
    steps=(
        Report(
            0,
            "afi",
            "C",
            "childbirth",
            6.36020,
            2.37010,
            25,
            source="saved_place",
            saved_place="Home",
            role="victim",
            expect_state="reported",
            expect_confirmations=1,
            note="one sender never confirms alone, even the victim",
        ),
        Act(
            25,
            "C",
            "confirm",
            expect_state="confirmed",
            note="the dispatcher calls back and confirms; the relative gets the link",
        ),
        Act(35, "C", "assign", expect_state="assigned"),
        Act(45, "C", "share", note="pre-alert sheet for the maternity"),
        Act(50, "C", "en_route", expect_state="en_route"),
    ),
)

# 3. A hoax: one browser sends the same fire three times, then the dispatcher dismisses it.
HOAX = Scenario(
    name="hoax",
    title="One browser, three fire reports at Dantokpa",
    actors={"prank": "web"},
    steps=(
        Report(
            0,
            "prank",
            "D",
            "fire",
            6.37010,
            2.43280,
            15,
            expect_state="reported",
            expect_confirmations=1,
        ),
        Report(
            10,
            "prank",
            "D",
            "fire",
            6.37015,
            2.43290,
            15,
            expect_state="reported",
            expect_confirmations=1,
            note="same sender: still one witness",
        ),
        Report(
            20,
            "prank",
            "D",
            "fire",
            6.37005,
            2.43270,
            15,
            expect_state="reported",
            expect_confirmations=1,
            note="three reports, never confirmed",
        ),
        Act(40, "D", "dismiss", expect_state="dismissed", note="dispatcher closes the hoax"),
    ),
)

SCENARIOS: dict[str, Scenario] = {s.name: s for s in (CROSSROADS, CHILDBIRTH, HOAX)}
