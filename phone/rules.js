// The two in-car rules the phone demo runs, copied from velink so the phone shows what the car's
// own VehiLink software would decide. Keep in step with:
//   SpeedCheck  <- velink/relay.py  Onboard.sample and cooldown_left (deck pages 5 to 8)
//   followCheck <- velink/fog.py    follow_check (deck page 2)
// phone/rules.test.mjs checks both against phone/cases.json, which velink itself writes.
// Not copied: report copies between cars, roadside receipts and the toll reader. A phone has no
// V2V radio, so those stay in the simulation.

export const WARNINGS_FOR_INCIDENT = 3; // velink/rules.py CHAIN_LENGTH
export const SLOWER_VEHICLE_AHEAD = "Slower vehicle ahead.";
const EPS = 1e-9;

const isNonNegative = (x) => Number.isFinite(x) && x >= 0;

export class SpeedCheck {
  // settings: { limitKmh, intervalS, cooldownS }, from config/default.toml via cases.json.
  constructor(vehicle, settings) {
    const { limitKmh, intervalS, cooldownS } = settings;
    if (![limitKmh, intervalS, cooldownS].every((x) => Number.isFinite(x) && x > 0)) {
      throw new Error("Expected a positive finite limit, check interval and cooldown");
    }
    this.vehicle = vehicle;
    this.limitKmh = limitKmh;
    this.intervalS = intervalS;
    this.cooldownS = cooldownS;
    this.lastSample = -1;
    this.nextCheck = null;
    this.eligibleAt = 0;
    this.finished = false; // a full run of warnings waits for a return to the limit
    this.warnings = [];
    this.incidents = [];
  }

  // One speed reading. Returns { warning, incident }: the warning number (0 for none) and any new
  // incident. Readings between checks are ignored. A run finishing inside the cooldown is dropped.
  sample(t, speedKmh) {
    if (!isNonNegative(t) || !isNonNegative(speedKmh) || t < this.lastSample) {
      throw new Error("Expected non-negative finite speed and monotone time");
    }
    const none = { warning: 0, incident: null };
    if (t === this.lastSample || (this.nextCheck !== null && t < this.nextCheck - EPS)) return none;
    this.lastSample = t;
    this.nextCheck = t + this.intervalS;
    if (!(speedKmh > this.limitKmh)) {
      this.warnings = [];
      this.finished = false;
      return none;
    }
    if (this.finished) return none;

    this.warnings = [...this.warnings, { t, speedKmh }];
    const warning = this.warnings.length;
    if (warning < WARNINGS_FOR_INCIDENT) return { warning, incident: null };
    this.finished = true;
    if (t < this.eligibleAt) return { warning, incident: null };
    const label = `${this.vehicle}-${String(this.incidents.length + 1).padStart(3, "0")}`;
    const incident = Object.freeze({ label, times: this.warnings.map((w) => w.t), speeds: this.warnings.map((w) => w.speedKmh) });
    this.incidents = [...this.incidents, incident];
    this.eligibleAt = t + this.cooldownS;
    return { warning, incident };
  }

  // Seconds until this vehicle may have another incident.
  cooldownLeft(t) {
    return Math.max(0, this.eligibleAt - t);
  }
}

// Beacons are { vid, t, road, pos_m, speed_kmh, direction }, like velink.fog.Beacon.
// Returns { status, alert, gapM, closingMs, timeToCloseS }. status is warn, watch, not_relevant or
// no_info. A missing or stale message gives no_info, never an all-clear.
export function followCheck(me, other, now, maxAgeS, warnWithinS) {
  if (!(Number.isFinite(maxAgeS) && maxAgeS > 0 && Number.isFinite(warnWithinS) && warnWithinS > 0)) {
    throw new Error("Expected a positive message age limit and warning time");
  }
  const result = (status, gapM = Infinity, closingMs = 0, timeToCloseS = Infinity) => ({
    status, alert: status === "warn" ? SLOWER_VEHICLE_AHEAD : null, gapM, closingMs, timeToCloseS,
  });
  if (other === null || other === undefined || now - other.t > maxAgeS || other.t > now) return result("no_info");
  if (other.road !== me.road || other.direction !== me.direction) return result("not_relevant");
  const otherPos = other.pos_m + other.direction * (other.speed_kmh / 3.6) * (now - other.t);
  const myPos = me.pos_m + me.direction * (me.speed_kmh / 3.6) * (now - me.t);
  const gap = me.direction * (otherPos - myPos);
  if (gap <= 0) return result("not_relevant");
  const closing = (me.speed_kmh - other.speed_kmh) / 3.6;
  if (closing <= 0) return result("watch", gap, closing);
  const toClose = gap / closing;
  return result(toClose <= warnWithinS ? "warn" : "watch", gap, closing, toClose);
}
