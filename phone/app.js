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

function say(text, sub = "", tone = "") {
  const box = $("message");
  box.className = `message ${tone}`;
  box.textContent = text;
  if (sub) {
    const span = document.createElement("span");
    span.className = "sub";
    span.textContent = sub;
    box.append(span);
  }
}

function log(t, text) {
  const item = document.createElement("li");
  item.textContent = `${clock(t)}  ${text}`;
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
}

// ---------- speed check (scripted drive and live GPS) ----------

function speedScreen(vehicle, settings) {
  const car = new SpeedCheck(vehicle, settings);
  $("limit").textContent = String(settings.limitKmh);
  const show = (t, kmh) => {
    $("clock").textContent = clock(t);
    $("speed").firstChild.textContent = String(Math.round(kmh));
    $("speed").classList.toggle("over", kmh > settings.limitKmh);
    const n = car.warnings.length;
    [1, 2, 3].forEach((k) => $(`d${k}`).classList.toggle("on", k <= n));
    $("dots-label").textContent = `${n} of ${WARNINGS_FOR_INCIDENT} warnings`;
    $("meta-left").textContent = car.nextCheck === null ? "" : `next check in ${Math.max(0, Math.ceil(car.nextCheck - t))} s`;
    const left = car.cooldownLeft(t);
    $("meta-right").textContent = left > 0 ? `cooldown ${clock(left)}` : "no cooldown";
  };
  const step = (t, kmh) => {
    const before = { checkedAt: car.lastSample, warnings: car.warnings.length };
    const { warning, incident } = car.sample(t, kmh);
    const checked = car.lastSample !== before.checkedAt;
    const speed = Math.round(kmh);
    if (incident) {
      say(`Incident ${incident.label} recorded`, `${WARNINGS_FOR_INCIDENT} checks over the limit: ${incident.speeds.join(", ")} km/h. Kept on this car. In the simulation, up to ${cases.config.max_carriers} cars carry copies to the toll reader.`, "incident");
      log(t, `incident ${incident.label} recorded`);
      beep(440, 400);
    } else if (warning === WARNINGS_FOR_INCIDENT) {
      say("Third warning inside the cooldown", `No new record. ${clock(car.cooldownLeft(t))} of cooldown left.`, "warn");
      log(t, `warning ${warning} at ${speed} km/h, inside the cooldown: no record`);
      beep();
    } else if (warning > 0) {
      say(`Warning ${warning} of ${WARNINGS_FOR_INCIDENT}: slow down`, `${speed} km/h in a ${settings.limitKmh} km/h zone.`, "warn");
      log(t, `warning ${warning} at ${speed} km/h`);
      beep();
    } else if (checked && before.warnings > 0 && car.warnings.length === 0) {
      say("Back at the limit: warnings cleared", `${speed} km/h. A new record needs three fresh warnings.`, "ok");
      log(t, `${speed} km/h: count cleared`);
    } else if (checked && kmh > settings.limitKmh) {
      say("Still over the limit", "A new record needs a return to the limit and three fresh warnings.", "warn");
    } else if (checked) {
      say("Within the limit", `${speed} km/h.`, "ok");
    }
    show(t, kmh);
  };
  return { step, show };
}

function settingsFrom(config, limitKmh = config.limit_kmh) {
  return { limitKmh, intervalS: config.warning_interval_s, cooldownS: config.cooldown_s };
}

// ---------- scripted drive ----------

