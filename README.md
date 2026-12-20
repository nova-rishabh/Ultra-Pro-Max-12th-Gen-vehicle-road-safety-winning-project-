# Skorpel

**Safer speeds at rural crossings, without asking drivers to buy anything.**

A radar sign warns every driver who is too fast. A second sensor at the crossing checks whether they slowed. An optional ₹606 ESP32 box passes hazard alerts between vehicles, with no mobile network.

[Live site](https://vehilink.vercel.app) · [Simulator](https://vehilink.vercel.app/simulator/) · [Pitch deck](docs/VehiLink_Standalone.pdf) · [Video](https://drive.google.com/file/d/15LxfsAzl_u7Yl4yNeAMduxSMJtxZqdxk/view?usp=sharing) · [Wiring](hardware/README.md#wiring) · [Pilot plan](docs/PILOT.md)

Team T1 · Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT) · Theme 1: Safer speeds on rural roads and highways

![Crossing replay: with the radar sign on, the share of vehicles above the 40 km/h limit falls from 77% to 54% in simulation](results/crossing.png)

<sub>Simulation of NH-503 near Una, Himachal Pradesh, with placeholder traffic. Driver response to the sign is an assumption; this drop is larger than published signs achieve (section 6).</sub>

> **What is real and what is simulated.** Two ESP32 boards running bench sketches [delivered 300 of 300 alerts](results/README.md) over a direct link at an unmeasured distance. The full firmware compiles but remains untested on boards, and the complete units remain unbuilt. The traffic results come from SUMO simulations of OpenStreetMap roads with **placeholder traffic** and an assumed driver response. We filmed no road footage. A separate radio model estimates delivery under load. See [the project plan](docs/FINAL_PLAN.md).

## 1. Theme and problem

**Theme 1: Safer speeds on rural roads and highways.**

India recorded 1,77,175 road deaths in 2024. Over-speeding was linked to 70.28% of them. 70.8% happened in rural areas (MoRTH, *Road Accidents in India 2024*, Tables 3.1 and 7.1).

At a village crossing, a car at 55 km/h leaves pedestrians and two-wheeler riders far less time than one at 40. Rural roads rarely have speed cameras. Nobody records how fast traffic really is at a given crossing.

WHO publishes both reported and modelled road deaths for India: 153,972 reported and 216,618 estimated for 2021. This project adds what neither figure has: site-level speed and warning data. Sources: [docs/SOURCES.md](docs/SOURCES.md).

## 2. Solution overview and end users

Three parts. They measure and warn. They do not fine anyone, read FASTags or identify drivers.

| Part | What it does | Needs anything in the vehicle? |
|---|---|---|
| **A. Radar sign** | A 24 GHz radar measures each approaching vehicle 40 m before the sign. Over the limit, the sign lights at once with "SLOW DOWN" and, when the reading can only belong to that driver, their speed. | No. Works with zero equipped vehicles |
| **B. Recheck unit** | A second radar measures speed at the crossing, 210 m after the sign in the model. It compares sign-on and sign-off periods over all vehicles, to show whether the warning worked. | No |
| **C. ESP32 retrofit box** | Vehicles without a V2V radio swap short hazard alerts over ESP-NOW: an oncoming vehicle at a blind bend, a slow vehicle in fog, a hazard ahead. No router, no SIM. Today the firmware receives and shows every alert type; only a manual "hazard ahead" button sends one. Not yet safe to rely on (section 6). | A box costing about ₹606 in parts |

**Who it is for.**
- **Pedestrians, cyclists and two-wheeler riders** at village crossings on highways, who bear the risk of fast traffic.
- **Drivers** of every vehicle on the road, warned with no device and no cost.
- **Road authorities** (PWD, NHAI), who get speed data per site and a way to check whether a sign is working.
- **Owners of older vehicles**, who can fit the retrofit box.

**Why now.** India's draft rule (3 Aug 2026) fits V2V radios in newly made vehicles from 1 Oct 2028, at 5.875 to 5.925 GHz. Parts A and B help every vehicle on the road today. Part C covers vehicles that will never get a factory radio.

## 3. How it works

```
  traffic ──►  [A] radar sign  ──── 210 m ────►  [B] crossing measurement line
               warns at once                    measures every vehicle
                    │  LoRa 866 MHz, 1% duty cycle      │
                    └─────────── speed advisory ────────┘
  vehicles with the ESP32 box  ◄── ESP-NOW alerts (Highest / High / Medium / Low) ──►
```

