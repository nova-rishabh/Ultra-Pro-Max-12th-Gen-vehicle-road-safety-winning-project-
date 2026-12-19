# VehiLink

**A radar sign that warns every driver at a rural crossing, a second sensor that checks whether they slowed, and a low-cost ESP32 box that passes hazard alerts between vehicles without mobile data.** Team T1, Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT). Theme 1: Safer speeds on rural roads and highways.

> **What is real and what is simulated.** Every result below comes from a SUMO simulation of a real road (NH-503 near Una, Himachal Pradesh, from OpenStreetMap) with **placeholder traffic**, or from a radio model. We filmed no road footage, and no hardware has been built: the ESP32 firmware compiles (PlatformIO, ESP32 DevKit) but is untested on boards. Driver response to the sign is an assumption taken from published studies, and every chart says so. The design we build to is [docs/FINAL_PLAN.md](docs/FINAL_PLAN.md).

## 1. Theme and problem

India recorded 1,77,175 road deaths in 2024. Over-speeding was linked to 70.28% of them, and 70.8% happened in rural areas (MoRTH, *Road Accidents in India 2024*, Tables 3.1 and 7.1). At a village crossing, a car at 55 km/h leaves pedestrians and two-wheeler riders far less time than one at 40. Rural roads rarely have speed cameras. They also lack any record of how fast traffic really is at a given crossing. WHO publishes both reported and modelled road deaths for India (153,972 reported, 216,618 estimated, 2021). This project adds what neither figure has: site-level speed and warning data. Sources: [docs/SOURCES.md](docs/SOURCES.md).

## 2. Solution overview

Three parts. They measure and warn. They do not fine anyone, read FASTags or identify drivers.

| Part | What it does | Needs anything in the car? |
|---|---|---|
| **A. Radar sign unit** | A 24 GHz radar measures each approaching vehicle 40 m before the sign. Over the limit, the sign lights at once with the driver's speed and "SLOW DOWN". | No. Works with zero equipped vehicles |
| **B. Recheck unit** | A second radar 250 m on, at the crossing, measures speed again. It compares sign-on and sign-off periods over all vehicles to show whether the warning worked. | No |
| **C. ESP32 retrofit box** | Vehicles without a V2V radio swap short hazard alerts over ESP-NOW: an oncoming vehicle at a blind bend, a slow vehicle in fog, a hazard ahead. No router, no SIM. The firmware receives and shows every alert type; so far only a manual "hazard ahead" button sends one. | A box costing about ₹606 in parts |

India's draft rule (3 Aug 2026) fits V2V radios in newly made vehicles from 1 Oct 2028, at 5.875 to 5.925 GHz. Parts A and B help every vehicle on the road today. Part C covers the vehicles that will never get a factory radio.

## 3. How it works

**Sign (A).** The sign unit's radar measures each vehicle once, at a line 40 m before the sign. The first reading over the limit lights the sign for 4 s; there is no three-strikes rule. The unit also sends a Medium-priority speed advisory to the next unit over LoRa (SX1262, 866 MHz). Code: `velink/unit.py` (stretch role), firmware `firmware/sign/`.

**Recheck (B).** The recheck unit measures every vehicle at the crossing. The main result uses all vehicles: crossing-speed statistics in sign-on windows against sign-off windows, alternating every 10 minutes, with readings in the first 60 s after a switch left out. The share above the limit is vehicles above the limit divided by vehicles with a valid crossing reading. Readings missed by the radar are reported beside it. A second result tracks individual slowdown, but only for vehicles matched with confidence between the two units by arrival time. Ambiguous and unmatched vehicles are counted separately. Code: `velink/match.py` (`sign_windows`, `window_of`, `crossing_stats`), `sim/scoring.py` (`score_crossing`, `score_recheck`).

**Alerts (C and between signs).** Every alert has a type, a priority, a sender ID (random per trip, never a plate), a created time, an expiry time, a sequence number and a small payload. It encodes to 14 to 46 bytes ([docs/TRD.md](docs/TRD.md) section 13). Four priorities: **Highest** for an oncoming vehicle at a blind bend; **High** for a slower vehicle in fog or a hazard ahead; **Medium** for a speed advisory; **Low** for statistics. Receivers drop expired and repeated alerts. A missing or stale alert means "no information", never "all clear". Senders queue by priority. Code: `velink/messages.py` (`Alert`, `Receiver`, `TxQueue`), the same bytes in `firmware/common/alert.h`.

