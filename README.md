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

Tested on Linux (Arch, Python 3.11) and Windows 11 (Python 3.11, Node 24, fresh clone, checked by Rishabh on 18 Dec). SUMO installs from pip (about 1.4 GB). Run every command from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                             # 210 pass, 1 skipped (Linux, 19 Dec); the phone check needs Node
node --test phone/rules.test.mjs   # 22 pass; give the file, Node 24 on Windows will not take a folder
```

Reproduce every result in section 6 (a few minutes on 12 threads):

```bash
python sim/experiments.py crossing        # results/crossing.csv, crossing.png: same traffic, sign off then on
python sim/experiments.py recheck         # results/recheck.csv, recheck.png: sign-on vs sign-off windows
python sim/experiments.py rebound         # results/rebound.csv: responders who speed up again
python sim/experiments.py crossing_rain   # results/crossing_rain.csv: lower radar detection
python sim/experiments.py bend            # results/bend.csv: blind bend against radar range
python sim/radio_load.py                  # results/radio_load.csv, lora_budget.csv, radio_load.png
```

Rebuild the results site with `python dashboard/static_site.py` (writes `site/`). One run you can look at: `python sim/run.py --scenario village --seed 1 --minutes 10 --set crossing.enabled=true --set stretch.units=2 --set fastag.read_p=0.0 --set 'crossing.sign="always"'`. Dashboard: `streamlit run dashboard/app.py`.

Firmware (compiles; untested on boards): `pio run -d firmware/retrofit` and `pio run -d firmware/sign` with [PlatformIO](https://platformio.org).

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
| 4 x P10 red LED panel 32 x 16 (2 x 2 array, 320 mm digits) | 2,360 incl. GST | Hubtronics |
| 20 W 12 V solar panel | 1,439 incl. taxes | Moglix |
| 12 V battery, at least 10 Ah | not checked | |

Priced parts: retrofit box ₹606 (₹892 with GNSS); sign unit ₹5,862; recheck unit ₹3,502, both without the battery. Enclosures, mounting, the charge controller, calibration and upkeep are not priced yet.

**Revised after the 19 Dec design review** ([hardware/README.md](hardware/README.md)): a 5 W panel (15 Wh a day at 4 sun hours and 75% efficiency) did not cover the radar, ESP32 and LoRa receiver (15.6 to 18.6 Wh a day) before any display, so the units now use 20 W and a larger battery, to be finalised after a 24-hour load measurement. One P10 module gives 160 mm digits, legible to about 58 m; a 2 x 2 array gives 320 mm digits, legible to about 115 m (30 ft per inch of letter height). Reading time is still set by the 40 m measurement line: 2.4 s at 60 km/h. The LD2451 has no target IDs, so the sign firmware tracks every vehicle itself and measures each once; a compliant vehicle no longer stops the sign from warning a speeder right behind it. The RFbeam K-MD7 (8 tracked targets, cars typically at 150 m) is the longer-range option, price not checked.

**Pilot plan.** Approvals, site choice, randomised sign-on and sign-off blocks, the primary metric and cost per site (what is priced and what is not): [docs/PILOT.md](docs/PILOT.md).

**Radio rules.** We use 865 to 867 MHz under DoT G.S.R. 853(E) (10 Dec 2021, gazette copy on thc.nic.in). Neither of its two closest rows fits our 125 kHz single-channel LoRa cleanly:

- Table I, Non-Specific Short Range Devices, 865-868 MHz: "25 mW e.r.p." | "Duty cycle limit : 1%" | "FHSS; Maximum occupied bandwidth ≤ 50 kHz for 58 or more hop channels". Our LoRa does not hop and is wider than 50 kHz.
- Table II, Tracking, Tracing and Data Acquisition Devices, 865-868 MHz: "500 mW e.r.p." | "Adaptive Power Control (APC) required and the following Duty Cycle restrictions: Duty cycle ≤ 10% for network access points; ≤ 2.5% otherwise" | "≤ 200 kHz". Its note covers "actuators (controlling devices such as street or traffic lights, etc.)", which fits a sign unit better, but it requires adaptive power control and our firmware has none.

We keep 1% as our own limit (the stricter of the two) and transmit at 14 dBm. Which row applies, and adding adaptive power control, must be settled before a pilot. Equipment approval is a separate question: confirm with WPC whether the radar and LoRa units need type approval or can use self-declaration, and agree fixed roadside use with the road authority, before anything transmits or is installed.

## 6. Results

All results are **simulation results**. The traffic results use ten seeds of 60 minutes each. Ranges are the lowest and highest seed. The traffic is a placeholder, so the numbers show what the system measures under the stated assumptions. They are not a forecast for NH-503.

**Crossing replay, same traffic twice** (`results/crossing.csv`, `crossing.png`). Each seed is run twice with identical arrivals, and the in-car receivers are set to zero:

| | Posted limit only | Radar sign on |
|---|---|---|
| Share above the 40 km/h limit at the crossing | 77.3% (74.2 to 80.4) | 53.7% (50.0 to 58.7) |
| Mean crossing speed | 46.9 km/h | 43.5 km/h |
| 85th-percentile speed | 56.4 km/h | 53.4 km/h |
| Valid readings / eligible vehicles | 730 / 769 per run (95%) | 95% |

**Where the crossing is.** The crossing in the model is B's measurement line, 210 m after the sign: the sign stands at 250 m, B measures at 460 m and B's pole stands 40 m past the crossing with its radar facing approaching traffic. So B measures speed where people cross. At a real site, map where people actually cross first, then place B's pole 40 m beyond that path ([docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md)).

**Whose number is on the sign.** Drivers in both lanes see one board. The sign now shows a speed only when that vehicle is alone in the measurement zone and no other driver's number is still showing; otherwise it shows "Slow down" with no number (the firmware shows "----"). In the central runs 55% of warnings are generic for this reason (`generic_share` in `results/crossing.csv`). The model assumes a generic warning has the same effect as a number; that is untested.

The share with the sign on depends on the assumed driver response. With 20% of warned drivers slowing it is 62.3%; with 50% it is 39.8%. The recheck sensor's figure stays within 4 points of the true share in every case, so the measurement holds even when the response is uncertain.

**This drop is larger than published signs achieve.** The response rate is tuned to the published fall in mean speed (about 3 km/h), but in the model every driver who responds slows all the way to 90 to 100% of the limit. So the share above the limit falls by about 30% (77.3% to 53.7%), while Hallmark's 22 curve sites saw the share 5 mph or more over fall by 12 to 20% at the start of the curve and 20 to 28% at its centre (Iowa State, 2014). Read the sign-on share as optimistic.

**What if drivers speed up again?** (`results/rebound.csv`, `python sim/experiments.py rebound`). In the central model a driver who responds keeps the lower speed to the end of the road. If instead their old maximum comes back some time after the warning, the effect at the crossing shrinks or disappears:

| Sign | Share above 40 at the crossing | Mean | 85th percentile |
|---|---|---|---|
| Off | 77.3% | 46.9 km/h | 56.4 km/h |
| On, lower speed kept (central) | 53.7% | 43.5 km/h | 53.4 km/h |
| On, old speed back after 23 s | 66.5% | 44.5 km/h | 53.6 km/h |
| On, old speed back after 20 s | 77.3% | 46.5 km/h | 55.0 km/h |
| On, old speed back after 16 s | 77.3% | 46.9 km/h | 56.4 km/h |
| On, old speed back after 8 s | 77.5% | 47.0 km/h | 56.6 km/h |

A responder at 40 km/h needs 22.5 s for the 250 m to the crossing, so anyone who speeds up within about 20 s arrives at their old speed. NHTSA found the downstream effect of speed feedback signs smaller than at the sign. The release times are stress tests, not forecasts: the benefit at the crossing depends on how long drivers stay slow, which only a field study can measure.

![Crossing replay](results/crossing.png)

**Recheck by windows** (`results/recheck.csv`). One run per seed alternates the sign on and off. All vehicles: share above the limit 53.3% in sign-on windows (49.0 to 60.2) against 78.6% in sign-off windows (75.3 to 81.7). Mean speed 43.2 against 47.3 km/h. **Individual matching is weak, so no impact claim uses it**; the result above counts all vehicles. Drivers who slow down arrive later than their first speed predicts, so the matcher now lets a warned vehicle arrive as late as a drive at 36 km/h would take (`match.warned_floor_kmh`); a slowed driver and the vehicle behind then tie and count as ambiguous instead of as a wrong pair. In sign-on windows the units averaged 99 confident matches, 225 ambiguous and 6 unmatched per run. Of the confident matches, 18 (17.8%) still joined two different vehicles, down from 36.7% with the old fixed window. Off windows: 179 confident, 13.9% wrong. The scorer checks a pair by the sign reading's time and speed, not by time alone.

**What the radio carries.** The sign and the recheck unit log every pass locally; the logs are compared offline (`crossing.reports_over_radio = false`), so pass reports never use LoRa. LoRa carries only the 16-byte speed advisory, one per warning: 577 an hour in the central runs (`advisories_per_hour` in `results/crossing.csv`), inside the 699 an hour our 1% limit allows at SF7. At SF8 the budget is 388 an hour, so the firmware would skip advisories once the hour's airtime is used; the sign still lights.

**Load, priorities and duty cycle** (`results/radio_load.csv`, `radio_load.png`; Angad sir's questions). Radio model, 5 seeds of 30 simulated seconds per setting. ESP-NOW broadcast has no acknowledgement, so a sender cannot know its alert collided and cannot retry it: each alert is sent twice, blindly, and counts as delivered if either copy went out alone. These are modelled transmissions, not measured receipts, and a delivered alert is not proof of a useful warning. With 500 vehicles in range on one channel, 84.0% of Highest-priority alerts get through without priorities (95% within 44 ms) and 84.8% with priority queuing (95% within 6 ms). Splitting vehicles over 3 channels raises that to 97.6%. A vehicle hears only its own channel, so channels work only if each serves a local group, for example one direction of travel. Continuous 10 Hz position broadcasting swamps the channel: at 500 vehicles under 0.1% of Highest-priority alerts get through, and 12.6% with priorities plus 3 channels. Our time-slot scheme (one random slot out of 200 per vehicle) delivered 77.2%. Between sign units, a 16-byte alert takes 51 ms on air at SF7, so the 1% limit allows 699 alerts an hour. At SF12 it takes 1.32 s, allowing 27 (`results/lora_budget.csv`).

![Radio load](results/radio_load.png)

**How these numbers can mislead.** Wrong outcome measures, selective radar misses, time imbalance between sign states, mixed exposure, coverage gaps and small calibration offsets can all produce a reassuring result. The checks needed before trusting a field result, and a five-stage study from site diagnosis to persistence, are in [docs/STUDY_PROTOCOL.md](docs/STUDY_PROTOCOL.md).

**Where it fails.**
- **Rain** (`results/crossing_rain.csv`). The radar's detection rate is an assumption: 95% in clear weather, 80% in heavy rain, 60% as a worst case. At 80% only 79% of vehicles get a crossing reading, and warnings fall from 577 to 483 per hour. The sign-on share above the limit rises from 53.7% to 57.2%. At 60%, readings fall to 60% and the share is 62.0%.
- **Radar range at a blind bend** (`results/bend.csv`, a separate case). The risk is a pair of opposing vehicles, so we count pairs: with a 70 m radar range both drivers are warned in time in 37.4% of encounters, only one in 60.0% and neither in 2.6%. At 100 m: 59.9%, 38.1% and 1.9%. At 150 m: 81.3%, 17.8% and 0.9% (10 runs, 5,750 pairs per range). Counted per driver, that is 67%, 79% and 90%. "In time" means the sign was lit 2.5 s before the driver entered the blind zone; at 50 km/h a 2.5 s reaction covers 34.7 m before any braking, so it may still be too late to stop. Hi-Link lists up to 100 m for the LD2451; 150 m needs a different sensor such as the K-MD7. The bend case stays out of the first public trial.
- **Rural road layout.** NH-503 is divided, so the model has one direction of traffic and no overtaking, parked vehicles or cattle. Pedestrians are not modelled.
- **Placeholder traffic and driver response.** Neither is measured. A real pilot must measure both (`road-video/`).
- **Hazard alerts between cars (C) are not safe to trust yet.** Each location-bound alert now carries where it applies (position, heading, and whether position and time come from GNSS, `velink.messages.Place`), and a receiver sounds the buzzer only for an alert near, ahead and in its own direction of travel (`relevance`, 500 m and 45° by default). The retrofit box has no GNSS code yet, so every alert it shows is marked as an unverified report and never beeps. Still open: alerts are not authenticated (a random trip ID and sequence number prove nothing, and a stuck button or a fake sender looks the same), there is no replay protection or per-sender rate limit, and the ESP-NOW source address is visible. The ₹606 box has no LoRa receiver, so a sign's advisory cannot reach it without extra hardware, and India's proposed factory C-V2X radio is a third, incompatible path. Test C off public roads: time from hazard to display, which drivers it reached, nuisance alarms per hour.
- **Radio rule not settled:** no adaptive power control yet (Table II requires it), and our LoRa does not hop as Table I expects. See Radio rules in section 5.
- **Untested:** night (the radar does not need light, but no test was run), real radio range, real ESP32 boards, the LD2451's serial protocol (the sign firmware reads a stand-in text format; its multi-target tracker is tested on a PC only), the 2 x 2 P10 display (the firmware drives a TM1637 stand-in), the units' real power draw, and any crash effect. We claim no crash reduction: the demo measures warning delivery and crossing speeds.

## 7. Demo and pitch links

- Results site (static copy of the dashboard, with the crossing animation): https://vehilink.vercel.app
- Interactive crossing simulator: replays 16 SUMO vehicles (sign off, and on at 20/30/50% driver response), with driver view, side-by-side compare, radar faults, rain, hazard relay, and a priorities and radio-load panel from `results/`. https://vehilink.vercel.app/simulator/ (also embedded on the results site). Source: `simulator/index.html`, data from `python sim/simulator_data.py`
- Crossing animation: `animation/` (HyperFrames). Rebuild with `python sim/animation_data.py`, then `npx hyperframes render` in `animation/`
- 2-minute video: [TBD, link after the final cut on Sun 20 Dec]
- [Pitch deck (PDF, 10 slides)](docs/VehiLink_Pitch.pdf) · [PowerPoint with speaker notes](docs/VehiLink_Pitch.pptx) · rebuild with `python deck/build.py` (figures traced in `deck/numbers.csv`)
- Earlier deck: [PDF](docs/VehiLink_Standalone.pdf) · [PowerPoint](docs/VehiLink_Standalone.pptx)
- Design and plan: [docs/FINAL_PLAN.md](docs/FINAL_PLAN.md), [docs/TRD.md](docs/TRD.md), [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md), [docs/SOURCES.md](docs/SOURCES.md)

## 8. Team

Team T1: **Rishabh** (lead, review, Unstop entry), **Shaurya** (code, simulation, results), **Aaryav** (deck, video edit). Guided by Angad sir.

Credits: SUMO (Eclipse, EPL-2.0), OpenStreetMap contributors (ODbL), NumPy, Matplotlib, pandas, Streamlit, pydeck, pytest, PlatformIO, Arduino core for ESP32, Adafruit SSD1306 and GFX, RadioLib and TM1637Display. Versions and licences: [docs/SOURCES.md](docs/SOURCES.md).
