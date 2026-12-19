# Demo video script (task T20)

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (working name VE Link and the mix, fines and measure charts, which are no longer used). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Two minutes or less: 20 s problem, 70 s working solution, 30 s impact. Flow 2 (village stretch) leads; Flow 1 (blind curve) is secondary (DECISIONS.md, 15 Dec).

Rules for this script (PLAN.md sections 11 and 12, AGENTS.md):
- Every shot is something that runs from this repository: a terminal command, a dashboard page, or a chart in `results/`. No mock-ups, no stock footage of hardware we haven't built.
- Every number on screen or in the voice-over comes from `docs/SOURCES.md` (cited in brackets below) or from `results/`. Anything not there yet is [TBD]. Never record a number from a result row marked `placeholder` (the dashboard shows those under a red banner).
- No raw road video: number plates and faces. At most a blurred clip, if one is committed.
- Status: draft for Rishabh's review before recording.

## Before recording
```
python sim/network/build.py
python sim/run.py --scenario village --seed 1 --minutes 10
python sim/run.py --scenario curve --seed 1 --minutes 10
python sim/experiments.py all
streamlit run dashboard/app.py
```
The real roads are in (T03). Record only after the real traffic (T19) is in too, so no red placeholder banner is on screen. If it isn't in by recording day, say so on screen ("real road, placeholder traffic") and show no numbers from those runs.

## 0:00 to 0:20, the problem (20 s)

| Time | Shot | Voice-over | On-screen text |
|---|---|---|---|
| 0:00 to 0:08 | Title card, then a still map of a highway running through a village (OpenStreetMap, credited) | "In 2023, over-speeding was linked to 68.1% of India's road deaths, and most deaths happen on rural roads." | "68.1% of road deaths linked to over-speeding, 2023 [MoRTH via PTI]" · "Rural areas: 70.8% [event page]" |
| 0:08 to 0:15 | Text card | "Where a fast highway runs through a village, a speed sign can warn a driver. But drivers brake at the sign and speed up again after it, and nothing checks." | "Drivers brake at the sign, then speed up after it [French Senate report r16-644, 2016]" |
| 0:15 to 0:20 | Text card | "And a draft rule would require V2V radios only in new vehicles, from October 2028." | "V2V only in new vehicles from 1 Oct 2028 (draft rule) [MoRTH draft, 3 Aug 2026]" |

Check before recording: the 68.1% and 70.8% figures are marked in SOURCES.md as needing the primary document and the year. Confirm both, or drop them. Also check the US DOT wording behind the 4% figure: PRIOR_ART.md says "both vehicles in a crash", SOURCES.md says "benefit".

## 0:20 to 1:30, the working solution (70 s)

| Time | Shot | Voice-over |
|---|---|---|
| 0:20 to 0:30 | Terminal: `python sim/run.py --scenario village --seed 1 --minutes 10` (finishes in seconds) | "VE Link is a chain of solar roadside units. Here, four of them run our real unit software inside a traffic simulation of a built-up stretch of National Highway 503 near Una, Himachal Pradesh." |
| 0:30 to 0:40 | Dashboard, **Map** page | "Each unit sees every vehicle with radar, with or without V2V, and talks to the next unit over LoRa radio, with no mobile network." |
| 0:40 to 0:58 | Dashboard, **Village** page: per-sign table, then the "Every pass" chart | "A speeding driver sees their own speed. The next unit recognises the same vehicle, by its hashed FASTag or by when it should arrive, and checks whether it stayed slow. So every sign measures its own effect: here, the share of warned drivers who slowed by the next unit was [TBD from a non-placeholder run]." |
| 0:58 to 1:10 | Dashboard, **Records** page: authority inbox with hashed IDs | "Only a driver still over the limit at three units in a row gets a violation record, passed unit to unit to the nearest police post. Tag IDs are hashed, and everyone else's are deleted." |
| 1:10 to 1:22 | Dashboard, **Curve** page: encounters table and timeline | "The same units also warn at blind curves: a unit sees a vehicle coming and the sign on the other side warns the oncoming driver." |
| 1:22 to 1:30 | Terminal: `python road-video/check.py` output (no video frames) | "The traffic in the simulation comes from our own road video: [TBD] vehicles, with speeds measured by our software to within [TBD] km/h of hand timing." |

## 1:30 to 2:00, impact (30 s)

| Time | Shot | Voice-over | On-screen text |
|---|---|---|---|
| 1:30 to 1:42 | Dashboard, **Results** page: `mix` chart | "With V2V alone, both vehicles need it: with 20% of vehicles equipped, only 4% of crashes have it on both sides. Our units warned [TBD] of hidden-vehicle encounters in time, with no V2V at all." | "20% of vehicles equipped: both have V2V in 4% of crashes [US DOT, 2020]" · units alone: [TBD from results/mix.csv] |
| 1:42 to 1:52 | Dashboard, **Results** page: `fines` and `measure` charts | "We count our failures too: false fines [TBD from results/fines.csv], and how close each sign's measured effect is to the truth [TBD from results/measure.csv]." | [TBD] |
| 1:52 to 2:00 | Closing card | "Solar, offline, and built from parts that exist today. VE Link, Team T1." | "Cost per unit: [TBD from the cost table]" · repository link |

## Shot list (all run from the repo)
1. Terminal: `python sim/run.py --scenario village --seed 1 --minutes 10`.
2. Dashboard pages: Map, Village, Records, Curve, Results (`streamlit run dashboard/app.py`).
3. Terminal: `python road-video/check.py` (CSV output only).
4. Charts: `results/mix.png`, `results/fines.png`, `results/measure.png` (inside the Results page).
5. Text cards: numbers from `docs/SOURCES.md` only, each with its source on screen.
