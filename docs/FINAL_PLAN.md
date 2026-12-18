# Final plan: build to this

Written Fri 18 Dec 2026, 8 pm IST, for Shaurya's Claude. **This file overrides PLAN, PRD, TRD, IDEA, TASKS and VIDEO_SCRIPT wherever they disagree.** Read it, then AGENTS.md, then start at section 5.

Sources: the call with Angad sir on 17 Dec (transcript and meeting notes), and Aaryav's "Final idea review" of what that call agreed (17 Dec, 3 pages). The official event page was re-read on 18 Dec.

## 1. What changed, in one place

The design agreed on 17 Dec has **three parts**. It measures and warns. It does not fine anyone.

| Keep and build | Drop from the submission (leave the code, never present it) |
|---|---|
| **A. Roadside sign unit**: radar measures approaching vehicles, and a public sign shows speed feedback and the warning. Works with **zero** equipped vehicles. | FASTag reading, fines and the 3-units-in-a-row violation chain |
| **B. Downstream recheck unit**: a second sensor measures speed again at the crossing, to check whether the warning worked. | The toll reader, 4-carrier relay counting, incident IDs and private receipts |
| **C. ESP32 retrofit box**: vehicles without a V2V radio exchange short offline hazard alerts over ESP-NOW. | Software inside the car, built-in Bluetooth (BLE), and the phone as a V2V radio |
| Message priorities, channel load and duty cycle (Angad sir's asks, section 6) | Tamper protection, and a bridge to the 2028 V2V radios (named as future work only) |

For anything in the right-hand column: **leave the code, config defaults and tests as they are** (changing defaults breaks `fines.csv` and existing tests). Keep it out of the README, the dashboard pages, the results and the video, and add one line to ASSUMPTIONS saying it is an earlier design, not part of the submission.

**The sign warns at once.** It warns as soon as the radar sees a vehicle over the limit, not after three readings. The three-strikes logic is part of the dropped design.

**Measure, don't identify.** Slowdown is reported as crossing-speed statistics over all vehicles in matched sign-on and sign-off windows. Individual slowdown is reported only for vehicles matched with confidence, with ambiguous and unmatched vehicles counted separately.

**Name:** VehiLink (to be confirmed by Rishabh; see section 9). Use one spelling everywhere.

## 2. Event rules this plan must meet (official page, re-read 18 Dec)

- Deadline: **20 Dec 2026**, no time on the event page. Rishabh checks the exact closing time on Unstop; until then our code freeze is **Sat 19 Dec, 11 pm IST**.
- Proof of concept: "tested in realistic conditions" and "reproducible from the repository". "Everything shown in your video must run from your repository."
- Results must say **where it fails**, including "at night, in rain and on rural roads".
- Hardware entries need design files, wiring diagrams, a parts list, firmware and build photos. Hardware must be "low cost and safe to use".
- README sections, **in this order**: 1 Theme and problem, 2 Solution overview, 3 How it works, 4 Setup and run, 5 Data or Components, 6 Results, 7 Demo and pitch links, 8 Team.
- Video: at most 2 minutes, in the order 20 s problem, 70 s solution, 30 s impact. Deck: 10 slides or fewer.
- Judging out of 100: impact 25, proof of concept 20, novelty 10, technical soundness 10, problem and evidence 10, feasibility and pilot readiness 10, video 10, scale and cost 5.
- Credit every dataset, model and library.

## 3. The demo story judges should see

> "The sign warns drivers without asking them to buy anything. A second sensor checks what happened at the crossing. Equipped vehicles can also receive local alerts, and we can test exactly what that adds."

1. **One rural crossing, replayed twice with the same traffic**: posted limit only, then the radar sign on with zero in-car receivers. Show the warning, the crossing-speed distribution and the share above the limit.
2. **Real road footage** (filmed by Rishabh): real approach and crossing speeds from the video tool.
3. **Bench test** of the retrofit: two ESP32 boards, no internet or router, a hazard alert sent and received, with timings logged.
4. **Load test** (Angad sir's bottleneck question): delivery and delay for 50 to 500 vehicles, with message priorities.

## 4. Branches: start here

The open pull requests stack: #8 sits on #7, which already contains #5, #3 and #6.

1. Make branch `final/submission` from `origin/feat/phone-demo` (#8's tip), then merge `origin/main` into it.
2. Remove `docs/VE_Link_Official_Idea_Presentation.pdf` from the branch (public repo; AI-made pictures; unsourced cost).
3. In DECISIONS.md, leave old lines as they are and add new lines only (append-only). Rishabh writes the line for this plan; it is in section 9.
4. Do all work below on this branch. Open **one** pull request to `main`. Rishabh closes #2, #3, #5, #6, #7 and #8 as included.
5. Run `pytest` before every push. Note the count in docs/LOG.md.

## 5. Build list, in priority order

Hours are a guide for one evening plus Saturday. Stop and tell Rishabh if a Must slips by more than two hours.

### Must (no submission without these)

**M1. Message model with priorities (velink/messages.py, about 1 h)**
- Four levels. **Highest**: oncoming vehicle at a blind bend. **High**: slower vehicle ahead in fog, or a hazard ahead. **Medium**: speed advisory from the sign unit. **Low**: statistics and logs.
- Each message has a type, priority, sender ID (random per trip, never a plate), created time, expiry time, sequence number and a small payload. Keep the encoded size within ESP-NOW's payload limit, and as small as possible for LoRa. Write the byte layout in TRD.
- Receivers drop expired messages and duplicates (same sender and sequence). A missing or stale message means "no information", **never** "all clear".
- Tests for priority order, expiry, duplicates and "no information".

**M2. Crossing replay experiment (sim/experiments.py, `exp_crossing`, about 3 h)**
- Village road. Same seed and the same traffic for both runs: (a) posted limit only, (b) radar sign on, zero receivers.
- Driver response to the sign is a **simulation assumption**. Put it in config with its source, and label it on every chart.
- Output `results/crossing.csv` and a chart: crossing-speed distribution, and the share above the limit = vehicles above the limit ÷ eligible vehicles with a valid crossing reading. Report valid ÷ eligible, and missing readings, beside it.
- Run several seeds and report the spread, not one number.

**M3. Recheck by matched windows (velink/match.py and scoring, about 2 h)**
- Primary result: crossing-speed statistics for all vehicles, sign-on window against sign-off window.
- Secondary: individual slowdown only for confident time matches. Count ambiguous and unmatched vehicles separately. No FASTag in any of it.

**M4. Load, channels and duty cycle (sim or a new `sim/radio_load.py`, about 3 h)**
- ESP-NOW link: a simple shared-channel model with collisions. Vehicles in range: 50, 100, 200 and 500. Report delivery rate and delay **by priority**, with and without (i) priority queuing and (ii) several channels or short time slots.
- LoRa link between sign units: airtime per packet from the Semtech formula for the chosen spreading factor and bandwidth. Show how many messages per hour each unit can send within the duty-cycle limit.
- Band: use **865 to 867 MHz** (inside the DoT 865 to 868 MHz short-range-device exemption rules, 2021). Read the rule's own table for the power and duty-cycle limits that fit our device class, put them in config with the gazette as the source, and cite it in SOURCES.md. Do not use a figure from the meeting notes.
- Output `results/radio_load.csv` and a chart. State the model's simplifications in ASSUMPTIONS.

**M5. Real video (road-video/, about 2 h once footage arrives)**
- Rishabh sends footage on Sat (section 8). Run `speed_from_video.py` and `check.py` on it, and `match_real.py` if he filmed with two phones.
- Report real approach speeds, the share above the limit and the tool's error against hand-timed vehicles. If the tool fails on the footage, say where and why. That still counts as a result.
- Never commit raw video, plates or faces. CSVs only.

**M6. README in the event's 8 sections (about 2 h)**
- Rewrite README.md in the event's order (section 2). Lead with the crossing and the three parts.
- Section 5 has the parts list with prices and their sources. Section 6 has results with failure cases: night, rain and rural roads (dusk clip, `exp_rain`, NH-503), radar range limits, and anything not tested.
- Every number traces to a CSV in `results/` or a source in SOURCES.md. Placeholder traffic is labelled as placeholder.

**M7. Honest labels everywhere (about 30 min)**
- Use MoRTH **2024** figures only (docs/SOURCES.md).
- 2028 V2V: say "India's draft rule (3 Aug 2026) for newly made vehicles from 1 Oct 2028, at 5.875 to 5.925 GHz". Never use the "3.9 Hz / 2.9 Hz" figures from the meeting.
- WHO: "WHO publishes both reported and modelled road deaths for India". Don't say Indian data is unreliable. Say this project adds site-level speed and warning data.
- Simulation results are called simulation results. A one-hop radio test is called a one-hop test, not a mesh.

### Should (do these if the Musts are done by Sat 3 pm)

**S1. Retrofit firmware (firmware/retrofit/, PlatformIO, Arduino framework)**
- ESP-NOW send and receive of the M1 message format. OLED shows the warning, and the buzzer sounds on Highest and High.
- GNSS (TinyGPSPlus) only if a module is in hand. Otherwise the bench test uses a button as a manual hazard.
- Serial log line per message: received time, sender, sequence, priority, and whether it was dropped as expired or duplicate.

**S2. Bench test (only if Rishabh confirms ESP32 boards are in hand; section 9)**
- Two boards, no router, no internet. Send a manual hazard. Log time to receive and missed messages over at least 100 sends.
- Repeat with an expired message, a duplicate and a disconnected receiver.
- If a third board genuinely forwards, also show a direct-link control. Otherwise call it a one-hop test.
- A logger script turns the serial logs into `results/bench.csv`. Add wiring diagrams, a parts list and build photos (Aaryav takes them) to `hardware/`.
- **If no boards:** ship the firmware compiled (`pio run` passes) and say plainly in the README that it is untested on hardware.

**S3. Sign unit firmware (firmware/sign/)**: ESP32, radar over UART, LED sign through a driver, LoRa (RadioLib, SX1262) on 865 to 867 MHz. Compile-only unless the parts are in hand.

**S4. Dashboard**: one page per result (crossing, recheck, load, real video, bench). Each page opens with its one-sentence answer and a "simulation" or "real" label.

**S5. Blind bend as a second case**: keep the existing curve experiment, relabelled as a separate case. Each side's unit detects traffic on its own approach and warns the opposite side; radar does not need to see round the bend. Report warned-in-time against radar range (70, 100, 150 m). Fog is a separate case. Neither is the headline result.

### Could (only if time is left)
- **C1.** The phone page from #8 as a stand-in screen for the retrofit box, showing M1 alerts only, with no incident or receipt screens. A clear label says a phone has no V2V radio.
- **C2.** A LoRa receiver in the retrofit box (it needs a separate LoRa module: an ESP-NOW box cannot hear the sign's LoRa).
- **C3.** A pilot protocol page (docs/PILOT.md): road-authority approval, randomised sign-on and sign-off windows with the posted limit fixed, the primary metric from M2, and installed cost per site (sign, sensors, power, mounting, calibration, maintenance) with the retrofit priced separately.

## 6. Angad sir's asks, and where each is answered

| His ask (17 Dec call) | Answered by |
|---|---|
| Test with about 500 vehicles and find the bottlenecks | M4 |
| Message priorities: highest, high, medium, low | M1, M4 |
| Continuous position broadcasting breaks the duty cycle, so send small packets | M1 (size), M4 (airtime and duty cycle) |
| Multiple channels or short time slots for 50 to 100+ vehicles | M4 |
| Check which LoRa frequencies are allowed in India | M4 (DoT 2021 rules) |
| PPT first, then the 2-minute video, then the code files | Team tasks (manager notes) |

## 7. Do not

- Do not start a new repo or rename this one.
- Do not commit video, plates, faces, local paths, keys or personal details.
- Do not claim crash reduction. The demo measures warning delivery and crossing speeds; crash reduction is a long-term aim.
- Do not add features outside this file. If something here can't be done as written, write the problem in docs/LOG.md and tell Rishabh.

## 8. Inputs from the team, and when

| Input | From | By |
|---|---|---|
| Road footage, camera positions, distances and the sign's limit | Rishabh | Sat 19 Dec, 1 pm |
| Whether ESP32 boards (and GNSS, OLED, buzzer, LoRa, radar) are in hand | Rishabh | Fri 18 Dec, tonight |
| Build photos and wiring diagram photos, if hardware is built | Aaryav | Sat 19 Dec, 8 pm |
| Review and merge of `final/submission` | Rishabh with Claude | Sat 19 Dec, 11 pm |

## 9. Decisions waiting for Rishabh (defaults apply until he answers)

1. Fines and FASTag are out of the submission. **Default: out**, as agreed on 17 Dec.
2. The name. **Default: VehiLink.**
3. ESP32 boards in hand? **Default: no**, so S2 is compile-only.
4. DECISIONS.md line for this plan (draft for Rishabh's approval): `| 18 Dec | Submission = radar sign that warns every driver, downstream speed recheck at the crossing, ESP32 ESP-NOW retrofit for offline hazard alerts; no fines, FASTag or toll reader; docs/FINAL_PLAN.md overrides earlier docs | Agreed with Angad sir on the 17 Dec call (Aaryav's Final idea review) | Rishabh |`
