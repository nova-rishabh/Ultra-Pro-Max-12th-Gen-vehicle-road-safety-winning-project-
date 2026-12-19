# VehiLink

**Safer speeds at rural crossings, without asking drivers to buy anything.**

A radar sign warns every driver who is too fast. A second sensor at the crossing checks whether they slowed. An optional ₹606 ESP32 box passes hazard alerts between vehicles, with no mobile network.

[Live site](https://vehilink.vercel.app) · [Simulator](https://vehilink.vercel.app/simulator/) · [Pitch deck](docs/VehiLink_Pitch.pdf) · Video: link to come · [Wiring](hardware/README.md#wiring)

Team T1 · Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT) · Theme 1: Safer speeds on rural roads and highways

![Crossing replay: with the radar sign on, the share of vehicles above the 40 km/h limit falls from 77% to 54% in simulation](results/crossing.png)

<sub>Simulation of NH-503 near Una, Himachal Pradesh, with placeholder traffic. Driver response to the sign is an assumption; this drop is larger than published signs achieve (section 6).</sub>

> **What is real and what is simulated.** Every result comes from a SUMO simulation of a real road (from OpenStreetMap) with **placeholder traffic**, or from a radio model. No road footage was filmed. No hardware has been built: the ESP32 firmware compiles (PlatformIO, ESP32 DevKit) but is untested on boards. How drivers respond to the sign is an assumption from published studies, and every chart says so. We build to [docs/FINAL_PLAN.md](docs/FINAL_PLAN.md).

## 1. Theme and problem

**Theme 1: Safer speeds on rural roads and highways.**

India recorded 1,77,175 road deaths in 2024. Over-speeding was linked to 70.28% of them. 70.8% happened in rural areas (MoRTH, *Road Accidents in India 2024*, Tables 3.1 and 7.1).

At a village crossing, a car at 55 km/h leaves pedestrians and two-wheeler riders far less time than one at 40. Rural roads rarely have speed cameras. Nobody records how fast traffic really is at a given crossing.

WHO publishes both reported and modelled road deaths for India: 153,972 reported and 216,618 estimated for 2021. This project adds what neither figure has: site-level speed and warning data. Sources: [docs/SOURCES.md](docs/SOURCES.md).

## 2. Solution overview and end users

Three parts. They measure and warn. They do not fine anyone, read FASTags or identify drivers.

| Part | What it does | Needs anything in the vehicle? |
|---|---|---|
| **A. Radar sign** | A 24 GHz radar measures each approaching vehicle 40 m before the sign. Over the limit, the sign lights at once with the driver's speed and "SLOW DOWN". | No. Works with zero equipped vehicles |
| **B. Recheck unit** | A second radar 250 m on, at the crossing, measures speed again. It compares sign-on and sign-off periods over all vehicles, to show whether the warning worked. | No |
| **C. ESP32 retrofit box** | Vehicles without a V2V radio swap short hazard alerts over ESP-NOW: an oncoming vehicle at a blind bend, a slow vehicle in fog, a hazard ahead. No router, no SIM. Today the firmware receives and shows every alert type; only a manual "hazard ahead" button sends one. | A box costing about ₹606 in parts |

**Who it is for.**
- **Pedestrians, cyclists and two-wheeler riders** at village crossings on highways, who bear the risk of fast traffic.
- **Drivers** of every vehicle on the road, warned with no device and no cost.
- **Road authorities** (PWD, NHAI), who get speed data per site and a way to check whether a sign is working.
- **Owners of older vehicles**, who can fit the retrofit box.

**Why now.** India's draft rule (3 Aug 2026) fits V2V radios in newly made vehicles from 1 Oct 2028, at 5.875 to 5.925 GHz. Parts A and B help every vehicle on the road today. Part C covers vehicles that will never get a factory radio.

## 3. How it works

```
  traffic ──►  [A] radar sign  ──── 250 m ────►  [B] recheck at the crossing
               warns at once                    measures every vehicle
                    │  LoRa 866 MHz, 1% duty cycle      │
                    └─────────── speed advisory ────────┘
  vehicles with the ESP32 box  ◄── ESP-NOW alerts (Highest / High / Medium / Low) ──►
```

