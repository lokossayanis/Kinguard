"""Incident states (#64): pure rules of ``states.decide``."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from app.incidents.states import (
    Advance,
    Assign,
    Confirm,
    Dismiss,
    InvalidTransition,
    UnknownUnit,
    decide,
)
from app.store import Incident
from app.store.models import Unit

T0 = datetime(2026, 12, 12, 18, 4, tzinfo=UTC)
LATER = T0 + timedelta(minutes=3)
AMB = Unit("amb-1", "Ambulance 1", 6.36, 2.42, T0, available=True)
BUSY = replace(AMB, id="amb-2", available=False)


def incident(state="reported", unit_id=None, confidence=0.5) -> Incident:
    return Incident("inc_1", "road_crash", state, 6.3654, 2.4183, 15, confidence, T0, T0, unit_id)


def test_confirm_a_reported_incident():
    t = decide(incident(), Confirm(), None, LATER)
    assert (t.incident.state, t.events, t.incident.confidence) == ("confirmed", ("confirmed",), 1)
    assert t.incident.updated_at == LATER


@pytest.mark.parametrize("state", ["confirmed", "assigned", "en_route", "arrived"])
def test_confirming_again_is_a_no_op(state):
    t = decide(incident(state), Confirm(), None, LATER)
    assert not t.changed and t.incident.state == state


def test_assigning_a_reported_incident_confirms_it():
    t = decide(incident(), Assign("amb-1"), AMB, LATER)
    assert t.events == ("confirmed", "assigned")
    assert (t.incident.state, t.incident.unit_id, t.take_unit) == ("assigned", "amb-1", "amb-1")


def test_reassigning_frees_the_first_unit():
    other = replace(AMB, id="amb-3")
    t = decide(incident("assigned", "amb-1"), Assign("amb-3"), other, LATER)
    assert (t.events, t.take_unit, t.free_unit) == (("assigned",), "amb-3", "amb-1")


def test_assigning_the_same_unit_again_is_a_no_op():
    assert not decide(incident("assigned", "amb-1"), Assign("amb-1"), AMB, LATER).changed


def test_an_unknown_or_busy_unit_is_refused():
    with pytest.raises(UnknownUnit):
        decide(incident("confirmed"), Assign("amb-9"), None, LATER)
    with pytest.raises(InvalidTransition, match="not available"):
        decide(incident("confirmed"), Assign("amb-2"), BUSY, LATER)


@pytest.mark.parametrize("state", ["en_route", "arrived"])
def test_no_reassignment_once_the_unit_is_on_its_way(state):
    with pytest.raises(InvalidTransition):
        decide(incident(state, "amb-1"), Assign("amb-3"), replace(AMB, id="amb-3"), LATER)


def test_the_crew_moves_forward_and_may_skip_a_step():
    t = decide(incident("assigned", "amb-1"), Advance("arrived"), None, LATER)
    assert (t.incident.state, t.events, t.free_unit) == ("arrived", ("arrived",), None)


def test_states_never_go_back():
    with pytest.raises(InvalidTransition, match="never go back"):
        decide(incident("arrived", "amb-1"), Advance("en_route"), None, LATER)


@pytest.mark.parametrize("target", ["en_route", "arrived"])
def test_no_crew_progress_without_a_unit(target):
    with pytest.raises(InvalidTransition, match="Assign a unit first"):
        decide(incident("confirmed"), Advance(target), None, LATER)


def test_closing_frees_the_unit_and_keeps_it_on_record():
    t = decide(incident("arrived", "amb-1"), Advance("closed"), None, LATER)
    assert (t.incident.state, t.incident.unit_id, t.free_unit) == ("closed", "amb-1", "amb-1")


def test_an_open_incident_can_be_closed_without_a_unit():
    assert decide(incident("confirmed"), Advance("closed"), None, LATER).incident.state == "closed"


@pytest.mark.parametrize("state", ["reported", "confirmed", "assigned", "en_route", "arrived"])
def test_any_open_incident_can_be_dismissed(state):
    unit = "amb-1" if state in ("assigned", "en_route", "arrived") else None
    t = decide(incident(state, unit), Dismiss(), None, LATER)
    assert (t.incident.state, t.free_unit) == ("dismissed", unit)


@pytest.mark.parametrize("state", ["closed", "dismissed"])
def test_a_finished_incident_takes_no_action(state):
    for action, unit in ((Confirm(), None), (Assign("amb-1"), AMB), (Advance("en_route"), None)):
        with pytest.raises(InvalidTransition):
            decide(incident(state), action, unit, LATER)


def test_repeating_the_final_action_is_a_no_op():
    assert not decide(incident("dismissed"), Dismiss(), None, LATER).changed
    assert not decide(incident("closed"), Advance("closed"), None, LATER).changed
    with pytest.raises(InvalidTransition):
        decide(incident("closed"), Dismiss(), None, LATER)


def test_confidence_never_goes_down():
    t = decide(incident(confidence=1.0), Assign("amb-1"), AMB, LATER)
    assert t.incident.confidence == 1.0
