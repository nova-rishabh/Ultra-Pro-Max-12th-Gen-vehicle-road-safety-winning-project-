# Submission pack

Written Sat 19 Dec 2026 for the Unstop entry (deadline Sun 20 Dec 2026, 11:59 pm IST; we submit by 9 pm). Every number below comes from a CSV in `results/` or a line in [SOURCES.md](SOURCES.md); the trace is given in brackets after each answer and should **not** be pasted. [FINAL_PLAN.md](FINAL_PLAN.md) still overrides this file.

## A. Idea submission: ready to paste

### Theme
Theme 1: Safer speeds on rural roads and highways.

### Problem (2 to 3 sentences)
India recorded 1,77,175 road deaths in 2024; over-speeding was linked to 70.28% of them and 70.8% happened in rural areas. At village crossings on highways, fast traffic leaves pedestrians and two-wheeler riders little time, yet these roads rarely have speed cameras and nobody records how fast traffic really is at a given crossing. India's draft V2V rule covers only vehicles made from October 2028.

> Trace: MoRTH, Road Accidents in India 2024, Tables 3.1 and 7.1 (SOURCES.md, Road deaths). V2V: India's draft rule of 3 Aug 2026 (SOURCES.md, V2V in India).

### Road users and location affected
Pedestrians, cyclists and two-wheeler riders crossing or turning at village junctions on rural national and state highways, and every driver approaching them. Our test site is a village crossing on NH-503 near Una, Himachal Pradesh (road shape from OpenStreetMap), with a blind bend on NH-5 at Kharaban as a second case. Road authorities (PWD, NHAI) are the buyers; owners of older vehicles are optional users of the retrofit box.

### Proposed solution
VehiLink has three parts that measure and warn; nothing fines or identifies anyone.
(A) A solar radar sign measures each approaching vehicle 40 m before the sign and, the moment it is over the limit, shows the driver's speed and "SLOW DOWN". It works with zero equipped vehicles.
(B) A recheck radar 250 m on, at the crossing, measures speed again. The sign switches on and off in alternating 10-minute windows, so the recheck shows whether the warning actually changed crossing speeds.
(C) An optional ESP32 retrofit box (about ₹606 in parts) lets vehicles without a factory V2V radio swap short hazard alerts over ESP-NOW, with no router or SIM. Alerts carry four priorities and an expiry time; a missing alert means "no information", never "all clear".

### Novelty versus existing approaches
Speed feedback signs exist and cut speeds at the sign, but drivers can brake at the sign and speed up after it, and in our prior-art search we found no product that checks speeds further down the road. Blind-bend warning poles also exist (for example Roads that Honk on the Jammu-Srinagar highway), and we credit them. What we did not find elsewhere: (1) a sign paired with its own downstream recheck at the crossing, run in randomised sign-on and sign-off windows so every site measures its own effect; (2) an offline, priority-based alert format for low-cost retrofit boxes, sized so it still fits the channel with 500 vehicles in range, which bridges the years before factory V2V reaches most of the fleet.

> Trace: PRIOR_ART.md (part-by-part survey; "checking the same vehicle further down the road" not found); SOURCES.md, Existing systems.

### Measurable road-safety impact
We measure crossing speeds, not crashes, and claim no crash reduction. In a SUMO simulation of the NH-503 crossing with placeholder traffic, replaying the same traffic twice over 10 seeds, the share of vehicles above the 40 km/h limit fell from 77.3% with the posted limit only to 53.7% with the sign on; mean speed fell from 46.9 to 43.5 km/h and 85th-percentile speed from 56.4 to 53.4 km/h. This depends on an assumed driver response (30% of warned drivers slow), set to match the published 2 to 4 mph fall at feedback signs; at 20% and 50% response the share is 62.3% and 39.8%. Our modelled drop is larger than published curve-sign studies found, so we treat it as optimistic. In every case the recheck sensor's figure stayed within 4 points of the true share, so a pilot can measure the real effect.

> Trace: results/crossing.csv (share_over, mean_kmh, p85_kmh, true_share_over; sign never vs always, driver_response 0.2/0.3/0.5). NHTSA DOT HS 813 170-A and Hallmark (Iowa State, 2014): SOURCES.md, Added 18 Dec.

