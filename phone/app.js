// Phone demo screens. The decisions come from rules.js; this file only shows them.
// Every number comes from cases.json, which phone/make_cases.py writes from config/default.toml.
import { SpeedCheck, followCheck, WARNINGS_FOR_INCIDENT } from "./rules.js";

const $ = (id) => document.getElementById(id);
const PLAYBACK_RATES = [1, 5, 20]; // screen speed-up only; the rules see the scripted times
const FOG_FRAME_S = 0.5; // screen refresh of the fog demo; vehicle messages still come once a second
let cases = null;
let stopCurrent = () => {};

// ---------- display helpers ----------

const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// state: calm, warn, incident, cleared, fog, fog-warn or no-info. The display's colour follows it.
function show(state, title, sub = "") {
  $("display").dataset.state = state;
  $("state-title").textContent = title;
  $("state-sub").textContent = sub;
}

function log(t, text) {
  const item = document.createElement("li");
  const time = document.createElement("time");
  time.textContent = clock(t);
  item.append(time, text);
  $("log").append(item);
  $("log").scrollTop = $("log").scrollHeight;
}

let audio = null;
function beep(freq = 880, ms = 180) {
  try {
    audio = audio || new AudioContext();
    const osc = audio.createOscillator();
    const gain = audio.createGain();
    osc.frequency.value = freq;
    gain.gain.value = 0.12;
    osc.connect(gain).connect(audio.destination);
    osc.start();
    osc.stop(audio.currentTime + ms / 1000);
  } catch {
    // No sound on this browser; the screen still shows the warning.
  }
}

function resetScreen(source) {
  $("log").replaceChildren();
  $("clock").textContent = "00:00";
  $("source").textContent = source;
  $("meta-left").textContent = "";
  $("meta-right").textContent = "";
  [1, 2, 3].forEach((k) => $(`d${k}`).classList.remove("on"));
  $("dots-label").textContent = `0 of ${WARNINGS_FOR_INCIDENT} warnings`;
}

// ---------- speed check (replayed drive and live GPS) ----------

function speedScreen(vehicle, settings) {
  const car = new SpeedCheck(vehicle, settings);
  $("limit").textContent = String(settings.limitKmh);
  const draw = (t, kmh) => {
    $("clock").textContent = clock(t);
    $("speed").textContent = String(Math.round(kmh));
    const n = car.warnings.length;
    [1, 2, 3].forEach((k) => $(`d${k}`).classList.toggle("on", k <= n));
    $("dots-label").textContent = `${n} of ${WARNINGS_FOR_INCIDENT} warnings`;
    $("meta-left").textContent = car.nextCheck === null ? "" : `Next check in ${Math.max(0, Math.ceil(car.nextCheck - t))} s`;
    const left = car.cooldownLeft(t);
    $("meta-right").textContent = left > 0 ? `Cooldown ${clock(left)}` : "";
  };
  const step = (t, kmh) => {
    const before = { checkedAt: car.lastSample, warnings: car.warnings.length };
    const { warning, incident } = car.sample(t, kmh);
    const checked = car.lastSample !== before.checkedAt;
    const speed = Math.round(kmh);
    const limit = settings.limitKmh;
    if (incident) {
      show("incident", `Incident ${incident.label} recorded`,
        `Three checks over the limit: ${incident.speeds.join(", ")} km/h. Kept on this car; up to ${cases.config.max_carriers} passing cars carry copies to the toll reader.`);
      log(t, `Incident ${incident.label} recorded`);
      beep(440, 400);
    } else if (warning === WARNINGS_FOR_INCIDENT) {
      show("warn", "Slow down", `Third warning, but the cooldown has ${clock(car.cooldownLeft(t))} left, so no new record.`);
      log(t, `Warning ${warning} at ${speed} km/h, inside the cooldown: no record`);
      beep();
    } else if (warning > 0) {
      show("warn", "Slow down", `${speed} km/h in a ${limit} km/h zone. Warning ${warning} of ${WARNINGS_FOR_INCIDENT}.`);
      log(t, `Warning ${warning} at ${speed} km/h`);
      beep();
    } else if (checked && before.warnings > 0 && car.warnings.length === 0) {
      show("cleared", "Back under the limit", `${speed} km/h. Warnings cleared.`);
      log(t, `${speed} km/h: warnings cleared`);
    } else if (checked && kmh > limit) {
      show("warn", "Still over the limit", "A new record needs a return to the limit, then three fresh warnings.");
    } else if (checked) {
      show("calm", "Within the limit", `${speed} km/h in a ${limit} km/h zone.`);
    }
    draw(t, kmh);
  };
  return { step, draw };
}

