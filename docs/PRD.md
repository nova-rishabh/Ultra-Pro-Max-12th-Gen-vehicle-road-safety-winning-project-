# PRD: VE Link (working name)

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (working name VE Link, FASTag violation records and false-fine targets). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Product requirements. What we build, for whom, and what counts as done. How we build it is in [TRD.md](TRD.md). Schedule in [PLAN.md](PLAN.md) and [TASKS.md](TASKS.md).

Version 1.0, Mon 14 Dec 2026. Owner of this file: Rishabh (changes through [DECISIONS.md](DECISIONS.md)).

## 1. Problem
- Over-speeding was linked to 68.1% of India's road deaths in 2023, and most deaths happen on rural roads ([SOURCES.md](SOURCES.md)).
- At a blind curve or in fog, a driver can't see the vehicle coming the other way until it is too late to stop.
- Speed signs show drivers their speed, but nothing checks whether anyone slowed down because of them.
- India's draft rule puts vehicle-to-vehicle (V2V) radios only in **new** vehicles from 1 Oct 2028. V2V between two vehicles helps only when both have it, so for years most encounters stay unprotected.
- Rural stretches usually have no toll plaza, camera or mobile network, so speeding there goes unrecorded.

## 2. Users
| User | Need | What they get |
|---|---|---|
| Driver or rider approaching a blind curve | Know a vehicle is coming from the other side | A sign lights up: "Vehicle coming, 40 km/h" |
| Driver speeding through a village | Know they are too fast | A sign shows their speed |
| Village residents, pedestrians | Slower traffic | Repeat speeders are recorded and fined |
| Traffic police, state PWD, NHAI | Proof of where people speed and whether signs work | Violation records, a dashboard, per-sign "share who slowed" |
| Researchers | Data | An anonymised dataset |

## 3. What the product does
**Priority: Flow 2 leads.** In India's 2023 figures (press-reported), straight roads had about 67% of accidents, and curves, potholes and steep grades together 14.47%. Blind-curve warnings also already exist ([PRIOR_ART.md](PRIOR_ART.md)). So the pitch, README and video lead with Flow 2; Flow 1 is a secondary feature of the same units. Numbering stays as is.

### Flow 1: hidden-vehicle warning (blind curve)
- F1.1 One unit on each side of a blind curve watches its approach with radar.
- F1.2 When a vehicle approaches, the unit sends a detection over LoRa to the unit on the other side, with speed and time to arrival.
- F1.3 The other unit's sign shows "Vehicle coming" with the speed, until the vehicle has passed through the curve.
- F1.4 Vehicles with V2V also receive the warning by radio (modelled only).
- F1.5 Works for every vehicle, with or without V2V or FASTag.

### Flow 2: speed stretch that measures its own effect (village)
- F2.1 Four units, about 250 m apart, along the stretch.
- F2.2 Unit 1 measures each vehicle's speed. Over the limit, its sign shows the driver's speed.
- F2.3 Units 2 to 4 recognise the same vehicle (by FASTag, or by arrival time for vehicles without a tag) and measure it again.
- F2.4 For every sign, the system computes the share of warned drivers whose speed was back under the limit at the next unit.
- F2.5 A vehicle over the limit plus tolerance at three units in a row gets a violation record: hashed FASTag ID, three speeds, three times, three unit IDs, a "take plate photo" flag.
- F2.6 On a divided road, a vehicle moving against the allowed direction gets a wrong-way record.
- F2.7 Records pass unit to unit over LoRa to a gateway unit, which forwards them to a mock authority endpoint as e-challan requests.

### Dashboard
- D1 Map of both stretches with the units.
- D2 Live or replayed warnings and passes.
- D3 Per sign: warnings shown, share who slowed, by hour.
- D4 Violation and wrong-way records (hashed IDs only).
- D5 Charts of every experiment's results.

### Real traffic from a real road
- V1 One hour of video of a fast road from two phones about 250 m apart (A at a speed or village sign, B after it), filmed from private property.
- V2 Software extracts each vehicle's speed and direction from the video.
- V3 The simulation uses the real traffic volume, vehicle mix and speeds from V1 and V2.
- V4 Our matching code (`velink/match.py`) runs on the real speeds from both phones: the same vehicle recognised at A and B, checked by hand, and the share of drivers faster at B than at A.

## 4. Requirements that limit the design
- R1 No mobile network needed anywhere except the gateway.
- R2 Privacy: tag IDs are stored only as salted hashes; a non-violator's hash is deleted after 10 minutes; no vehicle identity is ever broadcast to vehicles.
- R3 No false fines: a violation needs three units in a row over limit plus tolerance, and every false fine in our runs is counted and reported.
- R4 Every number we publish comes from `results/` or [SOURCES.md](SOURCES.md).
- R5 Everything shown in the video runs from the repo on a normal laptop.
- R6 Two-wheelers have no FASTag. They are still sensed, warned and counted; they can't get a FASTag violation. We say this.

## 5. Out of scope before 20 Dec
- Physical hardware of any kind.
- A real V2V (C-V2X) radio, a real FASTag reader, a real camera on a pole.
- Real e-challans or FASTag deductions (deduction isn't legal today; Hyderabad is only considering it).
- Night and fog video (dusk only, for the failure section).
- Any training of machine-learning models.

## 6. Success measures (what our README reports)
| # | Measure | Source |
|---|---|---|
| M1 | Share of hidden-vehicle encounters warned in time: our units vs V2V alone vs both, at 0 to 100% V2V-equipped | Experiment `mix` |
| M2 | Error between the measured and true "share who slowed" | Experiment `measure` |
| M3 | Violations found, and false fines, across noise, read rate and traffic | Experiment `fines` |
| M4 | Wrong-way vehicles caught, and false alarms | Experiment `wrongway` |
| M5 | Time for a record to reach the gateway, at 0 to 20% radio loss | Experiment `offline` |
| M6 | M1 and M3 in heavy rain | Experiment `rain` |
| M7 | Speed error of our video method against 30 hand-timed vehicles | `road-video` |
| M8 | On real traffic: vehicles matched correctly between two cameras 250 m apart, ambiguous ones, and the share faster at B than at A | `road-video/match_real.py` |

Targets: M3 zero false fines at the chosen tolerance; M7 mean error under 5 km/h. We report what we get, whether or not we meet them.

## 7. Release (submission) checklist
- [ ] README with all 8 required sections, results and failures.
- [ ] A fresh clone runs both flows, all experiments and the dashboard by following the README.
- [ ] Idea text with all 8 parts ([IDEA.md](IDEA.md)).
- [ ] Video of 2 minutes or less, everything in it runs from the repo.
- [ ] Deck of 10 slides or fewer.
- [ ] Every source and library credited.
