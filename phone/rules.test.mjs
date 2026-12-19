// The phone's copy of the in-car rules must give velink's answers for every case in cases.json.
// Run: node --test phone/rules.test.mjs   (tests/test_phone.py runs it too when node is installed)
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SpeedCheck, followCheck, WARNINGS_FOR_INCIDENT } from "./rules.js";

const cases = JSON.parse(readFileSync(new URL("./cases.json", import.meta.url), "utf8"));
const settings = {
  limitKmh: cases.config.limit_kmh,
  intervalS: cases.config.warning_interval_s,
  cooldownS: cases.config.cooldown_s,
};
const near = (a, b) => (a === null || b === null ? a === b : Math.abs(a - b) < 1e-6);

test("three warnings make an incident, as in velink", () => {
  assert.equal(WARNINGS_FOR_INCIDENT, cases.config.warnings_for_incident);
});

for (const drive of [...cases.drives, ...cases.edge_drives]) {
  test(`speed check: ${drive.name}`, () => {
    const car = new SpeedCheck(drive.vehicle, settings);
    drive.samples.forEach(([t, kmh], i) => {
      const got = car.sample(t, kmh);
      const want = drive.expected[i];
      assert.equal(got.warning, want.warning, `warning at ${t} s`);
      assert.equal(got.incident ? got.incident.label : null, want.incident, `incident at ${t} s`);
      assert.ok(near(car.cooldownLeft(t), want.cooldown_left_s), `cooldown at ${t} s`);
    });
  });
}

for (const c of cases.fog) {
  test(`fog check: ${c.name}`, () => {
    const got = followCheck(c.me, c.other, c.now, cases.config.fog_max_age_s, cases.config.fog_warn_within_s);
    const want = c.expected;
    assert.equal(got.status, want.status);
    assert.equal(got.alert, want.alert);
    const finite = (x) => (Number.isFinite(x) ? x : null);
    assert.ok(near(finite(got.gapM), want.gap_m), "gap");
    assert.ok(near(finite(got.closingMs), want.closing_ms), "closing speed");
    assert.ok(near(finite(got.timeToCloseS), want.time_to_close_s), "time to close");
  });
}

test("speed check rejects bad input, as velink does", () => {
  const car = new SpeedCheck("A", settings);
  assert.throws(() => car.sample(-1, 50));
  assert.throws(() => car.sample(0, -5));
  assert.throws(() => car.sample(0, NaN));
  car.sample(5, 50);
  assert.throws(() => car.sample(4, 50), /monotone/);
  assert.throws(() => new SpeedCheck("A", { ...settings, intervalS: 0 }));
});

test("fog check rejects a bad age limit, as velink does", () => {
  const me = cases.fog[0].me;
  assert.throws(() => followCheck(me, null, 0, 0, 10));
});
