"""Incident states (#64): what a dispatcher or a responder may do, as pure rules.

    reported → confirmed → assigned → en_route → arrived → closed
    any open state → dismissed (hoax or duplicate)

States never go back. Repeating an action that is already done is a no-op, so a double
click or a retry is harmless. Both stores call ``decide`` inside their lock or
transaction, like fusion.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

from app.incidents.fusion import OPEN_STATES
from app.store.models import DismissReason, Incident, IncidentState, Unit

RANK: dict[IncidentState, int] = {
    "reported": 0,
    "confirmed": 1,
    "assigned": 2,
    "en_route": 3,
    "arrived": 4,
    "closed": 5,
}
WITH_UNIT: frozenset[IncidentState] = frozenset({"assigned", "en_route", "arrived"})


class InvalidTransition(Exception):
    """The action does not apply to the incident as it is: the API answers 409."""


class UnknownUnit(Exception):
    """The unit does not exist: the API answers 404."""


@dataclass(frozen=True, slots=True)
class Confirm:
    pass


@dataclass(frozen=True, slots=True)
class Dismiss:
    """``hoax`` lowers the weight of the senders (#72); ``duplicate`` (or an honest mistake)
    does not."""

    reason: DismissReason = "hoax"


@dataclass(frozen=True, slots=True)
class Assign:
    unit_id: str


@dataclass(frozen=True, slots=True)
class Advance:
    state: Literal["en_route", "arrived", "closed"]


Action = Confirm | Dismiss | Assign | Advance


@dataclass(frozen=True, slots=True)
class Transition:
    incident: Incident
    events: tuple[IncidentState, ...] = ()  # to log, in order
    take_unit: str | None = None  # becomes unavailable
    free_unit: str | None = None  # available again

    @property
    def changed(self) -> bool:
        return bool(self.events)


def decide(incident: Incident, action: Action, unit: Unit | None, at: datetime) -> Transition:
    """``unit`` is the unit named by an ``Assign`` (None if unknown), else None."""
    state = incident.state
    if state not in OPEN_STATES:
        if (isinstance(action, Dismiss) and state == "dismissed") or (
            isinstance(action, Advance) and action.state == state
        ):
            return Transition(incident)
        raise InvalidTransition(f"The incident is {state}")

    match action:
        case Confirm():
            if state != "reported":
                return Transition(incident)
            return _move(incident, at, ("confirmed",), confidence=1.0)

        case Dismiss(reason):
            # The unit stays on the incident for the record, and is free again.
            return _move(
                incident, at, ("dismissed",), free=incident.unit_id, dismissed_as=reason
            )  # fmt: skip

        case Assign(unit_id):
            if unit is None:
                raise UnknownUnit(unit_id)
            if state in ("en_route", "arrived"):
                raise InvalidTransition(f"The incident is already {state}")
            if incident.unit_id == unit_id:
                return Transition(incident)
            if not unit.available:
                raise InvalidTransition("The unit is not available")
            # Assigning a unit to a reported incident confirms it.
            events: tuple[IncidentState, ...] = (
                ("confirmed", "assigned") if state == "reported" else ("assigned",)
            )
            return _move(
                incident, at, events, confidence=1.0, unit_id=unit_id,
                take=unit_id, free=incident.unit_id,
            )  # fmt: skip

        case Advance(target):
            if target == state:
                return Transition(incident)
            if RANK[target] < RANK[state]:
                raise InvalidTransition("States never go back")
            if target in WITH_UNIT and state not in WITH_UNIT:
                raise InvalidTransition("Assign a unit first")
            free = incident.unit_id if target == "closed" else None
            return _move(incident, at, (target,), free=free)

    raise AssertionError(action)  # pragma: no cover


_KEEP = object()


def _move(
    incident: Incident,
    at: datetime,
    events: tuple[IncidentState, ...],
    *,
    confidence: float | None = None,
    unit_id: object = _KEEP,
    take: str | None = None,
    free: str | None = None,
    dismissed_as: DismissReason | None = None,
) -> Transition:
    changes: dict = {"state": events[-1], "updated_at": max(incident.updated_at, at)}
    if confidence is not None:
        changes["confidence"] = max(incident.confidence, confidence)
    if unit_id is not _KEEP:
        changes["unit_id"] = unit_id
    if dismissed_as is not None:
        changes["dismissed_as"] = dismissed_as
    return Transition(replace(incident, **changes), events, take_unit=take, free_unit=free)
