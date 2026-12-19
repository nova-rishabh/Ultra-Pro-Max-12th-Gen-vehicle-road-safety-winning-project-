// Screen capture of the repository's own simulator (simulator/index.html) for the submission video.
//
//   cd animation/submission && npm i --no-save playwright-core && node scripts/capture_simulator.mjs
//
// The page runs on a fake clock (Playwright page.clock), so every capture is a frame-exact,
// repeatable 30 fps recording of what the simulator draws, with no screen recorder. Each shot
// below is a sequence of real clicks on the simulator's own buttons; nothing on the page is
// edited. Output: animation/submission/assets/screens/<shot>.mp4 (1920x1080, h264; *.mp4 is gitignored, so
// run this before rendering). Needs ffmpeg and a Chromium (CHROME env var, or
// Playwright's cached chromium).
import { chromium } from "playwright-core";
import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync, existsSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { homedir } from "node:os";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "..", "..", "..");
const OUT = join(REPO, "animation", "submission", "assets", "screens");
const FPS = 30;
const FRAME_MS = 1000 / FPS;

function findChrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const base = join(homedir(), ".cache", "ms-playwright");
  const dir = existsSync(base) ? readdirSync(base).filter((d) => /^chromium-\d+$/.test(d)).sort().pop() : null;
  if (!dir) throw new Error("No Chromium found: set CHROME to a Chrome or Chromium binary");
  return join(base, dir, "chrome-linux64", "chrome");
}

// Each shot: setup clicks, then `seconds` of frames. `during` runs extra clicks at given seconds.
const SHOTS = [
  { name: "sim_problem", seconds: 9, setup: ["#off", "#driver", "#reset"] },
  { name: "sim_god_on", seconds: 7, setup: ["#god", "#on", "#reset"] },
  { name: "sim_compare", seconds: 8, setup: ["#compare", "#reset"], warm: 6 },
  // The driver view passes the sign in about a second at 1x, so this shot uses the simulator's own 0.5x speed.
  { name: "sim_driver_on", seconds: 6, setup: ["#on", "#driver", "#reset"], select: [["#rate", ".5"]] },
  {
    name: "sim_radio", seconds: 8, setup: ["#god", "#radioBtn"],
    during: [
      [0.0, async (p) => { await p.selectOption("#rlTraffic", "short"); await p.selectOption("#rlSetup", "1"); await p.selectOption("#rlN", "500"); }],
      [3.5, async (p) => { await p.selectOption("#rlTraffic", "beacons"); await p.selectOption("#rlSetup", "0"); }],
      [6.0, async (p) => { await p.selectOption("#rlSetup", "2"); }],
    ],
  },
];

async function shoot(page, shot) {
  const frames = join(OUT, `.frames_${shot.name}`);
  rmSync(frames, { recursive: true, force: true });
  mkdirSync(frames, { recursive: true });
  for (const [sel, value] of shot.select || []) {
    await page.selectOption(sel, value);
    await page.clock.runFor(50);
  }
  for (const sel of shot.setup) {
    await page.click(sel);
    await page.clock.runFor(50);
  }
  // Restart leaves the replay paused: press the simulator's own play button.
  if (shot.play !== false && (await page.getAttribute("#play", "title")) !== "Pause") {
    await page.click("#play");
    await page.clock.runFor(50);
  }
  if (shot.warm) await page.clock.runFor(shot.warm * 1000);  // let traffic reach the sign first
  const during = [...(shot.during || [])];
  const total = Math.round(shot.seconds * FPS);
  for (let i = 0; i < total; i++) {
    while (during.length && during[0][0] * FPS <= i) await during.shift()[1](page);
    await page.screenshot({ path: join(frames, `f${String(i).padStart(5, "0")}.png`) });
    await page.clock.runFor(FRAME_MS);
  }
  const mp4 = join(OUT, `${shot.name}.mp4`);
  execFileSync("ffmpeg", ["-v", "error", "-y", "-framerate", String(FPS), "-i", join(frames, "f%05d.png"),
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "slow", "-g", "30", "-movflags", "+faststart", mp4]);
  rmSync(frames, { recursive: true, force: true });
  console.log(`wrote ${mp4} (${shot.seconds} s)`);
}

const only = process.argv.slice(2);
mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ executablePath: findChrome() });
for (const shot of SHOTS.filter((s) => !only.length || only.includes(s.name))) {
  // A fresh page per shot so every shot starts from the simulator's own initial state.
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await page.clock.install({ time: new Date("2026-12-19T10:00:00Z") });
  await page.goto("file://" + join(REPO, "simulator", "index.html"));
  await page.clock.runFor(1500);
  await shoot(page, shot);
  await page.close();
}
await browser.close();