function settingsFrom(config, limitKmh = config.limit_kmh) {
  return { limitKmh, intervalS: config.warning_interval_s, cooldownS: config.cooldown_s };
}

// ---------- replayed drive ----------

function setupDrive() {
  const select = $("drive");
  cases.drives.forEach((d, i) => {
    const option = document.createElement("option");
    option.value = String(i);
    option.textContent = `${d.title} (page ${d.page})`;
    select.append(option);
  });
  let rate = PLAYBACK_RATES[0];
  let timer = null;
  let index = 0;
  let screen = null;
  const drive = () => cases.drives[Number(select.value)];
  const tickMs = () => (cases.config.gps_step_s * 1000) / rate;
  const pause = () => {
    clearInterval(timer);
    timer = null;
    $("play").textContent = index > 0 && index < drive().samples.length ? "Resume" : "Play";
  };
  const restart = () => {
    clearInterval(timer);
    timer = null;
    index = 0;
    $("play").textContent = "Play";
    resetScreen("Replay");
    screen = speedScreen(drive().vehicle, settingsFrom(cases.config));
    const [t, kmh] = drive().samples[0];
    screen.draw(t, kmh);
    show("calm", "Ready", `${drive().title}. The speed is checked every ${cases.config.warning_interval_s} s.`);
  };
  const tick = () => {
    const samples = drive().samples;
    if (index >= samples.length) {
      clearInterval(timer);
      timer = null;
      $("play").textContent = "Play again";
      log(samples[samples.length - 1][0], "End of drive");
      return;
    }
    const [t, kmh] = samples[index];
    screen.step(t, kmh);
    index += 1;
  };
  const play = () => {
    if (timer) return pause();
    if (index >= drive().samples.length) restart();
    timer = setInterval(tick, tickMs());
    $("play").textContent = "Pause";
    tick();
  };
  $("play").onclick = play;
  $("restart").onclick = restart;
  select.onchange = restart;
  $("rate").onclick = () => {
    rate = PLAYBACK_RATES[(PLAYBACK_RATES.indexOf(rate) + 1) % PLAYBACK_RATES.length];
    $("rate").textContent = `${rate}×`;
    if (timer) {
      clearInterval(timer);
      timer = setInterval(tick, tickMs());
    }
  };
  return { show: restart, stop: pause };
}

// ---------- fog ----------

