"""Incident fusion (#63): reports near each other in space and time become one incident.

Pure functions, no storage: both stores call ``fuse`` inside their own lock or transaction,
so the memory store and Postgres decide exactly the same way.

Rules (docs/architecture.md):
1. A new report joins the **nearest** open incident whose centroid is within
   ``radius_m`` + the report's accuracy (capped at ``max_widen_m``), whose last report is
   less than ``window`` old, and whose type is compatible. Otherwise it opens an incident.
2. Each sender (``reporter_key``) counts **once**, with its best weight.
3. ``confidence`` = sum of the senders' weights / ``confirm_weight``, capped at 1. A paired
   phone weighs its reputation (1 by default, lowered by dismissals in #71); a web witness
   weighs ``web_weight``. A trusted responder (partner driver, first responder) confirms
   at once.
4. The incident becomes ``confirmed`` when confidence reaches 1. States never go back.

Incidents are never merged together: a dispatcher dismisses a duplicate (#64).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.store.models import DeviceRole, Incident, IncidentState, IncidentType

EARTH_RADIUS_M = 6_371_008.8
OPEN_STATES: frozenset[IncidentState] = frozenset(
    {"reported", "confirmed", "assigned", "en_route", "arrived"}
)
TRUSTED_ROLES: frozenset[DeviceRole] = frozenset({"partner", "responder"})
# Witnesses often name the same road crash differently. Other types must match, but
# "other" goes with anything.
_SAME_SCENE: frozenset[IncidentType] = frozenset({"road_crash", "injury"})
_MIN_ACCURACY_M = 5.0  # no GPS is better than this; keeps the weights finite


@dataclass(frozen=True, slots=True)
class FusionParams:
    radius_m: float = 150.0
    window: timedelta = timedelta(minutes=15)
    max_widen_m: float = 350.0  # a 5 km "network" fix must not swallow half the city
    web_weight: float = 1.0
    confirm_weight: float = 2.0  # two ordinary senders

    @property
    def search_m(self) -> float:
        """Upper bound for a spatial pre-filter (Postgres): no candidate is farther. The
        1 % margin covers the gap between PostGIS (ellipsoid) and ``distance_m`` (sphere)."""
        return (self.radius_m + self.max_widen_m) * 1.01 + 1.0


@dataclass(frozen=True, slots=True)
class Sighting:
    """One report as fusion sees it."""

    reporter_key: str
    lat: float
    lon: float
    accuracy_m: float
    received_at: datetime
    weight: float
    trusted: bool = False
    device_id: str | None = None


@dataclass(frozen=True, slots=True)
class Candidate:
    incident: Incident
    sightings: Sequence[Sighting]  # every report already on the incident


@dataclass(frozen=True, slots=True)
class Decision:
    incident: Incident  # the incident after this report, to store
    is_new: bool
    new_states: tuple[tuple[IncidentState, str | None], ...]  # (state, device id) to log
    reporters: int  # distinct senders, this report included


def weight_of(
    device_id: str | None, role: DeviceRole | None, reputation: float | None, p: FusionParams
) -> tuple[float, bool]:
    """(weight, trusted) of a sender: a paired phone or a web witness."""
    if device_id is None:
        return p.web_weight, False
    trusted = role in TRUSTED_ROLES
    return (1.0 if trusted else float(reputation if reputation is not None else 1.0)), trusted


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine). Within 1 % of PostGIS geography (ellipsoid);
    both stores decide with this one, so they agree with each other."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def compatible(a: IncidentType, b: IncidentType) -> bool:
    return a == b or "other" in (a, b) or (a in _SAME_SCENE and b in _SAME_SCENE)


def reach_m(s: Sighting, p: FusionParams) -> float:
    return p.radius_m + min(s.accuracy_m, p.max_widen_m)


def _eligible(new: Sighting, kind: IncidentType, c: Candidate, p: FusionParams) -> float | None:
    """Distance to the candidate if the report may join it, else None."""
    inc = c.incident
    if inc.state not in OPEN_STATES or not compatible(inc.type, kind) or not c.sightings:
        return None
    if max(s.received_at for s in c.sightings) < new.received_at - p.window:
        return None
    d = distance_m(new.lat, new.lon, inc.lat, inc.lon)
    return d if d <= reach_m(new, p) else None


def choose(
    new: Sighting, kind: IncidentType, candidates: Iterable[Candidate], p: FusionParams
) -> Candidate | None:
    """The nearest eligible incident; ties go to the most recent one, then the id."""
    best: tuple[float, float, str, Candidate] | None = None
    for c in candidates:
        d = _eligible(new, kind, c, p)
        if d is None:
            continue
        key = (d, -c.incident.updated_at.timestamp(), c.incident.id, c)
        if best is None or key[:3] < best[:3]:
            best = key
    return best[3] if best else None


def _shape(sightings: Sequence[Sighting]) -> tuple[float, float, float]:
    """(lat, lon, radius_m): centroid weighted by precision (1 / accuracy²), and the
    radius that covers every report, at least the best accuracy."""
    ws = [1.0 / max(s.accuracy_m, _MIN_ACCURACY_M) ** 2 for s in sightings]
    total = sum(ws)
    lat = sum(w * s.lat for w, s in zip(ws, sightings, strict=True)) / total
    lon = sum(w * s.lon for w, s in zip(ws, sightings, strict=True)) / total
    spread = max(distance_m(lat, lon, s.lat, s.lon) for s in sightings)
    return lat, lon, max(spread, min(s.accuracy_m for s in sightings))


def confidence(sightings: Iterable[Sighting], p: FusionParams) -> float:
    best: dict[str, float] = {}
    for s in sightings:
        if s.trusted:
            return 1.0
        best[s.reporter_key] = max(best.get(s.reporter_key, 0.0), s.weight)
    return min(1.0, sum(best.values()) / p.confirm_weight)


def fuse(
    new: Sighting,
    kind: IncidentType,
    candidates: Iterable[Candidate],
    fresh: Incident,
    p: FusionParams,
) -> Decision:
    """Attach ``new`` to the best candidate, or open ``fresh`` (built by the caller with
    its id, type and time)."""
    chosen = choose(new, kind, candidates, p)
    if chosen is None:
        base, sightings, is_new = fresh, [new], True
        new_states: list[tuple[IncidentState, str | None]] = [("reported", new.device_id)]
    else:
        base, sightings, is_new = chosen.incident, [*chosen.sightings, new], False
        new_states = []

    lat, lon, radius = _shape(sightings)
    score = confidence(sightings, p)
    state = base.state
    if state == "reported" and score >= 1.0:
        state = "confirmed"
        new_states.append(("confirmed", new.device_id))
    incident = replace(
        base,
        type=kind if base.type == "other" else base.type,  # a precise type replaces "other"
        state=state,
        lat=lat,
        lon=lon,
        radius_m=radius,
        confidence=max(base.confidence, score),  # never goes down with a weak sender
        updated_at=max(base.updated_at, new.received_at),
    )
    reporters = len({s.reporter_key for s in sightings})
    return Decision(incident, is_new, tuple(new_states), reporters)