**Sign (A).** The radar measures each vehicle once, at a line 40 m before the sign. The first reading over the limit lights the sign for 4 s. There is no three-strikes rule. The unit also sends a Medium-priority speed advisory to the next unit over LoRa (SX1262, 866 MHz).
Code: `velink/unit.py` (stretch role). Firmware: `firmware/sign/`.

**Recheck (B).** The recheck unit measures every vehicle at the crossing. The sign switches on and off every 10 minutes. Readings in the first 60 s after a switch are left out. The main result compares crossing speeds in sign-on and sign-off windows over all vehicles. The share above the limit is vehicles above the limit divided by vehicles with a valid reading; missed readings are reported beside it. A secondary result tracks individual slowdown, only for vehicles matched with confidence by arrival time. Ambiguous and unmatched vehicles are counted apart.
Code: `velink/match.py` (`sign_windows`, `window_of`, `crossing_stats`), `sim/scoring.py` (`score_crossing`, `score_recheck`).

**Alerts (C, and between signs).** Every alert has a type, a priority, a sender ID (random per trip, never a plate), a created time, an expiry time, a sequence number and a small payload. It encodes to 14 to 46 bytes ([docs/TRD.md](docs/TRD.md) section 13).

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
python sim/experiments.py crossing_rain   # results/crossing_rain.csv: lower radar detection
python sim/experiments.py bend            # results/bend.csv: blind bend against radar range
python sim/radio_load.py                  # results/radio_load.csv, lora_budget.csv, radio_load.png
```

Rebuild the results site with `python dashboard/static_site.py` (writes `site/`). One run you can look at: `python sim/run.py --scenario village --seed 1 --minutes 10 --set crossing.enabled=true --set stretch.units=2 --set fastag.read_p=0.0 --set 'crossing.sign="always"'`. Dashboard: `streamlit run dashboard/app.py`.

Firmware (compiles; untested on boards): `pio run -d firmware/retrofit` and `pio run -d firmware/sign` with [PlatformIO](https://platformio.org).

## 5. Data and components

**Data.**

| Input | Source | Measured? |
|---|---|---|
| Road shape | OpenStreetMap (ODbL): NH-503 south-east of Una (village crossing), NH-5 at Kharaban (blind bend) | Real road geometry |
| Traffic volume and speeds | `sim/scenarios/traffic.toml` | **Placeholder**, not measured |
| Driver response to the sign | 30% of warned drivers slow to 90 to 100% of the limit, so mean speed falls about 3 km/h: the low end of the 2 to 4 mph in the NHTSA meta-analysis (DOT HS 813 170-A, 2021) | Assumption |
| Radar range and detection | 70 m from users' reports for the HLK-LD2451; 95% detection in clear weather, 80% in heavy rain | Assumption |

Every assumption is in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md). `road-video/` holds the speed-from-video tool a pilot would use to replace the placeholder traffic. It has been tested only on synthetic video, never on real road footage.

**Components.** Prices seen on 18 Dec 2026 at Indian retail shops. Full list, wiring and the bench-test steps: [hardware/README.md](hardware/README.md).

| Part | Price (INR) | Source |
|---|---:|---|
| ESP32 38-pin DevKit | 412 | Robocraze |
| 0.96" SSD1306 OLED | 167 | Robocraze |
| Active buzzer module | 27 | Robocraze |
| NEO-6M GNSS (optional) | 286 | Robocraze |
| HLK-LD2451 24 GHz radar | 876 incl. GST | Hubtronics |
| Waveshare Core1262-HF, SX1262 LoRa | 775 (out of stock) | Robocraze |
| P10 red LED panel 32 x 16 | 590 incl. GST | Hubtronics |
| 5 W 12 V solar panel | 759 | Quartz Components |
| 12 V 1.3 Ah battery | 727 | Robocraze |

| Unit | Priced parts |
|---|---:|
| Retrofit box (with GNSS) | ₹606 (₹892) |
| Radar sign unit | ₹4,139 |
| Recheck unit | ₹3,549 |
| One crossing (sign + recheck) | ₹7,688 |

Enclosures, mounting, the charge controller, the 12 V to 5 V converter, calibration and upkeep are not priced yet.

**Pilot plan.** Approvals, site choice, randomised sign-on and sign-off blocks, the primary metric and cost per site (what is priced and what is not): [docs/PILOT.md](docs/PILOT.md).

**Hardware design files.** [Retrofit wiring](hardware/wiring_retrofit.svg) and [sign unit wiring](hardware/wiring_sign.svg), drawn from the pin numbers in the firmware (**design, not yet built**). Firmware: [firmware/](firmware). No build photos: nothing has been built.

**Radio rules.** We use 865 to 867 MHz under DoT G.S.R. 853(E) (10 Dec 2021, gazette copy on thc.nic.in). Neither of its two closest rows fits our 125 kHz single-channel LoRa cleanly:

- Table I, Non-Specific Short Range Devices, 865-868 MHz: "25 mW e.r.p." | "Duty cycle limit : 1%" | "FHSS; Maximum occupied bandwidth ≤ 50 kHz for 58 or more hop channels". Our LoRa does not hop and is wider than 50 kHz.
- Table II, Tracking, Tracing and Data Acquisition Devices, 865-868 MHz: "500 mW e.r.p." | "Adaptive Power Control (APC) required and the following Duty Cycle restrictions: Duty cycle ≤ 10% for network access points; ≤ 2.5% otherwise" | "≤ 200 kHz". Its note covers "actuators (controlling devices such as street or traffic lights, etc.)", which fits a sign unit better, but it requires adaptive power control and our firmware has none.

We keep 1% as our own limit (the stricter of the two) and transmit at 14 dBm. Which row applies, and adding adaptive power control, must be settled before a pilot.

## 6. Results, conditions and limitations

All results are **simulation results**. The traffic results use ten seeds of 60 minutes each; ranges are the lowest and highest seed. The traffic is a placeholder, so the numbers show what the system measures under the stated assumptions. They are not a forecast for NH-503.

### Crossing replay: the same traffic twice

`results/crossing.csv`, `crossing.png`. Each seed runs twice with identical arrivals. No vehicle carries any equipment.

| | Posted limit only | Radar sign on |
|---|---:|---:|
| Share above the 40 km/h limit | 77.3% (74.2 to 80.4) | **53.7%** (50.0 to 58.7) |
| Mean crossing speed | 46.9 km/h | 43.5 km/h |
| 85th-percentile speed | 56.4 km/h | 53.4 km/h |
| Valid readings / eligible vehicles | 730 / 769 per run (95%) | 95% |

**The sign-on share depends on the assumed driver response.** With 20% of warned drivers slowing it is 62.3%; with 50% it is 39.8%. The recheck sensor's figure stays within 4 points of the true share in every case. The measurement holds even when the response is uncertain.

**This drop is larger than published signs achieve.** The response rate is tuned to the published fall in mean speed (about 3 km/h). But in the model every driver who responds slows all the way to 90 to 100% of the limit. So the share above the limit falls by about 30% (77.3% to 53.7%). Hallmark's 22 curve sites saw the share 5 mph or more over fall by 12 to 20% at the start of the curve and 20 to 28% at its centre (Iowa State, 2014). Read the sign-on share as optimistic.

### Recheck by windows

`results/recheck.csv`. One run per seed switches the sign on and off.

| All vehicles | Sign-off windows | Sign-on windows |
|---|---:|---:|
| Share above the limit | 78.6% (75.3 to 81.7) | 53.3% (49.0 to 60.2) |
| Mean crossing speed | 47.3 km/h | 43.2 km/h |

**Individual matching is weak**, which is why it is only the secondary result. In sign-on windows the units averaged 156 confident matches, 132 ambiguous and 42 unmatched per run. Of the confident matches, 57 (37%) joined two different vehicles: drivers who slow down arrive later than their first speed predicts. Off windows: 179 confident, 14% wrong.

### Load, priorities and duty cycle

`results/radio_load.csv`, `radio_load.png`; Angad sir's questions. Radio model, 5 seeds of 30 simulated seconds per setting.

| 500 vehicles in range, Highest-priority alerts | Delivered | 95% arrive within |
|---|---:|---:|
| Short alerts, one channel, no priorities | 99.8% | 115 ms |
| Short alerts, priority queuing | 100% | 12 ms |
| Short alerts, priorities + 3 channels | 100% | 6 ms |
| 10 Hz position beacons, no priorities | 0.6% | 1.6 s |
| 10 Hz beacons + priorities | 62% | 1.6 s |
| 10 Hz beacons + priorities + 3 channels | 99.4% | 0.92 s |
| Short alerts, priorities + random time slots | 79% | 1.5 s |

Short event alerts fit easily. Continuous position broadcasting breaks the channel. With beacons, priorities and 3 channels, Highest gets through but only a third of Low-priority messages arrive. Random time slots (one of 200 per vehicle) did worse than contention. The channel model has a catch: a vehicle hears only its own channel, so channels work only if each serves a local group, such as one direction of travel.

Between sign units, a 16-byte alert takes 51 ms on air at SF7, so the 1% limit allows 699 alerts an hour. At SF12 it takes 1.32 s, allowing 27 (`results/lora_budget.csv`).

![Radio load](results/radio_load.png)

### Where it fails

| Condition | What happens | Evidence |
|---|---|---|
| **Rain** | Radar detection is an assumption: 95% clear, 80% heavy rain, 60% worst case. At 80%, only 79% of vehicles get a crossing reading, warnings fall from 577 to 483 per hour, and the sign-on share above the limit rises from 53.7% to 57.2%. At 60%, readings fall to 60% and the share is 62.0%. | `results/crossing_rain.csv` |
| **Blind bend, radar range** | A separate case. With no in-car receivers, 67% of drivers in an encounter are warned in time at 70 m range, 79% at 100 m and 90% at 150 m. 70 m comes from users' reports, not our measurement. The LD2451 datasheet gives up to 100 m, so 150 m is beyond this radar. | `results/bend.csv` |
| **Rural road layout** | NH-503 is divided, so the model has one direction of traffic and no overtaking, parked vehicles or cattle. Pedestrians are not modelled. | `sim/` |
| **Placeholder inputs** | Traffic and driver response are not measured. A pilot must measure both (`road-video/`). | `docs/ASSUMPTIONS.md` |
| **Radio rule** | No adaptive power control yet (Table II requires it), and our LoRa does not hop as Table I expects. | Section 5 |
| **Night** | Untested. The radar does not need light, but no test was run. | |
| **Hardware** | Untested: real radio range, real ESP32 boards, the LD2451's serial protocol (the sign firmware reads a stand-in text format). | `firmware/` |
| **Crashes** | We claim no crash reduction. The demo measures warning delivery and crossing speeds. | |

## 7. Demo and pitch links

| What | Link |
|---|---|
| Live results site | https://vehilink.vercel.app |
| Interactive crossing simulator | https://vehilink.vercel.app/simulator/ |
| 2-minute video | [TBD: unlisted YouTube or Drive link after the final cut] |
| Pitch deck | [docs/VehiLink_Pitch.pdf](docs/VehiLink_Pitch.pdf) (earlier version: [docs/VehiLink_Standalone.pdf](docs/VehiLink_Standalone.pdf), [editable .pptx](docs/VehiLink_Standalone.pptx)) |
| Wiring diagrams | [Retrofit box](hardware/wiring_retrofit.svg) · [Sign unit](hardware/wiring_sign.svg) (design, not yet built) |
| Design and plan | [FINAL_PLAN](docs/FINAL_PLAN.md) · [TRD](docs/TRD.md) · [ASSUMPTIONS](docs/ASSUMPTIONS.md) · [SOURCES](docs/SOURCES.md) |

The simulator replays 16 SUMO vehicles (sign off, and on at 20, 30 and 50% driver response). It has a driver view, side-by-side compare, radar faults, rain, a hazard relay, and a priorities and radio-load panel from `results/`. Source: `simulator/index.html`; data from `python sim/simulator_data.py`. The crossing animation is in `animation/` (HyperFrames): rebuild with `python sim/animation_data.py`, then `npx hyperframes render` in `animation/`.

## 8. Team contributions

Team T1. Guided by Angad sir.

| Member | Contribution |
|---|---|
| **Rishabh** | Team lead, review, Unstop entry |
| **Shaurya** | Code, simulation, results |
| **Aaryav** | Deck, video edit |

**Credits.** SUMO (Eclipse, EPL-2.0), OpenStreetMap contributors (ODbL), NumPy, Matplotlib, pandas, Streamlit, Altair, pydeck, pytest, PlatformIO, Arduino core for ESP32, Adafruit SSD1306 and GFX, RadioLib and TM1637Display. Versions and licences: [docs/SOURCES.md](docs/SOURCES.md).
