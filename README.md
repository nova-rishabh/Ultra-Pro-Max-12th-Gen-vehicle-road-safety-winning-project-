# VE Link (working name)

Roadside units for rural roads through villages: they show speeding drivers their speed, check further down the road whether the same vehicle stayed slow, and record only drivers who ignored the warning. The same units warn about oncoming vehicles at blind curves. Road Safety Hackathon 2027, CoERS IIT Madras with PanIIT. Team T1.

> Work in progress. Plan: [docs/PLAN.md](docs/PLAN.md). Product: [docs/PRD.md](docs/PRD.md). Design: [docs/TRD.md](docs/TRD.md). Tests: [docs/TEST_PLAN.md](docs/TEST_PLAN.md). Tasks: [docs/TASKS.md](docs/TASKS.md). AI agents: read [AGENTS.md](AGENTS.md) first.

## 1. Theme and problem
Theme 1: Safer speeds on rural roads and highways. [TBD: final text from docs/IDEA.md, parts 2 and 3]

## 2. Solution overview
[TBD: from docs/IDEA.md, part 4, plus one diagram]

## 3. How it works
[TBD: the unit, Flow 1 (blind curve), Flow 2 (village stretch), the LoRa hand-off, privacy]

## 4. Setup and run
Tested on Python 3.11 (Windows). SUMO comes from pip; no separate install needed.
```
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
pytest
```
[TBD: commands to run both flows, the experiments and the dashboard, tested on a fresh clone]

## 5. Data and components
[TBD: our road video data (place, date, how speeds were measured), OpenStreetMap roads, simulation assumptions (docs/ASSUMPTIONS.md), unit parts list with cost]

## 6. Results
[TBD: from results/. Every experiment with its conditions and numbers, and where it fails: rain, dusk, two-wheelers without FASTag, close traffic, false fines]

## 7. Demo and pitch
[TBD: video link, deck link]

## 8. Team
- Shaurya: built the software and the simulation.
- Aaryav: idea, road data collection, deck and video.
- Rishabh Kataria: review and coordination.

Credits and sources: [docs/SOURCES.md](docs/SOURCES.md). No licence: all rights reserved by the team.