function setupDrive() {
  const select = $("drive");
  cases.drives.forEach((d, i) => {
    const option = document.createElement("option");
    option.value = String(i);
    option.textContent = `Page ${d.page}: ${d.title}`;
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
    $("play").textContent = "Play";
  };
  const restart = () => {
    pause();
    index = 0;
    resetScreen("scripted");
    screen = speedScreen(drive().vehicle, settingsFrom(cases.config));
    const [t, kmh] = drive().samples[0];
    screen.show(t, kmh);
    say("Press Play.", `${drive().title}. One GPS reading every ${cases.config.gps_step_s} s, checked every ${cases.config.warning_interval_s} s.`);
  };
  const tick = () => {
    const samples = drive().samples;
    if (index >= samples.length) {
      pause();
      log(samples[samples.length - 1][0], "end of drive");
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
    $("rate").textContent = `×${rate}`;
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
  const pause = () => {
    clearInterval(timer);
    timer = null;
    $("fog-play").textContent = "Play";
  };
  const draw = () => {
    const me = { vid: "me", t, road: "r", pos_m: (c.fog_me_kmh / 3.6) * t, speed_kmh: c.fog_me_kmh, direction: 1 };
    const check = followCheck(me, lastBeacon, t, c.fog_max_age_s, c.fog_warn_within_s);
    const known = Number.isFinite(check.gapM);
    $("clock").textContent = clock(t);
    $("fog-gap").firstChild.textContent = known ? String(Math.round(check.gapM)) : "–";
    $("fog-close").textContent = Number.isFinite(check.timeToCloseS) ? `closes in ${check.timeToCloseS.toFixed(1)} s` : "";
    const ahead = $("fog-ahead");
    ahead.style.left = `${6 + ((c.fog_start_gap_m - closingMs * t) / c.fog_start_gap_m) * 88}%`;
    ahead.classList.toggle("unseen", !known);
    $("meta-left").textContent = `this car ${c.fog_me_kmh} km/h, ahead ${c.fog_ahead_kmh} km/h`;
    $("meta-right").textContent = dropping() ? "messages dropped" : "messages arriving";
    if (check.status === "warn") {
      say(check.alert, "Sounds at once: no three warnings and no record.", "warn");
      if (!wasWarning) {
        log(t, `slower vehicle ahead, ${check.gapM.toFixed(0)} m, closes in ${check.timeToCloseS.toFixed(1)} s`);
        beep(660, 300);
      }
    } else if (check.status === "watch") {
      say("Car ahead", Number.isFinite(check.timeToCloseS) ? `Gap closes in ${check.timeToCloseS.toFixed(1)} s. Alert at ${c.fog_warn_within_s} s.` : "Not closing.", "ok");
    } else if (check.status === "no_info") {
      say("No message from the car ahead", "A missing message never means the road is clear.", "");
      if (wasWarning) log(t, "no message: no information, not an all-clear");
    }
    wasWarning = check.status === "warn";
  };
  const tick = () => {
    if (!dropping() && Number.isInteger(t)) {
      lastBeacon = { vid: "ahead", t, road: "r", pos_m: c.fog_start_gap_m + (c.fog_ahead_kmh / 3.6) * t, speed_kmh: c.fog_ahead_kmh, direction: 1 };
    }
    draw();
    if (t >= endS - 1e-9) {
      pause();
      log(t, "demo ends: the driver has slowed down");
      return;
    }
    t = Math.round((t + FOG_FRAME_S) * 10) / 10;
  };
  const restart = () => {
    pause();
    t = 0;
    lastBeacon = null;
    wasWarning = false;
    resetScreen("scripted");
    tick();
    say("Press Play.", `This car at ${c.fog_me_kmh} km/h, ${c.fog_start_gap_m} m behind one at ${c.fog_ahead_kmh} km/h, in fog.`);
  };
  $("fog-play").onclick = () => {
    if (timer) return pause();
    if (t >= endS - 1e-9) restart();
    timer = setInterval(tick, FOG_FRAME_S * 1000);
    $("fog-play").textContent = "Pause";
  };
  $("fog-restart").onclick = restart;
  dropButton.onclick = () => {
    dropButton.setAttribute("aria-pressed", dropping() ? "false" : "true");
    log(t, dropping() ? "messages dropped" : "messages arriving again");
  };
  return { show: restart, stop: pause };
}

// ---------- live GPS ----------

function setupLive() {
  let running = false;
  let watch = null;
  let wakeLock = null;
  const status = (text) => { $("live-status").textContent = text; };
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
  const canLocate = () => "geolocation" in navigator && window.isSecureContext;
  const start = async () => {
    const limit = Number($("live-limit").value);
    if (!(Number.isFinite(limit) && limit > 0)) return status("Enter a speed limit above 0.");
    resetScreen("live GPS");
    const screen = speedScreen("A", settingsFrom(cases.config, limit));
    let t0 = null;
    let lastT = -1;
    $("live-start").disabled = true;
    $("live-stop").disabled = false;
    $("live-limit").disabled = true;
    say("Waiting for a GPS speed", "Speed appears once the phone is moving.");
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
        status(err.code === err.PERMISSION_DENIED ? "Location permission was refused. Allow it in the browser settings." : `GPS error: ${err.message}`);
        stop();
      },
      { enableHighAccuracy: true, maximumAge: 0, timeout: 30000 },
    );
  };
  if (!canLocate()) {
    $("live-start").disabled = true;
    status("Live GPS needs an https page (GitHub Pages) or localhost. The other two tabs work anywhere.");
  }
  $("live-start").onclick = start;
  $("live-stop").onclick = stop;
  return {
    show: () => {
      resetScreen("live GPS");
      $("limit").textContent = $("live-limit").value;
      $("speed").firstChild.textContent = "–";
      say("Press Start GPS.", `Checks the speed every ${cases.config.warning_interval_s} s against the limit you set.`);
    },
    stop,
  };
}

// ---------- tabs ----------

function setupTabs(screens) {
  const tabs = { drive: "tab-drive", fog: "tab-fog", live: "tab-live" };
  const open = (name) => {
    stopCurrent();
    Object.entries(tabs).forEach(([key, id]) => {
      $(id).setAttribute("aria-selected", String(key === name));
      $(`pane-${key}`).hidden = key !== name;
    });
    $("speed-view").hidden = name === "fog";
    $("fog-view").hidden = name !== "fog";
    stopCurrent = screens[name].stop;
    screens[name].show();
  };
  Object.entries(tabs).forEach(([key, id]) => { $(id).onclick = () => open(key); });
  open("drive");
}

async function main() {
  try {
    const response = await fetch("cases.json");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    cases = await response.json();
  } catch (err) {
    say("Could not load cases.json", `Serve the folder: python -m http.server -d phone (${err.message})`, "incident");
    return;
  }
  setupTabs({ drive: setupDrive(), fog: setupFog(), live: setupLive() });
}

main();