```
  traffic ──►  [A] radar sign  ──── 250 m ────►  [B] recheck at the crossing
               warns at once                    measures every vehicle
                    │  LoRa 866 MHz, 1% duty cycle      │
                    └─────────── speed advisory ────────┘
  vehicles with the ESP32 box  ◄── ESP-NOW alerts (Highest / High / Medium / Low) ──►
```

## 4. Setup and run

**You need:** Git, Python 3.11 or newer (tested on 3.11; every pinned package has wheels for 3.11 to 3.14), and about 2 GB of disk (SUMO is a 1.4 GB pip download). Optional: Node.js 18 or newer for the phone checks and the animation, PlatformIO for the firmware, FFmpeg for the replay video. Run every command from the repository root. Tested from a fresh clone on Linux (Arch, Python 3.11, 19 Dec) and on Windows 11 (Python 3.11, Node 24, checked by Rishabh on 18 Dec).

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

This runs the tests, re-runs every experiment in section 6, checks that the regenerated CSVs match the ones in `results/`, and builds the results site in `site/`. It ends with a summary and `RESULT: PASS`. Expected: pytest `210 passed, 1 skipped`, node `22 pass` (skipped without Node), every experiment `PASS`, and `results match the repository: PASS (identical)`. The charts (`results/*.png`) may differ by a few pixels of font smoothing; the numbers do not. Add `--quick` for tests and the site only (about 20 s), or `--firmware` to compile the ESP32 firmware as well.

**Or step by step**, each writing the files named in section 6:

```bash
pytest                                    # 210 passed, 1 skipped, about 20 s
node --test phone/rules.test.mjs          # 22 pass; give the file, Node 24 on Windows will not take a folder
python sim/experiments.py crossing        # results/crossing.csv, crossing.png (about 25 s)
python sim/experiments.py recheck         # results/recheck.csv, recheck.png (about 7 s)
python sim/experiments.py crossing_rain   # results/crossing_rain.csv, crossing_rain.png (about 40 s)
python sim/experiments.py bend            # results/bend.csv, bend.png (about 15 s)
python sim/radio_load.py                  # results/radio_load.csv, lora_budget.csv, radio_load.png (about 90 s)
python dashboard/static_site.py           # site/index.html, the results site (open it in a browser)
```

**Without SUMO** (for example an Intel Mac, which has no SUMO wheel): `pip install -r requirements-core.txt`, then `python scripts/reproduce.py`. The SUMO tests and experiments are reported as skipped (pytest `196 passed, 15 skipped`), the results site is built from the committed CSVs in `results/`, and the radio-load model still runs, since it needs no SUMO. Under 2 minutes in all.

**More to look at:**
- One simulation run: `python sim/run.py --scenario village --seed 1 --minutes 10 --set crossing.enabled=true --set stretch.units=2 --set fastag.read_p=0.0 --set crossing.sign=always` (under a second; output in `sim/out/`; the same command works in bash, PowerShell and cmd).
- Interactive dashboard: `streamlit run dashboard/app.py`, then open http://localhost:8501.
- Crossing simulator data and animation: `python sim/simulator_data.py` (writes `simulator/data.js`) and `python sim/animation_data.py` (writes `animation/assets/sim.js`); both regenerate the committed files exactly. Open `simulator/index.html` in a browser.
- Crossing animation video (Node.js, downloads HyperFrames 0.10.43 and a headless Chrome on first use, about 1 minute): `cd animation && npm run render`, which writes `animation/renders/vehilink_crossing_simulation.mp4`; the next `python dashboard/static_site.py` puts it on the site.
- Crossing replay video (needs FFmpeg, about 3 minutes): `python sim/replay_video.py` writes `results/crossing_replay.mp4`.
- Firmware (compiles; untested on boards): `pio run -d firmware/retrofit` and `pio run -d firmware/sign` with [PlatformIO](https://platformio.org). The first build downloads the ESP32 toolchain; after that each takes about 15 s.

**If something fails:** `ImportError: libFOX...` means an unpinned `sumo-data` was installed; run `pip install -r requirements.txt` again in a fresh venv. On macOS, SUMO's pip wheel needs Apple Silicon and macOS 15 or newer; otherwise use the no-SUMO path above. Python 3.10 or older fails (the code reads TOML with `tomllib`).

## 5. Data and components

**Data.** Road shape: OpenStreetMap, NH-503 south-east of Una (village crossing) and NH-5 at Kharaban (blind bend), ODbL. Traffic volumes and speeds: **placeholder values** in `sim/scenarios/traffic.toml`, not measured. Driver response: 30% of warned drivers slow to 90 to 100% of the limit, chosen so mean speed falls about 3 km/h, the low end of the 2 to 4 mph that speed feedback signs achieve in the NHTSA meta-analysis (DOT HS 813 170-A, 2021). Every assumption is in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md). `road-video/` holds the speed-from-video tool a pilot would use to replace the placeholder traffic. It has been tested only on synthetic video, never on real road footage.

