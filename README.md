# VE Link (working name)

Roadside units for rural roads through villages: they show speeding drivers their speed, check further down the road whether the same vehicle stayed slow, and record only drivers who ignored the warning. The same units warn about oncoming vehicles at blind curves. Road Safety Hackathon 2027, CoERS IIT Madras with PanIIT. Team T1.

> Work in progress. Plan: [docs/PLAN.md](docs/PLAN.md). Product: [docs/PRD.md](docs/PRD.md). Design: [docs/TRD.md](docs/TRD.md). Tests: [docs/TEST_PLAN.md](docs/TEST_PLAN.md). Tasks: [docs/TASKS.md](docs/TASKS.md). AI agents: read [AGENTS.md](AGENTS.md) first.

## 1. Theme and problem
Theme 1: Safer speeds on rural roads and highways. [TBD: final text from docs/IDEA.md, parts 2 and 3]

## 2. Solution overview
[TBD: from docs/IDEA.md, part 4, plus one diagram]

## 3. How it works
Every roadside unit runs the same Python logic (`velink/`, pure Python, no simulator inside). In this repository the units run inside a SUMO simulation (`sim/`), which feeds them modelled radar and FASTag readings and passes their radio messages along with modelled delay and loss. Parameters live in `config/default.toml`; where each one comes from is in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

**The unit.** A radar sees every vehicle on its approach, whether or not the vehicle has V2V. A FASTag reader reads the tag of four-wheelers and larger vehicles; two-wheelers have no FASTag. An LED sign shows the warning. A LoRa radio links the unit to its neighbours, with no mobile network.

**Flow 2, village stretch (the main flow).** A chain of units stands along a highway through a village (`[stretch]` in the config sets how many and how far apart).
1. Each unit measures a vehicle once, as it crosses the unit's measurement line, and attaches any FASTag read taken at that moment.
2. If the vehicle is over the limit, the sign shows the driver their own speed.
3. The unit sends a short pass report to the next unit down the road. The next unit recognises the same vehicle by its hashed FASTag ID, or, with no tag, by when it should arrive given its speed and the gap between units (`velink/match.py`). Ambiguous matches are counted as ambiguous and never guessed.
4. A vehicle over the limit plus a tolerance and a small allowance for radar error at three units in a row gets a violation record, with a flag to take a plate photo (`velink/rules.py`).
5. Because the next unit sees whether a warned driver stayed slow, every sign measures its own effect: the share of warned drivers who slowed by the next unit.

**Flow 1, blind curve (secondary).** One unit stands at each end of the curve's blind zone. When a unit's radar sees a vehicle approaching the curve, it tells the unit on the other side by LoRa, and that unit's sign shows "Vehicle coming" with the speed to the driver coming the other way. Vehicles with V2V can also warn each other directly; the simulation compares units alone, V2V alone and both.

**Records reach the authority over LoRa.** Violation and wrong-way records hop from unit to unit to a gateway unit near a point with a network, such as a police post or toll plaza. The gateway hands them on as e-challan requests (a mock endpoint here, `authority_inbox.jsonl`). Airtime uses the Semtech LoRa formula, and lost packets are retried (`velink/lora.py`).

**Privacy.** FASTag IDs are hashed on the unit, and hashes of vehicles that did not break the rule are deleted after a set time (`[fastag] keep_s`). Nothing that identifies a vehicle is broadcast to drivers (`velink/privacy.py`).

**Checking ourselves.** The simulation records what really happened: true speeds, which vehicles really met at the curve, which drivers really slowed. `sim/experiments.py` scores the units against it, including false fines, missed and wrongly matched vehicles, and lost radio messages. `road-video/` measures real vehicle speeds from our own road video and tests the matching code on real traffic filmed by two phones.

## 4. Setup and run
Tested on Linux with Python 3.11. SUMO comes from pip, which has packages for Windows x64, Linux, and macOS 15 or later on Apple Silicon (Windows and macOS not yet tested with the full code). The install needs about 1.4 GB. Run every command from the repository root.
```
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
pytest
```

Simulation:
```
python sim/network/build.py                                   # rebuild the two road networks (already in the repository)
python sim/run.py --scenario village --seed 1 --minutes 5     # Flow 2; writes sim/out/village-1-<hash>/
python sim/run.py --scenario curve --seed 1 --minutes 5       # Flow 1; writes sim/out/curve-1-<hash>/
python sim/experiments.py all --seeds 2 --minutes 20          # quick check of every experiment, under a minute on 12 threads
python sim/experiments.py all                                 # full: results/<name>.csv and .png; about 4 minutes on 12 threads, 0.8 GB in sim/out/sweeps/
```
Change any parameter for one run with `--set section.key=value`, for example `python sim/run.py --scenario village --seed 1 --set rules.tolerance=0.05`.

Dashboard (replays finished runs from `sim/out/` and shows `results/`; run the simulation first). If Streamlit asks for an email on its first start, press Enter. The street map needs the internet; everything else works offline:
```
streamlit run dashboard/app.py
```

Road video (optional; needs your own video, none is in the repository. Raw video stays in `road-video/raw/` and is never committed; describe each video in `road-video/calibration.json`):
```
python road-video/speed_from_video.py <video>   # writes road-video/out/<stem>_vehicles.csv
python road-video/check.py                      # against ground_truth.csv; writes results/video.csv
python road-video/match_real.py                 # cameras A and B; writes results/realmatch.csv
```

## 5. Data and components
- **Road networks: two real roads in Himachal Pradesh,** with their shapes from OpenStreetMap (ODbL). Village stretch: 1.25 km of NH-503, a divided highway with buildings on both sides, south-east of Una. Blind curve: 700 m of NH-5 between Kufri and Theog, where the road turns about 100° around a hillside. Side roads and gradients are left out. How they were chosen and what is still unchecked: [sim/network/README.md](sim/network/README.md).
- **Traffic: placeholder.** Volume, vehicle mix and speeds in `sim/scenarios/traffic.toml` are placeholder values until our road video is processed (task T19). `sim/run.py` prints a warning, and every row in `results/` has `placeholder = True` while the traffic is a placeholder. The dashboard shows those rows under a red banner. No placeholder number is quoted in this README.
- **Our road video:** [TBD: place, date, time, weather, posted limit, how the distance between the reference lines was measured]. Speeds are measured by `road-video/speed_from_video.py` (OpenCV background subtraction, two reference lines) and checked against [TBD] hand-timed vehicles (`road-video/check.py`).
- **Simulation assumptions:** every model parameter, with its source or marked as our assumption: [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).
- **Unit parts list and cost:** [TBD: from the cost table: radar, microcontroller, LoRa radio, FASTag reader, camera, LED sign, solar panel and battery, pole].
- **Credits:** libraries, data and sources in [docs/SOURCES.md](docs/SOURCES.md).

## 6. Results
[TBD: from results/. Every experiment with its conditions and numbers, and where it fails: rain, dusk, two-wheelers without FASTag, close traffic, false fines]

## 7. Demo and pitch
[TBD: video link, deck link]

## 8. Team
- Shaurya: built the software and the simulation.
- Aaryav: idea, road data collection, deck and video.
- Rishabh Kataria: review and coordination.

Credits and sources: [docs/SOURCES.md](docs/SOURCES.md). No licence: all rights reserved by the team.
