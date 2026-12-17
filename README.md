# VE Link

**An offline vehicle mesh for safer rural roads.** Team T1, Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT). Theme 1: Safer speeds on rural roads and highways.

The idea presentation is the spec for this repository: [docs/VE_Link_Official_Idea_Presentation.pdf](docs/VE_Link_Official_Idea_Presentation.pdf).

> **Software prototype.** Everything here runs in simulation. No hardware has been built. Traffic in the SUMO runs is still a placeholder until our road video is processed, so this README quotes no result numbers. Plan: [docs/PLAN.md](docs/PLAN.md). Design: [docs/TRD.md](docs/TRD.md). AI agents: read [AGENTS.md](AGENTS.md) first.

## 1. The problem

70.8% of India's road deaths in 2024 happened in rural areas (MoRTH, *Road Accidents in India 2024*, Table 7.1), and higher speeds raise both crash risk and injury severity (WHO). Fog and blind curves hide approaching traffic. At a village crossing, a fast car leaves pedestrians and two-wheeler riders less time to react. Sources: [docs/SOURCES.md](docs/SOURCES.md).

## 2. The idea

VehiLink, the in-car software, warns the driver about danger they cannot see yet, and it works without mobile data.

- **Early warning.** Vehicles exchange short radio messages. At a blind curve, a driver is warned about an oncoming vehicle directly by V2V radio, or by a roadside sign when the direct link fails. In fog, a driver could be warned about slower traffic ahead (a proposed extension).
- **Offline mesh.** The device checks the car's speed every 10 seconds. After three speed warnings in a row, it records an incident. Up to four other cars carry copies of the report to a toll reader, which counts it once. Where a roadside unit covers the road, the unit handles the case and sends a private receipt to that car only.
- **Road safety data.** Speeds, warning times and incident IDs could show a road authority the crossings where drivers rarely slow down, without collecting driver identities.

### The parts and where they are in this repository

| Part | What it is for | In this repository | Status |
|---|---|---|---|
| VehiLink software | The main in-car product, running on the car's own unit | `velink/relay.py` (speed checks, report copies), `velink/fog.py`; cars marked `builtin` in `sim/deck.py` | Rules built and tested in simulation. A built-in unit needs a carmaker |
| Phone app | Shows the software working, on a phone, for the demo | `phone/`: scripted drives from the deck, the fog example and a live GPS speed check | Built. A phone has no V2V radio, so copies, receipts and the reader stay in the simulation |
| ESP32 retrofit | Runs the same software in vehicles without a compatible unit | Cars marked `addon` in `sim/deck.py` | Simulated. Hardware proposed (deck page 4), not built |
| ProofSign | Roadside units that protect the road on their own, for every vehicle, radio or not | `velink/unit.py`, `velink/roadside.py`, `velink/lora.py`; the curve run and the village chain | Simulated. Hardware proposed, not built |
| Toll reader | Collects incident reports and counts each one once | `sim/relay.py` (`TollLedger`) | Simulated |

## 3. What the code does, page by page

| Deck page | What the presentation says | In this repository | Status |
|---|---|---|---|
| 2. Fog | Each car broadcasts position, speed, direction and time. The receiver checks the message is recent and the other car is ahead on the same road, compares gap and closing speed, and sounds "Slower vehicle ahead." at once | `velink/fog.py`, `tests/test_fog.py` (the 36 km/h behind 18 km/h, 40 m, 8 s example) | Rule built; not yet in the traffic simulation |
| 3. Blind curve | Direct V2V alert when both cars have radios and are in range; otherwise a roadside unit sees the vehicle by radar, sends a LoRa message to the unit on the other side, and its sign lights. A missing message never means the bend is clear | Curve scenario in `sim/run.py`, units in `velink/unit.py`; `sim/scoring.py` counts each driver as warned in time, late or missed, by roadside units, V2V and both | Built |
| 4. Hardware | ESP32 with ESP-NOW, u-blox MAX-M10S GNSS, OLED and buzzer in the car; radar, SX1262 LoRa radio and LED sign at the roadside; a test reader on a laptop | Radar and LoRa models in `sim/sensors.py` and `velink/lora.py`; parameters in `config/default.toml` | Proposed, not built |
| 5. Speed demo | The device checks speed against a stored limit every 10 s. A reading at or below the limit clears the count; the third reading above it records an incident | `velink/relay.py` (`Onboard`) | Built |
| 6. Offline mesh | Copies pass after 0.8 s of contact to at most four cars, can be forwarded, expire after 3 minutes; the reader counts each incident ID once | `velink/relay.py`, `sim/relay.py` (`RelayRun`, `TollLedger`) | Built |
| 7. Roadside coverage | The roadside unit sends the warnings, the car confirms, and at the third the unit records the case and sends a receipt to that car only. Units exchange the zone limit; nobody else gets the case | `velink/roadside.py`, `sim/relay.py` | Built |
| 8. Driver response | Slowing to 39 km/h resets the counter. A 4-minute cooldown follows the vehicle across zones; a new record needs a return to the limit and three fresh warnings | `velink/relay.py` | Built |
| 9. Data | Totals by place and hour, each incident ID counted once, coverage checked against an independent count | Dashboard pages per sign and per run in `dashboard/` | Partly built: no per-hour totals yet |
| 10. Field validation | Closed-course tests, then a warning-only trial at one village crossing; count late, missed and false alerts | Late and missed counts in the curve experiment | False alerts not counted yet |