### Supporting data or field evidence
- Road deaths and over-speeding: MoRTH, Road Accidents in India 2024.
- Effect of speed feedback signs: NHTSA meta-analysis DOT HS 813 170-A (2021), speeds at the sign fell 2 to 4 mph; Hallmark, Iowa State (2014), 22 curve sites, share 5 mph or more over fell 12 to 20% at the start of the curve.
- Our evidence is simulation only: SUMO on real OpenStreetMap road shapes, 10 seeds of 60 minutes, placeholder traffic. No road footage was filmed and no hardware has been built. Radio model: with 500 vehicles in range, priority queuing delivered all Highest-priority alerts with 95% inside 12 ms; continuous 10 Hz position beacons let only 0.6% through.
- Where it fails: in heavy rain (radar detection assumed 80%) only 79% of vehicles get a crossing reading; at a blind bend, 67% of drivers are warned in time with a 70 m radar range. Night is untested.

> Trace: results/crossing.csv, recheck.csv, radio_load.csv (vehicles 500, priority highest), crossing_rain.csv (p_detect 0.8), bend.csv (radar_range_m 70); SOURCES.md.

### Deployment feasibility and rough cost
Priced parts (Indian retail, 18 Dec 2026): sign unit ₹4,139, recheck unit ₹3,549, so about ₹7,688 per crossing; retrofit box ₹606 (₹892 with GPS). Enclosures, mounting, charge controller, calibration and upkeep are not priced yet. Units run on a 5 W solar panel and a 12 V battery and need no mains power or mobile network. Firmware for both boxes is written and compiles but is untested on boards. Before a pilot we must settle which row of the DoT 865 to 868 MHz licence-exemption rule (G.S.R. 853(E), 2021) the LoRa link falls under, and add adaptive power control. A pilot needs road-authority approval for one crossing, a measured traffic baseline, and a few weeks of alternating sign-on and sign-off windows.

> Trace: README section 5; hardware/README.md; SOURCES.md, Hardware and cost check and Radio band.

### Links to paste
- Repository: https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project- (or `https://github.com/nova-rishabh/vehilink` after the rename in section D)
- Live site: https://vehilink.vercel.app · Simulator: https://vehilink.vercel.app/simulator/
- Video: [TBD, unlisted YouTube or Drive]
- Deck: docs/VehiLink_Pitch.pdf

## B. Checklist: every official requirement

Status: **done** (in the repo now), **draft** (exists, not final), **missing** (a human must provide it).

| Requirement | Where it is met | Status |
|---|---|---|
| Idea text: theme, problem, users and location, solution, novelty, impact, evidence, feasibility and cost | Section A of this file | done (paste into Unstop) |
| Public repository | GitHub, nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project- | done; rename recommended (section D) |
| README 1. Theme and problem | README.md section 1 | done |
| README 2. Solution overview and end users | README.md section 2 | done |
| README 3. How it works (approach, architecture, components) | README.md section 3 | done |
| README 4. Setup and run | README.md section 4 | done (being rewritten by another agent) |
| README 5. Datasets or components with costs | README.md section 5, hardware/README.md | done |
| README 6. Test results, conditions, limitations (night, rain, rural) | README.md section 6, "Where it fails" table | done; night untested and said so |
| README 7. Demo and pitch links | README.md section 7 | draft: video link TBD; deck PDF pending |
| README 8. Team contributions | README.md section 8 | done |
| Proof of concept reproducible from the repo | README section 4 commands; `pytest`; `results/` written by scripts only | done |
| Everything in the video runs from the repo | Video script must use only the site, simulator, `results/` charts and `animation/` | draft: check against the final cut |
| Video, 2 minutes max (20 s problem, 70 s solution, 30 s impact) | animation/renders/vehilink_submission_draft.mp4; script docs/VIDEO_SCRIPT_FINAL.md | draft (other agents building it); upload link missing |
| Pitch deck, 10 slides or fewer | docs/VehiLink_Pitch.pdf / .pptx (being made); current docs/VehiLink_Standalone.pdf | draft |
| Live demo | https://vehilink.vercel.app, /simulator/ | done (redeploy after merge so the hero links appear) |
| Hardware: design files | hardware/README.md, hardware/wiring_*.svg, box guide PDF referenced in SOURCES.md | done (design, not built) |
| Hardware: wiring diagrams | hardware/wiring_retrofit.svg, hardware/wiring_sign.svg | done (design, not yet built) |
| Hardware: parts list with costs | README section 5, hardware/README.md | done; enclosures and installation not priced |
| Hardware: firmware | firmware/retrofit, firmware/sign | done: compiles with PlatformIO, untested on boards |
| Hardware: build photos | none | **missing**: no hardware was built; the README and hardware/README.md say so |
| Hardware low cost and safe | hardware/README.md, Safety (5 V and 12 V only, fused adapter, 14 dBm) | done (by design; not tested) |
| Bench test result | hardware/bench_log.py ready; results/bench.csv absent | missing (no boards) |
| Credits for every dataset, model and library | docs/SOURCES.md (Tools and credits), README section 8, site footer | done |
| No crash-reduction claim; simulation labelled | README banner and section 6; site banner and "Simulation" pills | done |
| No fines or FASTag in the submission | README, site and results show none (old code kept, per FINAL_PLAN) | done |
| Pilot readiness: approvals, site choice, metric, cost per site | docs/PILOT.md | done (proposal; installation, calibration, batteries and upkeep not priced) |

