# Submission pack

Written Sat 19 Dec 2026 for the Unstop entry (team target: Sun 20 Dec 2026, 9 pm IST; confirm the submission-stage cutoff in Unstop). Every number below comes from a CSV in `results/` or a line in [SOURCES.md](SOURCES.md); the trace is given in brackets after each answer and should **not** be pasted. [FINAL_PLAN.md](FINAL_PLAN.md) still overrides this file.

## A. Idea submission: ready to paste

### Theme
Theme 1: Safer speeds on rural roads and highways.

### Problem (2 to 3 sentences)
India recorded 1,77,175 road deaths in 2024; over-speeding was linked to 70.28% of them and 70.8% happened in rural areas. At village crossings on highways, fast traffic leaves pedestrians and two-wheeler riders little time, yet these roads rarely have speed cameras and nobody records how fast traffic really is at a given crossing. India's draft V2V rule covers only vehicles made from October 2028.

> Trace: MoRTH, Road Accidents in India 2024, Tables 3.1 and 7.1 (SOURCES.md, Road deaths). V2V: India's draft rule of 3 Aug 2026 (SOURCES.md, V2V in India).

### Road users and location affected
Pedestrians, cyclists and two-wheeler riders crossing or turning at village junctions on rural national and state highways, and every driver approaching them. Our simulation location is a village crossing on NH-503 near Una, Himachal Pradesh (road shape from OpenStreetMap), with a blind bend on NH-5 at Kharaban as a second case. Road authorities (PWD, NHAI) are the buyers; owners of older vehicles are optional users of the retrofit box.

### Proposed solution
VehiLink has three parts that measure and warn; nothing fines or identifies anyone.
(A) A solar radar sign measures each approaching vehicle 40 m before the sign and, the moment it is over the limit, shows "SLOW DOWN", with the driver's speed when the reading can only be theirs. It tracks every vehicle, so a slow car does not hide a speeder behind it, and it works with zero equipped vehicles.
(B) A second radar measures speed at the crossing, 210 m after the sign in the model (250 m from the first speed-check line). The simulation alternates 10-minute windows. The proposed field pilot would randomise sign-on and sign-off blocks and compare speeds across all vehicles at the crossing.
(C) An optional ESP32 retrofit box (about ₹606 in parts) lets vehicles without a factory V2V radio swap short hazard alerts over ESP-NOW, with no router or SIM. Alerts carry four priorities and an expiry time; a missing alert means "no information", never "all clear". It is a prototype: alerts are not yet authenticated, so it would be tested off public roads first.

### Novelty versus existing approaches
Speed feedback signs exist and cut speeds at the sign, but drivers can brake at the sign and speed up after it, and in our prior-art search we found no product that checks speeds further down the road. Blind-bend warning poles also exist (for example Roads that Honk on the Jammu-Srinagar highway), and we credit them. What we did not find elsewhere: (1) a sign paired with its own downstream recheck at the crossing, run in randomised sign-on and sign-off windows so a pilot can estimate the effect at each site; (2) an offline alert format for low-cost retrofit boxes, with four priorities, an expiry time and where the alert applies, load-tested in a radio model with 500 vehicles in range, which could bridge the years before factory V2V reaches most of the fleet.

> Trace: PRIOR_ART.md (part-by-part survey; "checking the same vehicle further down the road" not found); SOURCES.md, Existing systems.

### Measurable road-safety impact
We measure crossing speeds, not crashes, and claim no crash reduction. In a SUMO simulation of the NH-503 crossing with placeholder traffic, replaying the same traffic twice over 10 seeds, the share of vehicles above the 40 km/h limit fell from 77.3% with the posted limit only to 53.7% with the sign on; mean speed fell from 46.9 to 43.5 km/h and 85th-percentile speed from 56.4 to 53.4 km/h. This depends on an assumed driver response (30% of warned drivers slow), set to match the published 2 to 4 mph fall at feedback signs; at 20% and 50% response the share is 62.3% and 39.8%. Our modelled drop is larger than published curve-sign studies found, so we treat it as optimistic. In every case the recheck sensor's figure stayed within 3.6 points of the true share, so a pilot can measure the real effect. If warned drivers speed up again within about 20 s, the effect at the crossing disappears in the model, so a pilot must measure how long drivers stay slow.

> Trace: results/crossing.csv (share_over, mean_kmh, p85_kmh, true_share_over; sign never vs always, driver_response 0.2/0.3/0.5; largest gap 3.55 points). results/rebound.csv (release_after_s 20: 77.3%; 23: 66.5%). NHTSA DOT HS 813 170-A and Hallmark (Iowa State, 2014): SOURCES.md, Added 18 Dec.

