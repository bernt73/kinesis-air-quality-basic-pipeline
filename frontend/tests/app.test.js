"use strict";
const assert = require("node:assert");
const test = require("node:test");
const app = require("../app.js");

test("prettifyCity inserts spaces before internal capitals", () => {
  assert.strictEqual(app.prettifyCity("NewYork"), "New York");
  assert.strictEqual(app.prettifyCity("SanFrancisco"), "San Francisco");
  assert.strictEqual(app.prettifyCity("Tokyo"), "Tokyo");
  assert.strictEqual(app.prettifyCity(""), "");
});

test("pm25Level applies WHO 3-tier thresholds at boundaries", () => {
  assert.strictEqual(app.pm25Level(0), "green");      // a real 0 reading is healthy, not missing
  assert.strictEqual(app.pm25Level(15), "green");     // boundary inclusive
  assert.strictEqual(app.pm25Level(15.1), "amber");
  assert.strictEqual(app.pm25Level(35), "amber");     // boundary inclusive
  assert.strictEqual(app.pm25Level(35.1), "red");
  assert.strictEqual(app.pm25Level(null), "none");
});

test("paramLevel only colours µg/m³ readings with a known threshold", () => {
  assert.strictEqual(app.paramLevel("pm25", 10, "µg/m³"), "green");
  // NO2 reported in ppm has no µg/m³ comparison -> neutral, never mis-coloured
  assert.strictEqual(app.paramLevel("no2", 0.02, "ppm"), "none");
  // unknown parameter -> neutral
  assert.strictEqual(app.paramLevel("co", 0.3, "µg/m³"), "none");
});

test("cardModel extracts pm25 and computes level, handling missing data", () => {
  const m = app.cardModel("Tokyo", {
    location_name: "Chuo-ku Shinkawa",
    country: "JP",
    parameters: { pm25: { value: 12.4, unit: "µg/m³", measured_at: "2026-06-05T11:55:00Z" } },
  });
  assert.strictEqual(m.city, "Tokyo");
  assert.strictEqual(m.pm25, 12.4);
  assert.strictEqual(m.level, "green");
  assert.strictEqual(m.stationName, "Chuo-ku Shinkawa");

  const empty = app.cardModel("London", { location_name: "X", country: "GB", parameters: {} });
  assert.strictEqual(empty.pm25, null);
  assert.strictEqual(empty.level, "none");
});
