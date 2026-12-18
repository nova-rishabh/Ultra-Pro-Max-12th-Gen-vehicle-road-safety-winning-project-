# Build plan

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (FASTag identity, violation records and the mix, measure and fines experiments). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Team T1, Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT). Theme 1: Safer speeds on rural roads and highways.
Last updated: Mon 14 Dec 2026, night. Change this file only through a line in [DECISIONS.md](DECISIONS.md).

## 1. Goal
Make the shortlist on 28 Dec and place in Theme 1. Everything we build must earn marks on the official rubric:

| Criterion | Marks | Where we earn it |
|---|---|---|
| Road safety impact | 25 | Hidden-vehicle encounters warned; drivers who slowed; repeat speeders caught |
| Proof of concept | 20 | Simulation on a real road, fed with speeds we filmed ourselves, runs from this repo |
| Novelty | 10 | Works for vehicles without V2V; every sign measures its own effect; offline |
| Technical soundness | 10 | Sensor noise, matching errors, radio delay and false fines all modelled and counted |
| Problem and evidence | 10 | Sourced numbers only ([SOURCES.md](SOURCES.md)) |
| Feasibility and pilot | 10 | Unit cost, who installs it (state PWD, NHAI), what it takes to run |
| Demo video | 10 | Everything shown runs from this repo |
| Scale and cost | 5 | Cost per unit and per km |

Hard deadline Sun 20 Dec 2026 (no time given). **Our deadline: Sat 19 Dec, 9 pm.**