### Supporting data or field evidence
- Road deaths and over-speeding: MoRTH, Road Accidents in India 2024.
- Effect of speed feedback signs: NHTSA meta-analysis DOT HS 813 170-A (2021), speeds at the sign fell 2 to 4 mph; Hallmark, Iowa State (2014), 22 curve sites, share 5 mph or more over fell 12 to 20% at the start of the curve.
- Bench test on 19 December 2026. An ESP32 DevKit sent 100 alerts per run to an ESP32-C3 over a direct ESP-NOW link. The receiver accepted all 300 unique alerts across two standard runs and one long-range mode run, with zero duplicates or queue drops. We used bench sketches and did not measure the distance. These runs establish delivery on the bench only. The complete units remain unbuilt.
- Road simulation. We ran SUMO on OpenStreetMap road layouts with placeholder traffic for 60 minutes per seed across 10 seeds. We collected no road footage or field measurements.
- Radio simulation. We modelled 500 vehicles, with up to two broadcasts per alert. On one channel, priority queuing cut the mean 95th-percentile delay for successful urgent alerts from 44 to 5 ms. Their success rate fell from 84.0% to 82.4%. With three independent groups, each on its own channel, priority queuing reached 97.7% within each group on average. With 10 Hz position beacons on one channel and no priority, under 0.1% succeeded. We counted each alert once if a copy finished without a collision before expiry and averaged five 30-second runs.
- Where it fails: in heavy rain (radar detection assumed 80%) only 79% of vehicles get a crossing reading; at a blind bend with a 70 m radar range, both drivers in an encounter are warned in time in only 37.4% of encounters (59.9% at 100 m). Individual vehicle matching between the two units is weak (17.8% of confident matches in sign-on windows are wrong), so no impact claim uses it. Night is untested.

> Trace: results/crossing.csv, recheck.csv (sign_on True, wrong_matches / confident), radio_load.csv (vehicles 500, priority highest, modes 'priorities', 'priorities + 3 channels', 'position beacons 10 Hz, first come first served'), crossing_rain.csv (p_detect 0.8), bend.csv (pairs_both / pairs at radar_range_m 70 and 100); results/VehiLink_Three_Run_Results.csv (attempts, unique_received, duplicates per run); SOURCES.md.

### Deployment feasibility and rough cost
Priced parts (Indian retail, 18 and 19 Dec 2026): sign unit ₹5,862 (with a 2 x 2 P10 display for 320 mm digits), recheck unit ₹3,502, so ₹9,364 per crossing before batteries; retrofit box ₹606 (₹892 with GPS). Batteries, enclosures, mounting, charge controller, installation, calibration and upkeep are not priced yet. Each unit is designed for a 20 W solar panel and a 12 V battery of at least 10 Ah, with final sizing pending a 24-hour load measurement. The design does not rely on mains power or a mobile network. Firmware for both boxes is written and compiles but is untested on boards; a two-board bench test of the alert format passed (300 of 300 delivered, bench sketches, not the full box firmware), and the full units are not built yet. Before a pilot we must settle which row of the DoT 865 to 868 MHz licence-exemption rule (G.S.R. 853(E), 2021) the LoRa link falls under, and add adaptive power control. A pilot needs road-authority approval for one crossing, a measured traffic baseline, and a few weeks of randomised sign-on and sign-off blocks (docs/PILOT.md).

> Trace: README section 5; hardware/README.md (Parts and prices, Power budget); docs/PILOT.md section 6; deck/numbers.csv (cost_sign, cost_recheck, cost_site); SOURCES.md, Hardware and cost check and Radio band.