function setupFog() {
  const c = cases.config;
  const closingMs = (c.fog_me_kmh - c.fog_ahead_kmh) / 3.6;
  const endS = (c.fog_start_gap_m - c.fog_end_gap_m) / closingMs;
  let timer = null;
  let t = 0;
  let lastBeacon = null;
  let wasWarning = false;
  const dropButton = $("fog-drop");
  const dropping = () => dropButton.getAttribute("aria-pressed") === "true";
  $("fog-intro").textContent = `This car, at ${c.fog_me_kmh} km/h, follows one at ${c.fog_ahead_kmh} km/h in fog. Neither is over the ${c.limit_kmh} km/h limit, but the gap shrinks every second.`;
  const pause = () => {
    clearInterval(timer);
    timer = null;
    $("fog-play").textContent = t > 0 && t < endS ? "Resume" : "Play";
  };
  const draw = () => {
    const me = { vid: "me", t, road: "r", pos_m: (c.fog_me_kmh / 3.6) * t, speed_kmh: c.fog_me_kmh, direction: 1 };
    const check = followCheck(me, lastBeacon, t, c.fog_max_age_s, c.fog_warn_within_s);
    const known = Number.isFinite(check.gapM);
    $("clock").textContent = clock(t);
    $("fog-gap").textContent = known ? String(Math.round(check.gapM)) : "?";
    $("fog-unit").textContent = known ? "metres to the car ahead" : "no signal from the car ahead";
    const trueGap = c.fog_start_gap_m - closingMs * t;
    $("fog-ahead").style.top = `${12 + (1 - trueGap / c.fog_start_gap_m) * 58}%`;
    $("fog-ahead").classList.toggle("unseen", !known);
    $("meta-left").textContent = `${c.fog_me_kmh} behind ${c.fog_ahead_kmh} km/h`;
    $("meta-right").textContent = Number.isFinite(check.timeToCloseS) ? `Gap closes in ${check.timeToCloseS.toFixed(1)} s` : "";
    if (check.status === "warn") {
      show("fog-warn", check.alert, `The gap closes in ${check.timeToCloseS.toFixed(1)} s. This alert sounds at once: no warnings count, no record.`);
      if (!wasWarning) {
        log(t, `Slower vehicle ahead: ${check.gapM.toFixed(0)} m, closes in ${check.timeToCloseS.toFixed(1)} s`);
        beep(660, 300);
      }
    } else if (check.status === "watch") {
      show("fog", "Car ahead, slower", Number.isFinite(check.timeToCloseS)
        ? `The alert comes when the gap would close within ${c.fog_warn_within_s} s.` : "The gap is not closing.");
    } else if (check.status === "no_info") {
      show("no-info", "No signal from the car ahead", "A missing message never means the road is clear.");
      if (wasWarning) log(t, "Signal lost: no information, not an all-clear");
    }
    wasWarning = check.status === "warn";
  };
  const tick = () => {
    if (!dropping() && Number.isInteger(t)) {
      lastBeacon = { vid: "ahead", t, road: "r", pos_m: c.fog_start_gap_m + (c.fog_ahead_kmh / 3.6) * t, speed_kmh: c.fog_ahead_kmh, direction: 1 };
    }
    draw();
    if (t >= endS - 1e-9) {
      clearInterval(timer);
      timer = null;
      $("fog-play").textContent = "Play again";
      log(t, "End: the driver has slowed down");
      return;
    }
    t = Math.round((t + FOG_FRAME_S) * 10) / 10;
  };
  const restart = () => {
    clearInterval(timer);
    timer = null;
    t = 0;
    lastBeacon = null;
    wasWarning = false;
    $("fog-play").textContent = "Play";
    resetScreen("Replay");
    tick();
    show("fog", "Ready", `${c.fog_start_gap_m} m behind a slower car, in fog.`);
  };
  $("fog-play").onclick = () => {
    if (timer) return pause();
    if (t >= endS - 1e-9) restart();
    timer = setInterval(tick, FOG_FRAME_S * 1000);
    $("fog-play").textContent = "Pause";
  };
  $("fog-restart").onclick = restart;
  dropButton.onclick = () => {
    const lose = !dropping();
    dropButton.setAttribute("aria-pressed", String(lose));
    dropButton.textContent = lose ? "Restore signal" : "Lose signal";
    log(t, lose ? "Signal lost" : "Signal back");
  };
  return { show: restart, stop: pause };
}

// ---------- live GPS ----------

