# Task list

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (tasks for the FASTag and fines design). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Every task, its owner, its day and what "done" means. Tick the box in the same pull request that finishes the task. Design: [TRD.md](TRD.md). Tests: [TEST_PLAN.md](TEST_PLAN.md).

Owners: **S** Shaurya (code), **A** Aaryav (creative and everything else), **R** Rishabh (review, merge, submit).

## Tue 15 Dec
- [x] T01 S: Clone, `pip install -r requirements.txt`, `pytest` passes on the skeleton. Note OS and Python version in LOG.md.
- [x] T02 S: Check SUMO works: `python -c "import libsumo"` and `sumo --version`. If `libsumo` fails, switch to `traci` and log it.
- [x] T03 S: Pick scenario A (curve) and scenario B (village) roads per TRD section 5. Write name, lat/lon and why in DECISIONS.md. Ask Aaryav where he'll film; prefer B = the filmed road.
- [x] T04 S: `velink/privacy.py`, `velink/rules.py` with their tests passing.
- [x] T05 S: `velink/match.py` and `velink/lora.py` with their tests passing.
- [ ] T06 A: Find two filming spots about 250 m apart on the same fast road (roof or shop, owner's OK): A at a speed-limit or village-entry sign, B after it. Find a second person to hold phone B. Measure the landmarks in each view and the A-to-B distance. Tell Shaurya the road.
- [ ] T07 A: First pass of IDEA.md wording (parts 1 to 5).
- [ ] T08 A: Deck outline: 10 slide titles and one line each.
- [ ] T09 R: Review and merge T04, T05.

## Wed 16 Dec
- [x] T10 S: `velink/unit.py` (curve, stretch, gateway) with `tests/test_unit.py` passing.
- [x] T11 S: Build both SUMO networks from OSM; commit the OSM file, `.net.xml` and the commands in `sim/network/README.md`.
- [x] T12 S: `sim/sensors.py`, `sim/truth.py`, `sim/run.py` for the village scenario: smoke test passes (TEST_PLAN 2).
- [ ] T13 A: Film 1 hour daytime on both phones at once, synced by a phone-call countdown, plus 15 min dusk on phone A (PLAN.md section 8). Note 5 easy-to-spot vehicles passing both. Hand count by vehicle class for 15 minutes. **By 6 pm.**
- [ ] T14 A: Hand-time 30 vehicles: crossing frame at each landmark, into `road-video/ground_truth.csv`. Hand-match 30 other vehicles between video A and video B (frame in each), into `road-video/ground_truth_match.csv`.
- [ ] T15 A: Cost table: radar, microcontroller, LoRa radio, UHF FASTag reader, camera, LED sign, solar panel and battery, pole, enclosure, with real prices and links.
- [ ] T16 R: Review and merge T10 to T12.

## Thu 17 Dec
- [x] T17 S: Flow 2 end to end in SUMO: pass reports, matching, signs, drivers, violations to the gateway, authority inbox.
- [x] T18 S: Flow 1 end to end in SUMO on the curve: detections, signs, encounters and "warned in time" in truth.
- [ ] T19 S: `road-video/speed_from_video.py` and `check.py` on both videos; real traffic into `traffic.toml` (placeholders gone).
- [ ] T19b S: `road-video/match_real.py` (TRD section 7): real matching test, `results/realmatch.csv`.
- [ ] T20 A: Video script (20 s problem, 70 s working solution, 30 s impact), shown to Rishabh before recording.
- [ ] T21 A: Deck draft.
- [ ] T22 R: **50% check, night:** run both flows end to end. If either fails, cut per PLAN.md section 10 tonight and log it in DECISIONS.md.

## Fri 18 Dec
- [x] T23 S: `sim/experiments.py`: `mix`, `measure`, `fines` (never cut), then `offline`, `rain`, `wrongway`.
- [x] T24 S: `dashboard/app.py` replaying one run of each scenario.
- [ ] T25 S: README sections 3 to 6 (how it works, setup and run, data and components, results with failures).
- [ ] T26 A: Screen recordings of the dashboard and the simulation; edit the video.
- [ ] T27 A: Finish the deck with real results; finish IDEA.md parts 6 to 8 with results and the cost table.
- [ ] T28 R: Review everything; final wording of IDEA.md.

## Sat 19 Dec
- [ ] T29 S: Fixes from review; fresh-clone test (TEST_PLAN 5).
- [ ] T30 A: Final video (2 minutes or less) uploaded unlisted; final deck as PDF.
- [ ] T31 R: Release checks (TEST_PLAN 5, PRD section 7). Everything ready by 9 pm.

## Sun 20 Dec
- [ ] T32 R: Submit on Unstop early in the day; check every link from a private window.