**Components** (prices seen 18 Dec 2026; full list, wiring and the bench-test steps in [hardware/README.md](hardware/README.md)):

| Part | Price (INR) | Source |
|---|---|---|
| ESP32 38-pin DevKit | 412 | Robocraze |
| 0.96" SSD1306 OLED | 167 | Robocraze |
| Active buzzer module | 27 | Robocraze |
| NEO-6M GNSS (optional) | 286 | Robocraze |
| HLK-LD2451 24 GHz radar | 876 incl. GST | Hubtronics |
| Waveshare Core1262-HF, SX1262 LoRa | 775 (out of stock) | Robocraze |
| P10 red LED panel 32 x 16 | 590 incl. GST | Hubtronics |
| 5 W 12 V solar panel | 759 | Quartz Components |
| 12 V 1.3 Ah battery | 727 | Robocraze |

Priced parts: retrofit box ₹606 (₹892 with GNSS); sign unit ₹4,139; recheck unit ₹3,549. Enclosures, mounting, the charge controller, calibration and upkeep are not priced yet.

**Radio rules.** We use 865 to 867 MHz under DoT G.S.R. 853(E) (10 Dec 2021, gazette copy on thc.nic.in). Neither of its two closest rows fits our 125 kHz single-channel LoRa cleanly:

- Table I, Non-Specific Short Range Devices, 865-868 MHz: "25 mW e.r.p." | "Duty cycle limit : 1%" | "FHSS; Maximum occupied bandwidth ≤ 50 kHz for 58 or more hop channels". Our LoRa does not hop and is wider than 50 kHz.
- Table II, Tracking, Tracing and Data Acquisition Devices, 865-868 MHz: "500 mW e.r.p." | "Adaptive Power Control (APC) required and the following Duty Cycle restrictions: Duty cycle ≤ 10% for network access points; ≤ 2.5% otherwise" | "≤ 200 kHz". Its note covers "actuators (controlling devices such as street or traffic lights, etc.)", which fits a sign unit better, but it requires adaptive power control and our firmware has none.

We keep 1% as our own limit (the stricter of the two) and transmit at 14 dBm. Which row applies, and adding adaptive power control, must be settled before a pilot.

## 6. Results

All results are **simulation results**. The traffic results use ten seeds of 60 minutes each. Ranges are the lowest and highest seed. The traffic is a placeholder, so the numbers show what the system measures under the stated assumptions. They are not a forecast for NH-503.

**Crossing replay, same traffic twice** (`results/crossing.csv`, `crossing.png`). Each seed is run twice with identical arrivals, and the in-car receivers are set to zero:

| | Posted limit only | Radar sign on |
|---|---|---|
| Share above the 40 km/h limit at the crossing | 77.3% (74.2 to 80.4) | 53.7% (50.0 to 58.7) |
| Mean crossing speed | 46.9 km/h | 43.5 km/h |
| 85th-percentile speed | 56.4 km/h | 53.4 km/h |
| Valid readings / eligible vehicles | 730 / 769 per run (95%) | 95% |

The share with the sign on depends on the assumed driver response. With 20% of warned drivers slowing it is 62.3%; with 50% it is 39.8%. The recheck sensor's figure stays within 4 points of the true share in every case, so the measurement holds even when the response is uncertain.

**This drop is larger than published signs achieve.** The response rate is tuned to the published fall in mean speed (about 3 km/h), but in the model every driver who responds slows all the way to 90 to 100% of the limit. So the share above the limit falls by about 30% (77.3% to 53.7%), while Hallmark's 22 curve sites saw the share 5 mph or more over fall by 12 to 20% at the start of the curve and 20 to 28% at its centre (Iowa State, 2014). Read the sign-on share as optimistic.

![Crossing replay](results/crossing.png)

**Recheck by windows** (`results/recheck.csv`). One run per seed alternates the sign on and off. All vehicles: share above the limit 53.3% in sign-on windows (49.0 to 60.2) against 78.6% in sign-off windows (75.3 to 81.7). Mean speed 43.2 against 47.3 km/h. **Individual matching is weak**, which is why it is only the secondary result. In sign-on windows the units averaged 156 confident matches, 132 ambiguous and 42 unmatched per run. Of the confident matches, 57 (37%) joined two different vehicles: drivers who slow down arrive later than their first speed predicts. Off windows: 179 confident, 14% wrong.

