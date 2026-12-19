import { strict as assert } from "node:assert";
import { test } from "node:test";
import { browserFixSource, distanceM, formatDistance, manualPinAccuracyM } from "./geo";

test("distance between two Cotonou crossroads is about right", () => {
  // 0.01° of latitude is about 1112 m anywhere
  const d = distanceM({ lat: 6.37, lon: 2.4186 }, { lat: 6.38, lon: 2.4186 });
  assert.ok(Math.abs(d - 1112) < 5, String(d));
});

test("distances are rounded to what can be acted on", () => {
  assert.equal(formatDistance(12, "fr"), "10 m");
  assert.equal(formatDistance(1430, "fr"), "1,4 km");
  assert.equal(formatDistance(1430, "en"), "1.4 km");
});

test("a pin placed zoomed out is less precise than zoomed in", () => {
  assert.ok(manualPinAccuracyM(13, 6.37) > 200);
  assert.ok(manualPinAccuracyM(17, 6.37) < 25);
});

test("coarse browser fixes are not sent as GPS", () => {
  assert.equal(browserFixSource(12), "gps");
  assert.equal(browserFixSource(800), "network");
});