## C. Rubric self-score

Our own honest estimate, to show where to spend the last hours. Not a prediction.

| Criterion (weight) | Estimate | Why | What would raise it |
|---|---:|---|---|
| Impact (25) | 14 | Large, well-sourced problem; result is a speed proxy from simulation with placeholder traffic, and the sign-on share is optimistic | Measured traffic at one real crossing; state per-site reach (vehicles per day passing a sign) |
| Proof of concept (20) | 9 | Reproducible simulation, 210+ tests, compiled firmware; nothing physical, no field data | **Weakest.** Two ESP32 boards on a bench (about ₹824 in boards) running `hardware/bench_log.py`, with photos; even one board flashed and filmed |
| Novelty (10) | 6 | Built-in downstream recheck and an offline priority alert format; feedback signs and bend warnings already exist | Lead the deck and video with the recheck idea: "every sign measures its own effect" |
| Technical soundness (10) | 8 | Message model with expiry and priorities, load model at 500 vehicles, radio rule quoted from the gazette, failure cases counted | Resolve the Table I / II question; LD2451 frame parser |
| Problem and evidence (10) | 8 | MoRTH 2024 tables, NHTSA and Iowa State studies | A site photo or a count at a real crossing |
| Feasibility and pilot readiness (10) | 7 | Priced parts, solar, no network; pilot plan written ([PILOT.md](PILOT.md)): approvals, site choice, randomised blocks, primary metric, cost per site | Quote installation, calibration, batteries and upkeep; a letter of interest from a road owner |
| Video (10) | ? | Draft in progress | Keep to 2:00 in the 20/70/30 order; show the simulator and the crossing chart; say "simulation" on screen |
| Scale and cost (5) | 3.5 | About ₹7,688 in parts per crossing (₹9,364 before batteries after the 19 Dec design review, PILOT.md section 6), against £40,000 to £45,000 for one UK fixed average-speed camera; installation unpriced | Quotes for installation, calibration and upkeep per site |

Weakest areas, in order: proof of concept (no hardware, no field data), impact (placeholder traffic), feasibility (pilot plan written in PILOT.md, but installation, calibration, batteries and upkeep not priced). The cheapest fix with the largest effect is a two-board bench test with photos, if boards can be had by Sunday afternoon.

## D. Rename the repository (owner: nova-rishabh)

The name `Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project-` is the first thing a judge sees in the link, and it reads as a joke. We recommend renaming it to `vehilink` before submitting. FINAL_PLAN section 7 tells agents not to rename the repo; this is a recommendation for the owner to decide, not something an agent should do.

GitHub redirects the old URL (web, clone, push and pull) to the new one, so existing links keep working unless someone later creates a new repository with the old name.

Steps (owner only, about 5 minutes):
1. On GitHub, open the repository, then **Settings → General → Repository name**. Type `vehilink` and click **Rename**.
2. Every teammate, in each local clone: `git remote set-url origin https://github.com/nova-rishabh/vehilink.git`, then `git remote -v` to check.
3. Update the link in code and docs, in one small pull request: `REPO_URL` in `dashboard/static_site.py`, and the box-guide link in `docs/SOURCES.md` (section "ESP32 retrofit in the pitch deck"). Search with `git grep -n "Ultra-Pro-Max"`.
4. Vercel: open the project's **Settings → Git** and check it still shows the connected repository; reconnect if not. Then redeploy so the site footer and hero link to the new URL.
5. GitHub Pages (the `gh-pages` branch), if used: Pages URLs are **not** redirected; update any link that points at the old Pages address.
6. Check the deck and video for the old URL or a QR code to it. The old link still redirects, so this is cosmetic, but a new QR code is cleaner.
7. Paste the new URL into Unstop.

## E. What a human must provide

- The 2-minute video, uploaded unlisted, and its link in README section 7, `VIDEO_URL` in `dashboard/static_site.py`, and Unstop.
- The final deck at docs/VehiLink_Pitch.pdf (and .pptx).
- Build photos: none exist, because nothing was built. Either build and photograph the retrofit bench test, or leave the honest "not built" statement as it is.
- The repository rename (section D), if Rishabh agrees.
- A Vercel redeploy after merging, so the site's new hero links go live.