`sim/deck.py` replays the presentation's own runs (pages 5 to 8) on a straight road through the same code, and `tests/test_deck.py` checks every time the presentation gives: A-001 at 00:20, Car B's copy at 00:23, the reader's review at 00:50 with two duplicates ignored, the two-hop copy at 00:37 and delivery at 00:45, 3 minutes 20 seconds of cooldown left at 01:00, and A-002 at 04:20.

**Baseline for vehicles without a radio.** Most vehicles on the road today have no VE Link radio. The village scenario keeps an earlier design as a comparison: a chain of four roadside units measures every vehicle by radar, recognises it at the next unit by a hashed FASTag read or by its expected arrival time (`velink/match.py`), and makes a record only after three units in a row. There is no live FASTag link and no fine anywhere in the code.

## 4. How the code is laid out

```
velink/       What would run on a device or a roadside unit: speed checks and relay copies (relay.py),
              roadside zones (roadside.py), fog check (fog.py), the roadside unit (unit.py), matching,
              LoRa airtime, privacy. Pure Python; no SUMO, pandas, Streamlit or OpenCV (a test enforces it).
sim/          SUMO simulation on two real roads (run.py), the presentation's runs (deck.py), the toll
              reader and relay run (relay.py), scoring against what really happened, and experiments.
  network/    The two roads from OpenStreetMap: NH-503 near Una (village) and NH-5 at Kharaban (curve).
  scenarios/  Village, curve and placeholder traffic settings.
phone/        Phone demo of the in-car software: the speed check and fog check copied to JavaScript (rules.js),
              held to velink's own answers (cases.json, written by make_cases.py; tests in rules.test.mjs).
road-video/   Measures vehicle speeds from our own road video; tests matching on two-camera footage.
dashboard/    Streamlit app that replays finished runs and shows results/.
config/       Every model parameter (default.toml); sources in docs/ASSUMPTIONS.md.
tests/        pytest suite.
docs/         The idea presentation, product and design specs, assumptions, sources, decisions, plan.
```

## 5. Setup

Tested on Linux with Python 3.11. SUMO installs from pip (Windows x64, Linux, macOS 15 or later on Apple Silicon). The install needs about 1.4 GB. Run every command from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

## 6. Running it

The presentation's runs (no SUMO needed; writes `sim/out/deck/<name>.json`):

```bash
python sim/deck.py all
```

Traffic simulation on the real roads:

```bash
python sim/run.py --scenario village --seed 1 --minutes 5 --relay   # offline mesh and toll reader, village road
python sim/run.py --scenario curve --seed 1 --minutes 5             # blind curve: roadside units and V2V
python sim/run.py --scenario village --seed 1 --minutes 5           # baseline roadside chain for vehicles without a radio
python sim/experiments.py all --seeds 2 --minutes 20                # quick check of every experiment
python sim/experiments.py all                                       # full sweep: results/<name>.csv and .png, about 4 minutes on 12 threads
```

Change any parameter for one run with `--set section.key=value`, for example `--set relay.forwarding=false` or `--set v2v.share=0.5`.

Phone demo (open http://localhost:8000 on this computer; live GPS needs https or localhost, so use it on a phone through GitHub Pages):

```bash
python -m http.server 8000 -d phone
python phone/make_cases.py      # after changing a rule or config/default.toml
node --test phone/              # the phone's rules against velink's answers (also run by pytest)
```

Dashboard (run the simulation first; the street map needs the internet):

```bash
streamlit run dashboard/app.py
```

Road video (optional; your own footage in `road-video/raw/`, described in `road-video/calibration.json`; raw video is never committed):

```bash
python road-video/speed_from_video.py <video>
python road-video/check.py
python road-video/match_real.py
```

## 7. Experiments

`sim/experiments.py` sweeps each setting over several seeds and counts failures as well as successes:

- `mix` (curve): share of vehicles with V2V from 0 to 100%; each driver in an encounter warned in time, late or missed, by roadside units, V2V and both
- `measure` (village baseline): how closely the measured share of warned drivers who slowed matches the true share
- `fines` (village baseline): false and missed records as radar noise, FASTag read rate and traffic volume change
- `wrongway` (village): wrong-way vehicles detected and false alarms
- `offline` (village): records delivered over LoRa, and their delay, as packet loss rises to 20%
- `rain` (both roads): `mix` and `fines` again with lower radar detection

Results will be added here once real traffic from our road video replaces the placeholder values.

## 8. Bench prototype (from the presentation)

About ₹20,000: ₹16,000 for eight test nodes and ₹4,000 for cables and power. Five nodes stand in for cars, two for roadside units and one for the reader. This covers radio tests with simulated sensor inputs; a road trial needs separate quotes for GNSS, radar, outdoor signs, installation and upkeep.

## 9. Documents

- [Idea presentation (PDF)](docs/VE_Link_Official_Idea_Presentation.pdf)
- [Product requirements](docs/PRD.md), [technical design](docs/TRD.md), [test plan](docs/TEST_PLAN.md)
- [Assumptions](docs/ASSUMPTIONS.md), [sources](docs/SOURCES.md), [prior art](docs/PRIOR_ART.md)
- [Plan](docs/PLAN.md), [tasks](docs/TASKS.md), [decisions](docs/DECISIONS.md), [work log](docs/LOG.md)

## 10. Team

- Aaryav: concept and pitch
- Shaurya: simulation and tests
- Rishabh: review

Credits and sources: [docs/SOURCES.md](docs/SOURCES.md). No licence: all rights reserved by the team.
