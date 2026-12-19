import { strict as assert } from "node:assert";
import { test } from "node:test";
import type { FleetIncident } from "@/lib/api/types";
import { csvCell, median, medians, parsePeriod, toCsv } from "./logic";

const NOW = Date.parse("2026-12-12T10:00:00Z");

function inc(id: string, confirm: number | null, assign: number | null, arrive: number | null): FleetIncident {
  return {
    id,
    type: "road_crash",
    state: "closed",
    opened_at: "2026-12-01T08:00:00Z",
    involvement: "victim",
    fleet_reporters: 1,
    delays: { to_confirm_s: confirm, to_assign_s: assign, to_arrive_s: arrive },
  };
}

test("median of odd, even, empty, with unknown values", () => {
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 3, 2]), 2.5);
  assert.equal(median([]), null);
  assert.equal(median([null, 5, null]), 5);
});

test("medians count only incidents that reached each step", () => {
  const m = medians([inc("a", 60, 120, 900), inc("b", 30, null, null), inc("c", 90, 240, null)]);
  assert.deepEqual(m, { to_confirm_s: 60, to_assign_s: 180, to_arrive_s: 900 });
});

test("a valid period is kept; anything else is the last 30 days", () => {
  assert.deepEqual(parsePeriod("2026-11-01", "2026-11-30", NOW), { from: "2026-11-01", to: "2026-11-30" });
  const fallback = { from: "2026-11-13", to: "2026-12-12" };
  assert.deepEqual(parsePeriod("2026-11-30", "2026-11-01", NOW), fallback); // reversed
  assert.deepEqual(parsePeriod("2026-13-01", "2026-12-01", NOW), fallback); // not a day
  assert.deepEqual(parsePeriod("2020-01-01", "2026-12-01", NOW), fallback); // too long
  assert.deepEqual(parsePeriod(undefined, ["x"], NOW), fallback);
});

test("CSV cells never become spreadsheet formulas, and quote separators", () => {
  assert.equal(csvCell("=HYPERLINK(\"x\")"), `"'=HYPERLINK(""x"")"`);
  assert.equal(csvCell("-1+2"), "'-1+2");
  assert.equal(csvCell("a,b"), '"a,b"');
  assert.equal(csvCell(null), "");
  assert.equal(csvCell(42.5), "42.5");
});

test("CSV has a header and one line per incident", () => {
  const csv = toCsv([inc("inc_1", 60, null, null)]);
  const lines = csv.trimEnd().split("\r\n");
  assert.equal(lines.length, 2);
  assert.match(lines[0]!, /^incident_id,opened_at_utc,type,state/);
  assert.equal(lines[1], "inc_1,2026-12-01T08:00:00Z,road_crash,closed,victim,1,60,,");
});