function setupLive() {
  let running = false;
  let watch = null;
  let wakeLock = null;
  const status = (text) => { $("live-status").textContent = text; };
  const canLocate = () => "geolocation" in navigator && window.isSecureContext;
  // The browser drops the wake lock whenever the page is hidden; ask again when it comes back.
  const keepAwake = async () => {
    try { wakeLock = (await navigator.wakeLock?.request("screen")) ?? null; } catch { wakeLock = null; }
    if (!running) wakeLock?.release().catch(() => {}); // stopped while waiting for the lock
  };
  document.addEventListener("visibilitychange", () => {
    if (running && document.visibilityState === "visible") keepAwake();
  });
  const stop = () => {
    running = false;
    if (watch !== null) navigator.geolocation.clearWatch(watch);
    watch = null;
    wakeLock?.release().catch(() => {});
    wakeLock = null;
    $("live-start").disabled = !canLocate();
    $("live-stop").disabled = true;
    $("live-limit").disabled = false;
  };
  const start = () => {
    const limit = Number($("live-limit").value);
    if (!(Number.isFinite(limit) && limit > 0)) return status("Enter a speed limit above 0.");
    resetScreen("Live GPS");
    const screen = speedScreen("A", settingsFrom(cases.config, limit));
    let t0 = null;
    let lastT = -1;
    $("live-start").disabled = true;
    $("live-stop").disabled = false;
    $("live-limit").disabled = true;
    show("calm", "Waiting for GPS speed", "The speed appears once the phone is moving.");
    running = true;
    keepAwake();
    watch = navigator.geolocation.watchPosition(
      (pos) => {
        if (!running) return;
        if (pos.coords.speed === null || !Number.isFinite(pos.coords.speed)) return status("GPS has a position but no speed yet.");
        t0 = t0 ?? pos.timestamp;
        const t = (pos.timestamp - t0) / 1000;
        if (t < lastT) return;
        lastT = t;
        screen.step(t, Math.max(0, pos.coords.speed * 3.6));
        status(`GPS accuracy about ${Math.round(pos.coords.accuracy)} m.`);
      },
      (err) => {
        status(err.code === err.PERMISSION_DENIED ? "Location was refused. Allow it for this site in the browser settings, then press Start GPS." : `GPS error: ${err.message}`);
        stop();
      },
      { enableHighAccuracy: true, maximumAge: 0, timeout: 30000 },
    );
  };
  if (!canLocate()) {
    $("live-start").disabled = true;
    status("Live GPS needs an https page (GitHub Pages) or localhost. The other two modes work anywhere.");
  }
  $("live-start").onclick = start;
  $("live-stop").onclick = stop;
  return {
    show: () => {
      resetScreen("Live GPS");
      $("limit").textContent = $("live-limit").value;
      $("speed").textContent = "–";
      show("calm", "Ready to drive", `Set a test limit below your normal speed, then press Start GPS. The speed is checked every ${cases.config.warning_interval_s} s.`);
    },
    stop,
  };
}

// ---------- modes and full screen ----------

function setupModes(screens) {
  const tabs = { drive: "tab-drive", fog: "tab-fog", live: "tab-live" };
  const open = (name) => {
    stopCurrent();
    Object.entries(tabs).forEach(([key, id]) => {
      $(id).setAttribute("aria-selected", String(key === name));
      $(`pane-${key}`).hidden = key !== name;
    });
    $("speed-view").hidden = name === "fog";
    $("fog-view").hidden = name !== "fog";
    $("run").hidden = name === "fog";
    stopCurrent = screens[name].stop;
    screens[name].show();
  };
  Object.entries(tabs).forEach(([key, id]) => { $(id).onclick = () => open(key); });
  open("drive");
}

function setupFullScreen() {
  const button = $("full");
  const set = (on) => {
    $("app").classList.toggle("full", on);
    button.setAttribute("aria-pressed", String(on));
    button.textContent = on ? "Exit" : "Full screen";
  };
  button.onclick = async () => {
    const on = !$("app").classList.contains("full");
    set(on);
    try {
      if (on) await document.documentElement.requestFullscreen?.();
      else if (document.fullscreenElement) await document.exitFullscreen();
    } catch {
      // The browser refused real full screen; the display still fills the page.
    }
  };
  document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement) set(false); });
}

async function main() {
  try {
    const response = await fetch("cases.json");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    cases = await response.json();
  } catch (err) {
    show("incident", "Could not load the drives", `Serve the folder: python -m http.server -d phone (${err.message})`);
    return;
  }
  setupFullScreen();
  setupModes({ drive: setupDrive(), fog: setupFog(), live: setupLive() });
}

main();