**Sign (A).** The radar measures each vehicle once, at a line 40 m before the sign. The first reading over the limit lights the sign for 4 s. There is no three-strikes rule. The LD2451 has no target IDs, so the firmware tracks every vehicle itself; a compliant vehicle does not stop the sign from warning a speeder right behind it. The unit also sends a Medium-priority speed advisory to the next unit over LoRa (SX1262, 866 MHz).
Code: `velink/unit.py` (stretch role). Firmware: `firmware/sign/`.

**Recheck (B).** The recheck unit measures every vehicle at the crossing. The sign switches on and off every 10 minutes. Readings in the first 60 s after a switch are left out. The main result compares crossing speeds in sign-on and sign-off windows over all vehicles. The share above the limit is vehicles above the limit divided by vehicles with a valid reading; missed readings are reported beside it. A secondary result tracks individual slowdown, only for vehicles matched with confidence by arrival time. Ambiguous and unmatched vehicles are counted apart.
Code: `velink/match.py` (`sign_windows`, `window_of`, `crossing_stats`), `sim/scoring.py` (`score_crossing`, `score_recheck`).

**Alerts (C, and between signs).** Every alert has a type, a priority, a sender ID (random per trip, never a plate), a created time, an expiry time, a sequence number and a small payload. It encodes to 14 to 46 bytes ([docs/TRD.md](docs/TRD.md) section 13). Location-bound alerts also carry where they apply (`velink.messages.Place`).

| Priority | Used for |
|---|---|
| **Highest** | Oncoming vehicle at a blind bend |
| **High** | Slower vehicle ahead in fog, or a hazard ahead |
| **Medium** | Speed advisory from a sign unit |
| **Low** | Statistics and logs |

Receivers drop expired and repeated alerts. A missing or stale alert means "no information", never "all clear". Senders queue by priority.
Code: `velink/messages.py` (`Alert`, `Receiver`, `TxQueue`). The same bytes in `firmware/common/alert.h`.

**Components.** Simulation: SUMO on OpenStreetMap roads (`sim/`). Core logic: pure Python (`velink/`). Firmware: ESP32 with PlatformIO (`firmware/`). Results site and interactive simulator: `dashboard/static_site.py`, `simulator/`. Wiring diagrams: [hardware/wiring_retrofit.svg](hardware/wiring_retrofit.svg), [hardware/wiring_sign.svg](hardware/wiring_sign.svg) (design, not yet built).

## 4. Setup and run

**You need:** Git, Python 3.11 or newer (tested on 3.11; every pinned package has wheels for 3.11 to 3.14), and about 2 GB of disk (SUMO is a 1.4 GB pip download). Optional: Node.js 18 or newer for the phone checks and the animation, PlatformIO for the firmware, FFmpeg for the replay video. Run every command from the repository root. Tested from a fresh clone on Linux (Arch, Python 3.11, 19 Dec) and on Windows 11 (Python 3.11, Node 24, checked by Rishabh on 18 Dec).

**From a source ZIP:** Extract all files and open `simulator/index.html` for the offline demo. For a full numerical comparison, clone the repo and check out the exact commit used for the submitted ZIP with `git checkout --detach <submission-commit>` before running the steps below. The ZIP has no Git metadata, so it cannot run the full comparison.

**1. Install** (about 3 minutes, mostly the SUMO download):

```bash
git clone https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project-.git vehilink
cd vehilink
python -m venv .venv                   # Windows: py -3.11 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate   (or call .venv\Scripts\python directly)
pip install -r requirements.txt
```

**2. Run everything** (4 minutes on a 12-thread laptop; longer on fewer cores):

```bash
python scripts/reproduce.py
```

This runs the tests, reruns the simulations and builds the results site in `site/`. Git checks `results/*.csv`, `simulator/data.js` and `animation/assets/sim.js` against the checkout. A clean comparison prints `PASS (identical)`. Changed, deleted or new data files trigger `RESULT: FAIL` and exit code 1. The script lists the affected paths. If Git cannot verify the files, the run also fails. PNG charts are excluded because font rendering can vary.

