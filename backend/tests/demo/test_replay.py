"""Every demo scenario plays on the real router (#77): the demo never shows a state the
backend would not produce."""

from __future__ import annotations

import pytest

from demo.replay import Replay, ScenarioFailed
from demo.scenarios import SCENARIOS, Act, Report, Scenario
from tests.api.conftest import ADMIN, make_client


def replay(client, **kwargs) -> Replay:
    r = Replay(client, ADMIN, speed=0, say=lambda _: None, sleep=lambda _: None, **kwargs)
    r.park_units()
    return r


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_scenario_plays_as_written(client, name):
    run = replay(client).run(SCENARIOS[name])
    assert set(run.incidents) == {s.incident for s in SCENARIOS[name].steps}


def test_crossroads_sends_the_nearest_ambulance(client):
    run = replay(client).run(SCENARIOS["crossroads"])
    assert run.final["A"]["unit_id"] == "amb-cnhu"  # 1.7 km, the closest of the four
    assert run.final["A"]["state"] == "arrived"
    assert run.final["B"]["state"] == "reported"
    assert run.links and run.links[0].startswith("/i/")


def test_the_hoax_is_never_confirmed(client):
    run = replay(client).run(SCENARIOS["hoax"])
    assert run.final["D"]["state"] == "dismissed"
    assert run.final["D"]["timers"]["confirmed_at"] is None
    assert run.final["D"]["reports_count"] == 3


def test_scenarios_can_be_played_twice_on_the_same_store(client):
    r = replay(client)
    first = r.run(SCENARIOS["hoax"])
    second = r.run(SCENARIOS["hoax"])
    assert first.incidents["D"] != second.incidents["D"]  # the first one was dismissed


def test_a_wrong_expectation_stops_the_run():
    wrong = Scenario("wrong", "wrong", {"a": "web"}, (
        Report(0, "a", "A", "fire", 6.37, 2.43, 10, expect_state="confirmed"),
    ))  # fmt: skip
    with pytest.raises(ScenarioFailed, match="expected 'confirmed'"):
        replay(make_client()).run(wrong)


def test_a_merge_the_scenario_did_not_expect_is_caught():
    merged = Scenario("merged", "merged", {"a": "web", "b": "web"}, (
        Report(0, "a", "A", "fire", 6.37, 2.43, 10),
        Report(1, "b", "B", "fire", 6.37001, 2.43001, 10),
    ))  # fmt: skip
    with pytest.raises(ScenarioFailed, match="merged"):
        replay(make_client()).run(merged)


def test_an_action_on_a_closed_incident_fails():
    late = Scenario("late", "late", {"a": "web"}, (
        Report(0, "a", "A", "fire", 6.37, 2.43, 10),
        Act(1, "A", "dismiss"),
        Act(2, "A", "assign"),
    ))  # fmt: skip
    with pytest.raises(ScenarioFailed):
        replay(make_client()).run(late)