**Load, priorities and duty cycle** (`results/radio_load.csv`, `radio_load.png`; Angad sir's questions). Radio model, 5 seeds of 30 simulated seconds per setting. Short event alerts fit easily. With 500 vehicles in range on one channel, 99.9% of Highest-priority alerts arrive in time without priorities, with a 95th-percentile delay of 115 ms. With priority queuing they all arrive, 95% within 12 ms. Splitting vehicles over 3 channels brings that to 6 ms. The channel model has a catch: a vehicle hears only vehicles on its own channel, so this works only if each channel serves a local group, for example one direction of travel. Continuous 10 Hz position broadcasting breaks the channel. At 500 vehicles, first come first served, only 0.6% of Highest-priority alerts get through. Priorities raise that to 62% (95% within 1.6 s), and priorities plus 3 channels to 99.4%, but then only a third of Low-priority messages arrive. Our time-slot scheme gives each vehicle one random slot out of 200, and it did worse than contention: 79% of Highest-priority alerts at 500 vehicles. Between sign units, a 16-byte alert takes 51 ms on air at SF7, so the 1% limit allows 699 alerts an hour. At SF12 it takes 1.32 s, allowing 27 (`results/lora_budget.csv`).

![Radio load](results/radio_load.png)

**Where it fails.**
- **Rain** (`results/crossing_rain.csv`). The radar's detection rate is an assumption: 95% in clear weather, 80% in heavy rain, 60% as a worst case. At 80% only 79% of vehicles get a crossing reading, and warnings fall from 577 to 483 per hour. The sign-on share above the limit rises from 53.7% to 57.2%. At 60%, readings fall to 60% and the share is 62.0%.
- **Radar range at a blind bend** (`results/bend.csv`, a separate case). With no in-car receivers, 67% of drivers in an encounter are warned in time with a 70 m radar range, 79% at 100 m and 90% at 150 m. Our 70 m figure comes from users' reports for the HLK-LD2451, not our own measurement.
- **Rural road layout.** NH-503 is divided, so the model has one direction of traffic and no overtaking, parked vehicles or cattle. Pedestrians are not modelled.
- **Placeholder traffic and driver response.** Neither is measured. A real pilot must measure both (`road-video/`).
- **Radio rule not settled:** no adaptive power control yet (Table II requires it), and our LoRa does not hop as Table I expects. See Radio rules in section 5.
- **Untested:** night (the radar does not need light, but no test was run), real radio range, real ESP32 boards, the LD2451's serial protocol (the sign firmware reads a stand-in text format), and any crash effect. We claim no crash reduction: the demo measures warning delivery and crossing speeds.

## 7. Demo and pitch links

- Results site (static copy of the dashboard, with the crossing animation): https://vehilink.vercel.app
- Interactive crossing simulator: replays 16 SUMO vehicles (sign off, and on at 20/30/50% driver response), with driver view, side-by-side compare, radar faults, rain, hazard relay, and a priorities and radio-load panel from `results/`. https://vehilink.vercel.app/simulator/ (also embedded on the results site). Source: `simulator/index.html`, data from `python sim/simulator_data.py`
- Crossing animation: `animation/` (HyperFrames). Rebuild with `python sim/animation_data.py`, then `npx hyperframes render` in `animation/`
- 2-minute video: [TBD, link after the final cut on Sun 20 Dec]
- [Pitch deck (PDF, 10 slides)](docs/VehiLink_Standalone.pdf) · [Editable PowerPoint](docs/VehiLink_Standalone.pptx)
- Design and plan: [docs/FINAL_PLAN.md](docs/FINAL_PLAN.md), [docs/TRD.md](docs/TRD.md), [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md), [docs/SOURCES.md](docs/SOURCES.md)

## 8. Team

Team T1: **Rishabh** (lead, review, Unstop entry), **Shaurya** (code, simulation, results), **Aaryav** (deck, video edit). Guided by Angad sir.

Credits: SUMO (Eclipse, EPL-2.0), OpenStreetMap contributors (ODbL), NumPy, Matplotlib, pandas, Streamlit, pydeck, pytest, PlatformIO, Arduino core for ESP32, Adafruit SSD1306 and GFX, RadioLib and TM1637Display. Versions and licences: [docs/SOURCES.md](docs/SOURCES.md).