### Links to paste
- Repository: https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project- (or `https://github.com/nova-rishabh/vehilink` after the rename in section D)
- Live site: https://vehilink.vercel.app · Simulator: https://vehilink.vercel.app/simulator/
- Project ZIP: [TBD, Google Drive folder containing the complete ZIP and README; verify signed-out access]
- Video: [TBD, separate viewable Google Drive video link; at most 2 minutes]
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
| README 4. Setup and run | README.md section 4 | done |
| README 5. Datasets or components with costs | README.md section 5, hardware/README.md | done |
| README 6. Test results, conditions, limitations (night, rain, rural) | README.md section 6, "Where it fails" table | done; night untested and said so; ESP-NOW bench result 300/300 added |
| README 7. Demo and pitch links | README.md section 7 | draft: video link TBD; deck linked (docs/VehiLink_Pitch.pdf, .pptx) |
| README 8. Team contributions | README.md section 8 | done |
| Proof of concept reproducible from the repo | [Simulation checks](../scripts/reproduce.py) in README section 4 and [separate instructions for scoring the recorded bench logs](../results/README.md#verify-the-counts) | done |
| Everything in the video runs from the repo | Video script must use only the site, simulator, `results/` charts and `animation/` | draft: check against the final cut |
| Video, 2 minutes max (20 s problem, 70 s solution, 30 s impact) | [Video script and render instructions](VIDEO_SCRIPT_FINAL.md) | draft (upload link missing; preset radio card at 1:13–1:26 is stale, so omit it or refresh it from the final CSV before rendering) |
| Pitch deck, 10 slides or fewer | docs/VehiLink_Pitch.pdf / .pptx (10 slides, figures traced in deck/numbers.csv) | done (slides 6 and 8 and their notes include the [bench results](../results/README.md)) |
| Live demo | https://vehilink.vercel.app, /simulator/ | live on an older build; updated GitHub results and deck are the reference until redeployment |
| Hardware: design files | hardware/README.md, hardware/wiring_*.svg, box guide PDF referenced in SOURCES.md | done (design, not built) |
| Hardware: wiring diagrams | hardware/wiring_retrofit.svg, hardware/wiring_sign.svg | done (design, not yet built) |
| Hardware: parts list with costs | README section 5, hardware/README.md | done; enclosures and installation not priced |
| Hardware: firmware | firmware/retrofit, firmware/sign | done (both compile with PlatformIO, neither has been tested on boards) |
| Hardware: build photos | No photos in the submission pack | **missing** (the bench logs document delivery only) |
| Hardware low cost and safe | hardware/README.md, Safety (5 V and 12 V only, fused adapter, 14 dBm) | done (by design; not tested) |
| Bench test result | [Three-run CSV](../results/VehiLink_Three_Run_Results.csv) · [Logs, sketches and scorer](../results/VehiLink_Three_Run_Evidence.zip?raw=true) · [Method and limits](../results/README.md) | **done** (300/300 unique alerts received, one hop, two boards, distance unmeasured) |
| Credits for every dataset, model and library | docs/SOURCES.md (Tools and credits), README section 8, site footer | done |
| No crash-reduction claim; simulation labelled | README banner and section 6; site banner and "Simulation" pills | done |
| No fines or FASTag in the submission | README, site and results show none (old code kept, per FINAL_PLAN) | done |
| Pilot readiness: approvals, site choice, metric, cost per site | docs/PILOT.md | done (proposal; installation, calibration, batteries and upkeep not priced) |

## C. Rubric self-score

Our own honest estimate, to show where to spend the last hours. Not a prediction.

| Criterion (weight) | Estimate | Why | What would raise it |
|---|---:|---|---|
| Impact (25) | 14 | Large, well-sourced problem; result is a speed proxy from simulation with placeholder traffic, and the sign-on share is optimistic | Measured traffic at one real crossing; state per-site reach (vehicles per day passing a sign) |
| Proof of concept (20) | 9 | Reproducible simulation, compiled firmware and 300/300 alerts delivered on two boards using bench sketches | Add photos of the setup, test the full firmware and measure delivery at known distances |
| Novelty (10) | 6 | Built-in downstream recheck and an offline priority alert format; feedback signs and bend warnings already exist | Lead the deck and video with the recheck idea: "every sign measures its own effect" |
| Technical soundness (10) | 8 | Message model with expiry and priorities, load model at 500 vehicles, radio rule quoted from the gazette, failure cases counted | Resolve the Table I / II question; LD2451 frame parser |
| Problem and evidence (10) | 8 | MoRTH 2024 tables, NHTSA and Iowa State studies | A site photo or a count at a real crossing |
| Feasibility and pilot readiness (10) | 7 | Priced parts, solar, no network; pilot plan written ([PILOT.md](PILOT.md)): approvals, site choice, randomised blocks, primary metric, cost per site | Quote installation, calibration, batteries and upkeep; a letter of interest from a road owner |
| Video (10) | ? | Draft in progress | Keep to 2:00 in the 20/70/30 order; show the simulator and the crossing chart; say "simulation" on screen |
| Scale and cost (5) | 3.5 | ₹9,364 in priced parts per crossing before batteries (PILOT.md section 6), against £40,000 to £45,000 for one UK fixed average-speed camera; installation unpriced | Quotes for installation, calibration and upkeep per site |

The remaining gaps are full-device testing, measured road traffic and the installed cost of a pilot. The bench test confirms direct alert delivery in one setup. It does not establish range, in-car performance or a change in driver behaviour.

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
- Check the final PDF and PowerPoint together before submitting. Slides 6 and 8 report the 300/300 bench result. Range and full-device tests remain open.
- Add a photo of the two-board setup if available. Label it as a bench test and keep photos of complete units outstanding until those units are built.
- The repository rename (section D), if Rishabh agrees.
- A Vercel redeploy after merging, so the site's new hero links go live.