## 2. Who does what
| Person | Owns |
|---|---|
| **Shaurya** | All code: `velink/`, `sim/`, `road-video/`, `dashboard/`, tests, the technical README sections |
| **Aaryav** | Creative and everything else: filming the road and counting vehicles, the 8-part idea text, the deck, the demo video, the cost table, sourcing prices |
| **Rishabh** | Reviews every pull request and every piece of text before it goes in; submits on Unstop |
| **Claude (Rishabh's)** | Keeps this plan, the decisions and the log; checks facts; reviews code with Rishabh |

Rule: nobody merges their own pull request. Rishabh merges.

## 3. The system in one paragraph
Roadside units on a dangerous rural stretch see every vehicle with radar, so they work for vehicles without V2V. **The lead (Flow 2):** along a village stretch, the first unit shows a speeding driver their speed and the next units check whether the same vehicle stayed slow; three units in a row over the limit makes a violation record with the vehicle's FASTag ID. **Secondary (Flow 1):** at a blind curve, the unit on one side tells the unit on the other side over LoRa and its sign warns the oncoming driver. Curve warnings already exist ([PRIOR_ART.md](PRIOR_ART.md)), and curves are a small share of crashes, so the pitch, README and video lead with Flow 2. The flow numbers stay as they are, so code and tests don't change. Records travel unit to unit to the nearest point with a network. A dashboard shows where people speed and what share of drivers slowed after each sign. Full idea: [IDEA.md](IDEA.md).

## 4. What we build (and what we don't)
**We build:** the unit's logic in Python, a SUMO simulation of two real road stretches that runs that logic, a speed-from-video script for real traffic, experiments, a dashboard.
**We don't build before 20 Dec:** any physical hardware, a real V2V radio, a real FASTag reader. They appear as modelled sensors in the simulation and as a costed design in the deck. (Rishabh, 14 Dec.)

## 5. Repository layout
Full detail, interfaces and file formats: [TRD.md](TRD.md). Day-by-day tasks: [TASKS.md](TASKS.md).
```
README.md            8 required sections (filled by Fri 18)
config/default.toml  every model parameter
docs/                PLAN, PRD, TRD, TEST_PLAN, TASKS, IDEA, DECISIONS, LOG, ASSUMPTIONS, SOURCES
velink/              the roadside unit's logic. Pure Python, no SUMO import
  messages.py        Detection, Warning, Violation, Handoff message types
  unit.py            RoadsideUnit: takes sensor readings, keeps state, emits messages
  rules.py           speed limit and tolerance, 3-in-a-row, wrong way
  match.py           same vehicle at the next unit: FASTag ID, else arrival-time window
  lora.py            LoRa airtime (Semtech formula), packet loss, hop delay
  privacy.py         tag IDs hashed; non-violators deleted after 10 minutes
sim/
  network/           OSM extracts and SUMO .net.xml for both stretches
  scenarios/         routes and traffic mix (from the filmed road)
  sensors.py         radar and FASTag reader models with noise (ASSUMPTIONS.md)
  drivers.py         how a warned driver reacts (a swept parameter, never a claim)
  run.py             SUMO + TraCI loop: SUMO vehicles -> sensors -> velink -> drivers
  experiments.py     the sweeps in section 7; writes results/*.csv
road-video/
  speed_from_video.py   OpenCV background subtraction, two reference lines, speed per vehicle
  ground_truth.csv      30 vehicles timed by hand, frame by frame
dashboard/app.py     Streamlit: map, warnings, per-sign compliance, violations, wrong way
results/             CSVs and charts the README quotes
tests/               pytest for velink/
deck/, video/        Aaryav
```

## 6. Technical decisions
| Topic | Decision | Why |
|---|---|---|
| Language | Python 3.11 (tested) | All requirements install and import there, 15 Dec |
| Simulator | SUMO 1.29 via `pip install eclipse-sumo`, controlled with TraCI | Free (EPL-2.0), standard, Indian studies use it |
| Roads | Two real stretches from OpenStreetMap: (A) a two-lane road with a blind curve, (B) a state or national highway through a village, 1 to 1.5 km | Real geometry. Shaurya picks both by Tue 15 night and logs them in DECISIONS.md |
| Traffic | Volume, mix (two-wheeler, car, truck, bus, auto) and speeds taken from our road video | Real Indian data, which the rules ask for |
| Unit spacing | Flow 2: 4 units, 250 m apart. Flow 1: one unit on each side of the curve, each watching its approach | Short enough to keep the same vehicle; a parameter |
| Radar model | Range, speed noise and detection rate from ASSUMPTIONS.md; rain lowers detection (swept) | Honest failure reporting |
| Identity | FASTag for four-wheelers only; read rate swept 70 to 100%. Two-wheelers and untagged vehicles matched by arrival time | Two-wheelers have no FASTag |
| Violation rule | Over the limit plus 10% tolerance at 3 units in a row, with a plate photo flag | Cuts false fines from radar noise |
| Wrong way | Radar direction against the allowed direction on a divided road | Simple and testable in SUMO |
| Radio | LoRa, airtime computed with the Semtech formula (SF7, 125 kHz), loss swept 0 to 20% | Offline; small messages only |
| Privacy | Hashed tag IDs, deleted after 10 minutes unless part of a violation; nothing about identities is broadcast | Rishabh's privacy objection |
| Penalty | Violation record sent to a mock authority endpoint as an e-challan request. We don't claim FASTag deduction is legal today | Hyderabad is only considering it (SOURCES.md) |
| Video speeds | OpenCV MOG2 background subtraction and centroid tracking; speed = measured distance between two lines / time | No licence problems; checked against hand timing |
| Dashboard | Streamlit | Fast to build, runs from the repo |
| Licence | None: all rights reserved | Rishabh, 14 Dec |

## 7. Experiments (the numbers in our README)
Each one runs from `python sim/experiments.py <name>` and writes `results/<name>.csv`.
1. **mix:** share of hidden-vehicle encounters at the curve warned in time, for V2V alone, roadside units alone, and both, as the share of V2V-equipped vehicles goes 0, 10, 25, 50, 100%. An encounter = two opposing vehicles inside the curve's blind zone at once. "In time" = the warning shows at least 2.5 s before the driver enters the blind zone.
2. **measure:** how close the units' measured "share who slowed" is to the true share in the simulation, as the true share is varied 0 to 100%. This shows the sign can measure its own effect. The true share is an input we choose, never a result we claim.
3. **fines:** violation records created, and **false fines** (vehicle flagged but actually under the limit plus tolerance at one of the three units), as radar noise, FASTag read rate and traffic density change. Target: zero false fines at our chosen tolerance; report whatever we get.
4. **wrongway:** wrong-way vehicles detected, and false alarms.
5. **offline:** time for a violation record to reach the gateway over the LoRa chain, at 0 to 20% packet loss.
6. **rain:** experiments 1 and 3 with lower radar detection, for the failure section.
Plus **video:** speed error of `speed_from_video.py` against 30 hand-timed vehicles (mean absolute error, km/h).
Plus **realmatch:** on the two real videos, how many vehicles our `velink/match.py` matches correctly between camera A and camera B (checked against 30 vehicles matched by hand), how many are ambiguous, and how many drivers were faster at B than at A.

## 8. The road video (Aaryav)
- **Two phones, two people, filming at the same time, about 250 m apart** on the same fast road outside the city (a state or national highway, or a busy rural road through a village). Phone A at a speed-limit sign or a village-entry sign; phone B about 250 m further on, in the direction of traffic. This gives real data on whether drivers speed up again after a sign, and tests our vehicle matching on real traffic.
- One hour of daytime traffic on both phones together, plus 15 minutes at dusk on phone A for the failure section.
- **Syncing the two clocks:** start both recordings, then put the two phones on a call and count "3, 2, 1, now" so both videos record the same moment. Also note 5 easy-to-spot vehicles (a bus, a coloured truck) passing both phones, with the time each passes; these fix the clocks precisely.
- From private property with the owner's OK: a roof, shop or terrace. Nothing goes on the road and nobody stands on it.
- Each phone fixed on a tripod or ledge, looking across the road, not along it. Two fixed landmarks (poles, trees, markings) in each frame. Measure the distance between them (tape, or Google Maps' measure tool) and the distance from phone A to phone B along the road, and write them down.
- Count vehicles by type for 15 minutes by hand (two-wheeler, car, truck, bus, auto). Note the place, date, time, weather and any speed limit sign.
- Raw video stays private (number plates and faces). The repo gets the extracted CSV and, at most, a blurred clip.
- Deadline: filmed by Wed 16, 6 pm, so the simulation can use it on Thursday.

## 9. Schedule
| Day | Shaurya | Aaryav | Rishabh |
|---|---|---|---|
| **Tue 15** | Install SUMO; pick both road stretches; `velink/` messages, unit, rules with tests | Find the filming spot; start the 8-part idea text from IDEA.md; deck outline | Add Shaurya and Aaryav to the repo; review the plan |
| **Wed 16** | Flow 2 end to end in SUMO (detect, warn, check, violation, hand-off); start Flow 1 | Film the road with two phones; hand-time 30 vehicles; hand-match 30 vehicles across both videos; cost table with real prices | Review Tue's pull requests and idea text |
| **Thu 17** | Flow 1 end to end; `speed_from_video.py` on both videos; `match_real.py`; traffic mix from the counts. **Night: the 50% check** | Deck draft; video script | **50% check:** run both flows end to end. Not working means we cut (section 10) that night |
| **Fri 18** | Experiments 1 to 6; dashboard; README technical sections and results, including failures | Record screen captures; edit the video; finish the deck | Review everything; idea text final |
| **Sat 19** | Fixes from review; fresh clone, follow the README, check it runs | Final video (2 min max) and deck (10 slides max) | Full check against the rules; everything ready by 9 pm |
| **Sun 20** | Buffer | Buffer | Submit on Unstop early in the day |

## 10. If we fall behind (cut in this order)
1. Wrong-way detection (experiment 4).
2. Rain runs (keep one sentence on radar in rain, from sources).
3. LoRa loss sweep (keep a single delay number).
4. Dashboard map polish (a table is enough).
Never cut, in priority order: experiment 3 (false fines), experiment 2 (measured vs true share who slowed), the two-camera real matching test, experiment 1 (V2V alone vs our units), the real video data, the honest failure section.

## 11. How we work
- Every session, human or AI, starts by reading this file, [DECISIONS.md](DECISIONS.md) and the last 10 lines of [LOG.md](LOG.md), and ends by adding a line to LOG.md.
- One branch per piece of work (`flow2-sim`, `video-speed`); small commits with real messages; a pull request to `main`; Rishabh reviews and merges.
- Any number in the README, deck or video must come from `results/` or [SOURCES.md](SOURCES.md). Any model parameter must be in [ASSUMPTIONS.md](ASSUMPTIONS.md).
- A feature not in this plan needs a line in DECISIONS.md first.
- AI tools are allowed (FAQ 10), but don't paste an AI's idea in as-is; check it against this plan.

## 12. Done means
- A fresh clone, following the README's setup steps, runs both flows, all experiments and the dashboard on a normal laptop.
- The README has all 8 required sections, with results and where it fails.
- The video is 2 minutes or less and shows only things that run from this repo.
- The deck has 10 slides or fewer.
- The idea text has all 8 parts.
- Every number has a source or a results file.
