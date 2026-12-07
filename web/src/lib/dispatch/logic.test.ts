import { strict as assert } from "node:assert";
import { test } from "node:test";
import type { Incident, ReportView, Unit } from "@/lib/api/types";
import {
  formatDuration,
  nearestUnits,
  nextCrewState,
  positionGaps,
  secondsSince,
  sortIncidents,
} from "./logic";

const T0 = "2026-12-12T18:00:00Z";

function report(lat: number, lon: number, source: ReportView["position"]["source"], extra: Partial<ReportView> = {}): ReportView {
  return {
    type: "road_crash",
    role: "witness",
    position: { lat, lon, accuracy_m: 15, source, fixed_at: T0 },
    saved_place: source === "saved_place" ? "Maison" : null,
    landmark: null,
    received_at: T0,
    ...extra,
  };
}

function incident(over: Partial<Incident> = {}): Incident {
  return {
    id: "inc_0000000000000001",
    type: "road_crash",
    state: "reported",
    lat: 6.3703,
    lon: 2.4186,
    radius_m: 150,
    confidence: 0.5,
    confirmations: 1,
    reports_count: 1,
    victim_reported: false,
    unit_id: null,
    opened_at: T0,
    updated_at: T0,
    timers: { reported_at: T0, confirmed_at: null, assigned_at: null, en_route_at: null, arrived_at: null, closed_at: null, dismissed_at: null },
    delays: { to_confirm_s: null, to_assign_s: null, to_arrive_s: null },
    reports: [],
    last_position: null,
    ...over,
  };
}

function unit(id: string, lat: number | null, lon: number | null, available = true): Unit {
  return { id, name: id, lat, lon, position_at: T0, available };
}

test("confirmed without a unit comes first, then reported, oldest first", () => {
  const list = sortIncidents([
    incident({ id: "a", state: "assigned" }),
    incident({ id: "b", state: "reported", opened_at: "2026-12-12T18:05:00Z" }),
    incident({ id: "c", state: "reported", opened_at: "2026-12-12T18:01:00Z" }),
    incident({ id: "d", state: "confirmed" }),
  ]);
  assert.deepEqual(list.map((i) => i.id), ["d", "c", "b", "a"]);
});

test("nearest available unit with a position first; others skipped", () => {
  const options = nearestUnits({ lat: 6.3703, lon: 2.4186 }, [
    unit("far", 6.40, 2.45),
    unit("near", 6.371, 2.419),
    unit("busy", 6.3704, 2.4187, false),
    unit("nowhere", null, null),
  ]);
  assert.deepEqual(options.map((o) => o.unit.id), ["near", "far"]);
  // ~120 m straight, ×1.3 at 30 km/h: about 19 s
  assert.ok(options[0]!.etaS > 10 && options[0]!.etaS < 30);
});

test("a saved place far from the live GPS is a gap; close to it is not", () => {
  const far = incident({ reports: [report(6.3703, 2.4186, "gps"), report(6.3803, 2.4186, "saved_place")] });
  const gaps = positionGaps(far);
  assert.equal(gaps.length, 1);
  assert.equal(gaps[0]!.savedPlace, "Maison");
  assert.ok(gaps[0]!.distanceM > 1000 && gaps[0]!.distanceM < 1200);

  const near = incident({ reports: [report(6.3703, 2.4186, "gps"), report(6.3705, 2.4187, "saved_place")] });
  assert.deepEqual(positionGaps(near), []);
});

test("the latest position update counts as a live fix", () => {
  const i = incident({
    reports: [report(6.3703, 2.4186, "saved_place")],
    last_position: { lat: 6.3603, lon: 2.4186, accuracy_m: 10, source: "gps", fixed_at: T0 },
  });
  const gaps = positionGaps(i);
  assert.equal(gaps.length, 1);
  assert.equal(gaps[0]!.liveSource, "update");
});

test("no live fix at all: nothing to compare, no gap", () => {
  assert.deepEqual(positionGaps(incident({ reports: [report(6.37, 2.41, "saved_place")] })), []);
});

test("crew steps follow the life of an incident", () => {
  assert.equal(nextCrewState("assigned"), "en_route");
  assert.equal(nextCrewState("en_route"), "arrived");
  assert.equal(nextCrewState("arrived"), "closed");
  assert.equal(nextCrewState("reported"), null);
});

test("durations read at a glance, never negative", () => {
  assert.equal(formatDuration(42), "42 s");
  assert.equal(formatDuration(185), "3 min 05");
  assert.equal(formatDuration(4320), "1 h 12");
  assert.equal(formatDuration(null), "—");
  assert.equal(secondsSince("2026-12-12T18:00:10Z", Date.parse(T0)), 0);
});