Use `--quick` for tests and the site only (about 20 s). A quick pass skips regeneration and comparison. Add `--firmware` to compile the ESP32 firmware as well. To verify measured delivery, [rescore the recorded bench logs](results/README.md#verify-the-counts) separately.

**Or step by step**, each writing the files named in section 6:

```bash
pytest                                    # run the Python tests
node --test phone/rules.test.mjs          # 22 pass; give the file, Node 24 on Windows will not take a folder
python sim/experiments.py crossing        # results/crossing.csv, crossing.png (about 25 s)
python sim/experiments.py recheck         # results/recheck.csv, recheck.png (about 7 s)
python sim/experiments.py rebound         # results/rebound.csv: responders who speed up again
python sim/experiments.py crossing_rain   # results/crossing_rain.csv, crossing_rain.png (about 40 s)
python sim/experiments.py bend            # results/bend.csv, bend.png (about 15 s)
python sim/radio_load.py                  # results/radio_load.csv, lora_budget.csv, radio_load.png (about 90 s)
python dashboard/static_site.py           # site/index.html, the results site (open it in a browser)
```

**Without SUMO** (for example an Intel Mac, which has no SUMO wheel): `pip install -r requirements-core.txt`, then `python scripts/reproduce.py`. The SUMO tests and experiments are reported as skipped, the results site is built from the committed CSVs in `results/`, and the radio-load model still runs, since it needs no SUMO. Under 2 minutes in all.

**More to look at:**
- One simulation run: `python sim/run.py --scenario village --seed 1 --minutes 10 --set crossing.enabled=true --set stretch.units=2 --set fastag.read_p=0.0 --set crossing.sign=always` (under a second; output in `sim/out/`; the same command works in bash, PowerShell and cmd).
- Interactive dashboard: `streamlit run dashboard/app.py`, then open http://localhost:8501.
- Crossing simulator data and animation: `python sim/simulator_data.py` (writes `simulator/data.js`) and `python sim/animation_data.py` (writes `animation/assets/sim.js`); both regenerate the committed files exactly. Open `simulator/index.html` in a browser.
- Crossing animation video (Node.js, downloads HyperFrames 0.10.43 and a headless Chrome on first use, about 1 minute): `cd animation && npm run render`, which writes `animation/renders/vehilink_crossing_simulation.mp4`; the next `python dashboard/static_site.py` puts it on the site.
- Crossing replay video (needs FFmpeg, about 3 minutes): `python sim/replay_video.py` writes `results/crossing_replay.mp4`.
- Firmware (compiles; untested on boards, though a two-board bench test of the alert format passed with bench sketches, see `results/README.md`): `pio run -d firmware/retrofit` and `pio run -d firmware/sign` with [PlatformIO](https://platformio.org). The first build downloads the ESP32 toolchain; after that each takes about 15 s.

**If something fails:** `ImportError: libFOX...` means an unpinned `sumo-data` was installed; run `pip install -r requirements.txt` again in a fresh venv. On macOS, SUMO's pip wheel needs Apple Silicon and macOS 15 or newer; otherwise use the no-SUMO path above. Python 3.10 or older fails (the code reads TOML with `tomllib`).

## 5. Data and components

**Data.**

| Input | Source | Measured? |
|---|---|---|
| Road shape | OpenStreetMap (ODbL): NH-503 south-east of Una (village crossing), NH-5 at Kharaban (blind bend) | Real road geometry |
| Traffic volume and speeds | `sim/scenarios/traffic.toml` | **Placeholder**, not measured |
| Driver response to the sign | 30% of warned drivers slow to 90 to 100% of the limit, so mean speed falls about 3 km/h: the low end of the 2 to 4 mph in the NHTSA meta-analysis (DOT HS 813 170-A, 2021) | Assumption |
| Radar range and detection | 70 m from users' reports for the HLK-LD2451 (Hi-Link lists up to 100 m); 95% detection in clear weather, 80% in heavy rain | Assumption |

Every assumption is in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md). `road-video/` holds the speed-from-video tool a pilot would use to replace the placeholder traffic. It has been tested only on synthetic video, never on real road footage.

**Components.** Prices seen on 18 Dec 2026 at Indian retail shops; the solar panel and display revised on 19 Dec. Full list, wiring and the bench-test steps: [hardware/README.md](hardware/README.md).

| Part | Price (INR) | Source |
|---|---:|---|
| ESP32 38-pin DevKit | 412 | Robocraze |
| 0.96" SSD1306 OLED | 167 | Robocraze |
| Active buzzer module | 27 | Robocraze |
| NEO-6M GNSS (optional) | 286 | Robocraze |
| HLK-LD2451 24 GHz radar | 876 incl. GST | Hubtronics |
| Waveshare Core1262-HF, SX1262 LoRa | 775 (out of stock) | Robocraze |
| 4 x P10 red LED panel 32 x 16 (2 x 2 array, 320 mm digits) | 2,360 incl. GST | Hubtronics |
| 20 W 12 V solar panel | 1,439 incl. taxes | Moglix |
| 12 V battery, at least 10 Ah | not checked | |

| Unit | Priced parts |
|---|---:|
| Retrofit box (with GNSS) | ₹606 (₹892) |
| Radar sign unit, without battery | ₹5,862 |
| Recheck unit, without battery | ₹3,502 |
| One crossing (sign + recheck), before batteries | ₹9,364 |

Enclosures, mounting, the battery, the charge controller, the 12 V to 5 V converter, calibration and upkeep are not priced yet.

**Revised after the 19 Dec design review** ([hardware/README.md](hardware/README.md)):
- **Power.** A 5 W panel (15 Wh a day at 4 sun hours and 75% efficiency) did not cover the radar, ESP32 and LoRa receiver (15.6 to 18.6 Wh a day) before any display. The units now use 20 W and a larger battery, to be finalised after a 24-hour load measurement.
- **Display.** One P10 module gives 160 mm digits, legible to about 58 m; a 2 x 2 array gives 320 mm digits, legible to about 115 m (30 ft per inch of letter height). Reading time is still set by the 40 m measurement line: 2.4 s at 60 km/h.
- **Radar.** The LD2451 has no target IDs, so the sign firmware tracks every vehicle itself and measures each once. The RFbeam K-MD7 (8 tracked targets, cars typically at 150 m) is the longer-range option, price not checked.

**Hardware design files.** [Retrofit wiring](hardware/wiring_retrofit.svg) and [sign unit wiring](hardware/wiring_sign.svg), drawn from the pin numbers in the firmware (**design, not yet built**). Firmware: [firmware/](firmware). No build photos are available. Only the two-board bench setup has been tested.

**Pilot plan.** Approvals, site choice, randomised sign-on and sign-off blocks, the primary metric and cost per site (what is priced and what is not): [docs/PILOT.md](docs/PILOT.md).

**Radio rules.** We use 865 to 867 MHz under DoT G.S.R. 853(E) (10 Dec 2021, gazette copy on thc.nic.in). Neither of its two closest rows fits our 125 kHz single-channel LoRa cleanly:

- Table I, Non-Specific Short Range Devices, 865-868 MHz: "25 mW e.r.p." | "Duty cycle limit : 1%" | "FHSS; Maximum occupied bandwidth ≤ 50 kHz for 58 or more hop channels". Our LoRa does not hop and is wider than 50 kHz.
- Table II, Tracking, Tracing and Data Acquisition Devices, 865-868 MHz: "500 mW e.r.p." | "Adaptive Power Control (APC) required and the following Duty Cycle restrictions: Duty cycle ≤ 10% for network access points; ≤ 2.5% otherwise" | "≤ 200 kHz". Its note covers "actuators (controlling devices such as street or traffic lights, etc.)", which fits a sign unit better, but it requires adaptive power control and our firmware has none.

We keep 1% as our own limit (the stricter of the two) and transmit at 14 dBm. Which row applies, and adding adaptive power control, must be settled before a pilot. Equipment approval is a separate question: confirm with WPC whether the radar and LoRa units need type approval or can use self-declaration, and agree fixed roadside use with the road authority, before anything transmits or is installed.

## 6. Results, conditions and limitations

All results are **simulation results**, except one bench measurement of the alert radio (next subsection). The traffic results use ten seeds of 60 minutes each; ranges are the lowest and highest seed. The traffic is a placeholder, so the numbers show what the system measures under the stated assumptions. They are not a forecast for NH-503.

### ESP-NOW bench test: 300 of 300 alerts delivered

`results/README.md`, `results/VehiLink_Three_Run_Results.csv`, sender and receiver logs. On 19 Dec 2026 an ESP32 DevKit broadcast the project's 14-byte hazard alert (`firmware/common/alert.h`) to an ESP32-C3 in three runs of 100: automatic at 1 Mb/s, automatic in long-range mode (250 kb/s), and BOOT-button presses at 1 Mb/s. The receiver accepted all 300 unique alerts, with zero duplicates and zero queue drops.

| Run | Sent | Received | Missed |
|---|---:|---:|---:|
| Automatic, standard 1 Mb/s | 100 | 100 | 0 |
| Automatic, long range 250 kb/s | 100 | 100 | 0 |
| BOOT button, standard 1 Mb/s | 100 | 100 | 0 |
| **Total** | **300** | **300** | **0** |

This used two bench sketches, not the full retrofit or sign firmware, and the full units are not built yet. The boards were close together at an unmeasured distance, so it says nothing about 250 m range, in-car use, latency, relaying or driver response.

### Crossing replay: the same traffic twice

`results/crossing.csv`, `crossing.png`. Each seed runs twice with identical arrivals. No vehicle carries any equipment.

| | Posted limit only | Radar sign on |
|---|---:|---:|
| Share above the 40 km/h limit | 77.3% (74.2 to 80.4) | **53.7%** (50.0 to 58.7) |
| Mean crossing speed | 46.9 km/h | 43.5 km/h |
| 85th-percentile speed | 56.4 km/h | 53.4 km/h |
| Valid readings / eligible vehicles | 730 / 769 per run (95%) | 95% |

**Where the crossing is.** The crossing in the model is B's measurement line, 210 m after the sign: the sign stands at 250 m, B measures at 460 m and B's pole stands 40 m past the crossing with its radar facing approaching traffic. So B measures speed where people cross. At a real site, map where people actually cross first, then place B's pole 40 m beyond that path ([docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md)).

**Whose number is on the sign.** Drivers in both lanes see one board. The sign shows a speed only when that vehicle is alone in the measurement zone and no other driver's number is still showing; otherwise it shows "Slow down" with no number (the firmware shows "----"). In the central runs 55% of warnings are generic for this reason (`generic_share` in `results/crossing.csv`). The model assumes a generic warning has the same effect as a number; that is untested.

**The sign-on share depends on the assumed driver response.** With 20% of warned drivers slowing it is 62.3%; with 50% it is 39.8%. The recheck sensor's figure stays within 3.6 points of the true share in every case. The measurement holds even when the response is uncertain.

**This drop is larger than published signs achieve.** The response rate is tuned to the published fall in mean speed (about 3 km/h). But in the model every driver who responds slows all the way to 90 to 100% of the limit. So the share above the limit falls by about 30% (77.3% to 53.7%). Hallmark's 22 curve sites saw the share 5 mph or more over fall by 12 to 20% at the start of the curve and 20 to 28% at its centre (Iowa State, 2014). Read the sign-on share as optimistic.

### What if drivers speed up again?

`results/rebound.csv`, `python sim/experiments.py rebound`. In the central model a driver who responds keeps the lower speed to the end of the road. If instead their old maximum comes back some time after the warning, the effect at the crossing shrinks or disappears:

| Sign | Share above 40 at the crossing | Mean | 85th percentile |
|---|---:|---:|---:|
| Off | 77.3% | 46.9 km/h | 56.4 km/h |
| On, lower speed kept (central) | 53.7% | 43.5 km/h | 53.4 km/h |
| On, old speed back after 23 s | 66.5% | 44.5 km/h | 53.6 km/h |
| On, old speed back after 20 s | 77.3% | 46.5 km/h | 55.0 km/h |
| On, old speed back after 16 s | 77.3% | 46.9 km/h | 56.4 km/h |
| On, old speed back after 8 s | 77.5% | 47.0 km/h | 56.6 km/h |

At a steady 40 km/h, the 250 m from A’s speed-check line to the crossing takes 22.5 s. In this simulation, allowing warned drivers to regain their old speed after 20 s erased the difference in the share over the limit. NHTSA found the downstream effect of speed feedback signs smaller than at the sign. The release times are stress tests, not forecasts: the benefit at the crossing depends on how long drivers stay slow, which only a field study can measure.

### Recheck by windows

`results/recheck.csv`. One run per seed switches the sign on and off.

| All vehicles | Sign-off windows | Sign-on windows |
|---|---:|---:|
| Share above the limit | 78.6% (75.3 to 81.7) | 53.3% (49.0 to 60.2) |
| Mean crossing speed | 47.3 km/h | 43.2 km/h |

**Individual matching is weak, so no impact claim uses it.** Drivers who slow down arrive later than their first speed predicts, so the matcher lets a warned vehicle arrive as late as a drive at 36 km/h would take (`match.warned_floor_kmh`); a slowed driver and the vehicle behind then tie and count as ambiguous instead of as a wrong pair. The scorer checks a pair by the sign reading's time and speed, not by time alone.

| Per run | Sign-off windows | Sign-on windows |
|---|---:|---:|
| Confident matches | 179 | 99 |
| Ambiguous | 138 | 225 |
| Unmatched | 14 | 6 |
| Confident matches joining two different vehicles | 13.9% | 17.8% (36.7% with the old fixed window) |

### What the radio carries

The sign and the recheck unit log every pass locally; the logs are compared offline (`crossing.reports_over_radio = false`), so pass reports never use LoRa. LoRa carries only the 16-byte speed advisory, one per warning: 577 an hour in the central runs (`advisories_per_hour` in `results/crossing.csv`), inside the 699 an hour our 1% limit allows at SF7. At SF8 the budget is 388 an hour, so the firmware would skip advisories once the hour's airtime is used; the sign still lights.

### Load, priorities and duty cycle

Each setting uses five 30-second runs. The model allows up to two blind broadcasts per alert. An alert counts once if a copy finishes without a collision before expiry. An urgent interruption preserves the earlier alert’s copy count and success status. A clean transmission does not establish receipt. See [the results](results/radio_load.csv) and [assumptions](docs/ASSUMPTIONS.md).

| Urgent alerts with 500 vehicles | Mean success rate | Mean p95 delay on success |
|---|---:|---:|
| Short alerts, one channel, no priorities | 84.0% | 44 ms |
| Short alerts, priority queuing | 82.4% | 5 ms |
| Short alerts, priorities + 3 channels | 97.7% | 5 ms |
| Short alerts, priorities + random time slots (1 of 200) | 76.9% | 0.88 s |
| 10 Hz position beacons, no priorities | under 0.1% | |
| 10 Hz beacons + priorities + 3 channels | 10.9% | |

On one channel, priority cut the average 95th-percentile delay from 44 to 5 ms among successful alerts. The success rate fell from 84.0% to 82.4%. Both columns average run-level results. Sending ten position updates per second per vehicle crowded out urgent alerts. A vehicle hears only its own channel, so channels work only if each serves a local group, for example one direction of travel.

Between sign units, a 16-byte alert takes 51 ms on air at SF7, so our chosen 1% airtime budget allows 699 alerts an hour. At SF12 it takes 1.32 s, allowing 27 (`results/lora_budget.csv`).

![Radio load](results/radio_load.png)

### How these numbers can mislead

Wrong outcome measures, selective radar misses, time imbalance between sign states, mixed exposure, coverage gaps and small calibration offsets can all produce a reassuring result. The checks needed before trusting a field result, and a five-stage study from site diagnosis to persistence, are in [docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md).

### Where it fails

| Condition | What happens | Evidence |
|---|---|---|
| **Rain** | Radar detection is an assumption: 95% clear, 80% heavy rain, 60% worst case. At 80%, only 79% of vehicles get a crossing reading, warnings fall from 577 to 483 per hour, and the sign-on share above the limit rises from 53.7% to 57.2%. At 60%, readings fall to 60% and the share is 62.0%. | `results/crossing_rain.csv` |
| **Blind bend, radar range** | A separate case; the risk is a pair of opposing vehicles. Both drivers warned in time: 37.4% of encounters at 70 m range, 59.9% at 100 m, 81.3% at 150 m (only one: 60.0%, 38.1%, 17.8%; neither: 2.6%, 1.9%, 0.9%; 5,750 pairs per range). Per driver: 67%, 79%, 90%. "In time" means lit 2.5 s before the blind zone; at 50 km/h a 2.5 s reaction covers 34.7 m, so it may still be too late to stop. Hi-Link lists up to 100 m for the LD2451; 150 m needs a sensor such as the K-MD7. The bend stays out of the first public trial. | `results/bend.csv` |
| **Drivers speed up again** | If the old speed comes back within about 20 s of the warning, the effect at the crossing disappears (table above). | `results/rebound.csv` |
| **Rural road layout** | NH-503 is divided, so the model has one direction of traffic and no overtaking, parked vehicles or cattle. Pedestrians are not modelled. | `sim/` |
| **Placeholder inputs** | Traffic and driver response are not measured. A pilot must measure both (`road-video/`). | `docs/ASSUMPTIONS.md` |
| **Hazard alerts between cars (C)** | Not safe to trust yet; details below. | `velink/messages.py`, `firmware/retrofit/` |
| **Radio rule** | No adaptive power control yet (Table II requires it), and our LoRa does not hop as Table I expects. | Section 5 |
| **Night** | Untested. The radar does not need light, but no test was run. | |
| **Hardware** | A two-board bench test of the alert format passed (300/300, bench sketches, not the full box firmware); the full units are not built yet. Untested: real radio range, the full firmware on real ESP32 boards, the LD2451's serial protocol (the sign firmware reads a stand-in text format; its multi-target tracker is tested on a PC only), the 2 x 2 P10 display (the firmware drives a TM1637 stand-in), the units' real power draw. | `firmware/` |
| **Crashes** | We claim no crash reduction. The demo measures warning delivery and crossing speeds. | |

**Hazard alerts between cars (C).** Each location-bound alert carries where it applies (position, heading, and whether position and time come from GNSS, `velink.messages.Place`), and a receiver sounds the buzzer only for an alert near, ahead and in its own direction of travel (`relevance`, 500 m and 45° by default). The retrofit box has no GNSS code yet, so every alert it shows is marked as an unverified report and never beeps. Still open: alerts are not authenticated (a random trip ID and sequence number prove nothing, and a stuck button or a fake sender looks the same), there is no replay protection or per-sender rate limit, and the ESP-NOW source address is visible. The ₹606 box has no LoRa receiver, so a sign's advisory cannot reach it without extra hardware, and India's proposed factory C-V2X radio is a third, incompatible path. Test C off public roads: time from hazard to display, which drivers it reached, nuisance alarms per hour.

## 7. Demo and pitch links

| What | Link |
|---|---|
| Live results site (static copy of the dashboard, with the crossing animation) | https://vehilink.vercel.app |
| Interactive crossing simulator (also embedded on the site) | https://vehilink.vercel.app/simulator/ |
| 2-minute video | [Google Drive](https://drive.google.com/file/d/15LxfsAzl_u7Yl4yNeAMduxSMJtxZqdxk/view?usp=sharing) |
| Pitch deck, 10 slides | [PDF](docs/VehiLink_Pitch.pdf) · [PowerPoint with speaker notes](docs/VehiLink_Pitch.pptx) · rebuild with `python deck/build.py` (figures traced in `deck/numbers.csv`) |
| Illustrated standalone deck, 10 slides | [PDF](docs/VehiLink_Standalone.pdf) · [PowerPoint](docs/VehiLink_Standalone.pptx) |
| Aaryav's V3 kit and box guide (separate branches) | [V3 kit: `vehilink-lr-v3`](https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project-/tree/vehilink-lr-v3) · [Box guide: `docs/vehilink-box-guide`](https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project-/tree/docs/vehilink-box-guide) |
| Wiring diagrams | [Retrofit box](hardware/wiring_retrofit.svg) · [Sign unit](hardware/wiring_sign.svg) (design, not yet built) |
| Pilot plan | [docs/PILOT.md](docs/PILOT.md) |
| Design and plan | [FINAL_PLAN](docs/FINAL_PLAN.md) · [TRD](docs/TRD.md) · [ASSUMPTIONS](docs/ASSUMPTIONS.md) · [SOURCES](docs/SOURCES.md) |

The simulator replays 16 SUMO vehicles (sign off, and on at 20, 30 and 50% driver response). It has a driver view, side-by-side compare, radar faults, rain, a hazard relay, and a priorities and radio-load panel from `results/`. Source: `simulator/index.html`; data from `python sim/simulator_data.py`. The crossing animation is in `animation/` (HyperFrames): rebuild with `python sim/animation_data.py`, then `npm run render` in `animation/`.

## 8. Team contributions

Team T1. Guided by Angad sir.

| Member | Contribution |
|---|---|
| **Rishabh** | Project lead, video and submission (Unstop entry) |
| **Shaurya** | Code, simulation, results |
| **Aaryav** | Idea, pitch deck and the 300/300 ESP32 bench test |

**Credits.** SUMO (Eclipse, EPL-2.0), OpenStreetMap contributors (ODbL), NumPy, Matplotlib, pandas, Streamlit, Altair, pydeck, pytest, PlatformIO, Arduino core for ESP32, Adafruit SSD1306 and GFX, RadioLib and TM1637Display. Versions and licences: [docs/SOURCES.md](docs/SOURCES.md).
