# Assumptions in the simulation

> **Earlier design, not part of the submission:** FASTag reads, fines, the three-units-in-a-row violation chain, the toll reader, the 4-carrier relay, incident IDs, private receipts and the phone as a V2V radio. Their code, defaults and tests stay as they were; the submission is in docs/FINAL_PLAN.md.

Every model parameter lives here with its value and where it comes from. "Assumption" means we picked it; the README must say so. Change a value here first, then in `config/default.toml`. The code reads every value from that file.

| Parameter | Value | Range swept | Source |
|---|---|---|---|
| Radar range | 70 m | 30 to 70 m | Users' reports for HLK-LD2451 24 GHz radar (forum.arduino.cc thread 1328105); not a measured value |
| Radar speed noise | 1 km/h (standard deviation) | 0.5 to 3 km/h | Assumption |
| Radar detection rate, clear weather | 95% | 80 to 100% | Assumption |
| Radar detection rate, heavy rain | 80% | 60 to 95% | Assumption |
| FASTag read rate (4+ wheelers) | 90% | 70 to 100% | Assumption; no published read rate at speed found |
| Vehicles with FASTag | All four-wheelers and above; no two-wheelers | | Mandatory for M and N categories since Feb 2021 (SOURCES.md) |
| V2V-equipped share | swept | 0, 10, 25, 50, 100% | Only new vehicles from Oct 2028 (SOURCES.md) |
| V2V range | 300 m | 150 to 300 m | Assumption |
| Driver reaction time | 2.5 s | | Commonly used in Indian road design; IRC source to be added |
| Share of warned drivers who slow | swept | 0 to 100% | An input, never a result |
| Speed limit, village stretch | from the posted sign on the chosen road, else 40 km/h | | Posted sign, else assumption |
| Violation tolerance | limit + 10% | 5 to 15% | Assumption |
| Radar margin for a violation | 2 km/h on top of the tolerance | 0 to 6 km/h | Design choice: twice the radar speed noise |
| Unit spacing (Flow 2) | 250 m | 150 to 330 m | Assumption; more than 330 m puts the fourth unit past the end of the 1250 m stretch |
| LoRa settings | SF7, 125 kHz | | Assumption; airtime from the Semtech formula |
| LoRa packet loss | 5% | 0 to 20% | Assumption |
| Tag ID kept for non-violators | 10 minutes | | Design choice |
| Radar reading period | 0.1 s | | Assumption: one reading per simulation step |
| Measurement line | 40 m before each unit | | Design choice, inside radar range |
| FASTag read attached to a vehicle if within | 1 s of its measurement | | Design choice |
| Sign hold (village) | 4 s | | Design choice |
| Blind zone length (curve) | 110 m: the bend on NH-5 plus 30 m either side | | Our estimate from the road's shape in OpenStreetMap; satellite view still to be checked (sim/network/README.md) |
| Sign extra hold (curve) | 2 s after the vehicle should have left the blind zone | | Design choice |
| Matching window | max(1.5 s, 20% of expected travel time) | | Design choice |
| Ambiguity margin | 1.0 s | | Design choice |
| Slowest speed a warned vehicle is still matched at | 36 km/h (limit x 0.9) | | Design choice (19 Dec review): a warned driver may slow before the next unit, so a warned report stays a candidate until a drive at this speed would arrive; a slowed driver and the vehicle behind then count as ambiguous, not as a wrong match. `match.warned_floor_kmh` |
| Sign firmware tracker gates | 4 m, 8 km/h; track dropped after 1 s unseen | | Design choice, to tune on the bench: a 100 km/h vehicle moves 2.8 m between 10 Hz radar frames. `firmware/sign/src/main.cpp` |
| Slowest trip between units that still counts as a tag match | 10 km/h on average (90 s for 250 m) | | Assumption: slower is a stop or another trip |
| Wrong-way vehicles injected (synthetic radar tracks) | 0 per hour by default | 0 to 20 per hour | Assumption: SUMO can't drive against a one-way carriageway (TRD 5) |
| Wrong-way minimum speed | 5 km/h | | Assumption |
| Driver slow-down time | 4 s, to limit x U(0.9, 1.0) | | Assumption (only used to test our measurement) |
| Driver keeps the lower speed after a warning | to the end of the road (central) | old maximum back after 8, 16, 20 or 23 s | Assumption (19 Dec review); NHTSA found downstream effects smaller than at the sign. `drivers.release_after_s`, results/rebound.csv |
| Generic warning effect | same response as a warning with the driver's own speed | | Assumption, untested: 55% of central-run warnings show no number because another vehicle is in the zone |
| Crossing location | B's measurement line, 210 m after the sign; B's pole 40 m past the crossing | | Design (19 Dec review): B measures where people cross |
| Pass reports between sign and recheck unit | logged locally, compared offline, never sent by radio | | Design (19 Dec review). `crossing.reports_over_radio` |
| Track still in the measurement zone | read within the last 0.5 s | | Design. `stretch.zone_stale_s` |
| Hazard alert relevance | within 500 m, ahead and same direction within 45° | | Design. `alerts.relevance_radius_m`, `alerts.relevance_cone_deg` |
| LoRa retries and backoff | 3 retries, 2 s apart | | Design choice |
| LoRa duty-cycle limit | 1%, our own limit | 2.5% with Table II | DoT G.S.R. 853(E), 10 Dec 2021. Table I (non-specific SRDs) gives 25 mW e.r.p. and 1% but expects FHSS with ≤ 50 kHz over 58 or more hop channels, which our 125 kHz single-channel LoRa is not. Table II (tracking, tracing and data acquisition; covers traffic-light actuators) gives 500 mW e.r.p., ≤ 200 kHz and 2.5% (10% for network access points) but requires adaptive power control, which the firmware lacks. Both rows quoted in SOURCES.md. Used in sim/radio_load.py |
| Traffic volume and mix | from our road video | volume x1 and x2 | Our own count |
| Traffic speeds | from our road video | | Our own measurement |
| Video: MOG2 background history | 500 frames | | Assumption; OpenCV default |
| Video: MOG2 variance threshold | 16 | | Assumption; OpenCV default |
| Video: shadows dropped from the vehicle mask | yes | | Design choice |
| Video: morphological kernel | 5 px | | Assumption |
| Video: minimum vehicle contour area | 400 px | | Assumption; tune per video |
| Video: largest centroid jump for the same vehicle | 60 px per frame | | Assumption |
| Video: working resolution | half | | Design choice, for speed; 1.0 = full. Check it with check.py on the real video |
| Video: picture processed beyond the two lines | 12 m along the road, 4 m across | | Design choice, for speed; the longest bus is about 12 m |
| Video: frames a vehicle may be lost before its track ends | 5 | | Assumption |
| Video: hand-timed vs software crossing pairing tolerance | 15 frames | | Assumption (0.5 s at 30 fps) |
| Offline vehicle relay | Off unless selected | | Separate village experiment requested by user |
| Equipped share for --relay | 100% | Override v2v.share | Demo assumption, no measured adoption |
| Speed check interval | 10 s | | Idea presentation p.5: a check every 10 s; any check above the limit (no tolerance) is a warning, one at or below it clears the count |
| Carrier cap | 4 distinct vehicles in addition to the source, over all hops | | Idea presentation p.1 and p.6; split between hops by binary spray (each giver passes half its remaining copies) |
| Cooldown | 240 s between qualifying incidents from one vehicle | | Idea presentation p.8, measured from warning three; follows the vehicle across zones |
| Contact needed to pass a copy | 0.8 s of unbroken radio contact | | Idea presentation p.6 |
| Copy expiry | 180 s after the incident | | Idea presentation p.6; an expired copy is neither passed on nor delivered |
| Forwarding | On: carriers may pass copies on | Off in one replay | Idea presentation p.6 (switching it off leaves the reader with no report) |
| Toll reader | Online | Offline in one replay | Idea presentation p.6 |
| Roadside zones in the replays | R1 from -100 to 450 m, R2 from 450 to 1000 m | | Design for sim/deck.py; inside a zone the unit warns, records and sends a private receipt (p.7) |
| Local copies | Lossless, within configured V2V range, same direction only | | Simulated along-road distance, nearest peers first |
| Toll line | Position of the last village unit | | Simulated extraction point, shared authority ledger |
| Relay secret | A fixed word in the config | | Simulation only; a real authority would keep it secret |
| Fog: oldest usable vehicle message | 1 s | | Assumption. A stale or missing message gives no information, never an all-clear (idea presentation p.3) |
| Fog: warn when the gap would close within | 10 s | | Assumption. The presentation's example (36 km/h behind 18 km/h, 40 m) closes in 8 s (p.2) |
| Phone demo: GPS fix rate in scripted drives | 1 fix per second | | Assumption about a phone's GPS; the speed check still checks only every 10 s |
| Phone demo: fog speeds | 36 km/h behind 18 km/h | | Idea presentation p.2 |
| Phone demo: fog start and end gap | 100 m to 20 m | | Design for the demo: starts outside the 10 s alert (alert at 50 m), stops as if the driver slowed |

## Added 18 Dec for the submission (docs/FINAL_PLAN.md)

| Parameter | Value | Range | Source |
|---|---|---|---|
| Crossing run layout | sign unit at 250 m, recheck unit 250 m later at the crossing, no FASTag | | Design (FINAL_PLAN M2) on the NH-503 village road |
| Driver response to the radar sign | 30% of warned drivers slow to 90 to 100% of the limit | 20% and 50% | Assumption set so the crossing mean falls about 3 km/h (2 mph): speed feedback signs cut mean speed by 2 to 4 mph at the sign (NHTSA DOT HS 813 170-A, 2021) and the share 5 mph or more over by 12 to 20% at the start of the curve and 20 to 28% at its centre (Hallmark, Iowa State, 2014, Table 3). In our model each responding driver slows all the way to 90 to 100% of the limit, so the share above the limit falls about 30% (77.3% to 53.7%), more than this published range. 20% and 50% give 1.8 and 4.9 km/h. Labelled on every chart |
| Sign-on and sign-off windows | 10 minutes each, alternating, first state drawn from the seed | | Design, as a pilot would randomise them |
| Guard after a switch | 60 s: readings then count in no window | | Design: 250 m at 15 km/h |
| Confident individual match | a time match (no tag, unambiguous) | | Design (FINAL_PLAN M3); ambiguous and unmatched counted apart |
| ESP-NOW model | all vehicles in range of each other; no hidden vehicles, no capture effect, broadcast without acknowledgement; a slot with two senders on one channel loses both | | Simplification (FINAL_PLAN M4). Real radios see fewer vehicles, hidden vehicles and capture; results show the channel's limit, not field performance |
| ESP-NOW frame | 192 us preamble + (30 + 43 bytes) at 1 Mbit/s = 0.776 ms | | 1 Mbit/s: Espressif docs. 43 bytes of MAC and ESP-NOW overhead: assumption |
| Alert rates per vehicle | Highest 0.02/s, High 0.05/s, Medium 0.1/s, Low 0.5/s | + 10 Hz position beacons in the contrast case | Assumption; Angad sir's warning about continuous position broadcasting is the contrast case |
| Alert lifetimes | Highest 2 s, High 5 s, Medium 10 s, Low 10 s | | Design |
| Contention windows | 16 without priorities; 2, 4, 16, 32 with priorities; never changed after a collision, which a broadcast sender cannot see | | Design, like Wi-Fi EDCA |
| Copies of each ESP-NOW alert | Up to 2 blind copies per alert. Count only the first collision-free completion strictly before expiry. Interruptions preserve both the copy count and any previous success. | | Design (19 Dec review): no acknowledgement on broadcast, so no retry after a collision |
| Channels | 3 (2.4 GHz channels 1, 6, 11) | | Design: these do not overlap. Simplification: a vehicle hears only its own channel, so the model assumes each channel serves a local group (e.g. one direction); it measures channel capacity, not reach |
| Time slots | 200 per frame, each vehicle draws its own at random, sends in it with probability 0.5 | | Design |
| Vehicles in range | 50, 100, 200, 500 | | Angad sir: test with about 500 |
| LoRa alert between sign units | 16 bytes, SF7 to SF12, 125 kHz, CR 4/5, 8-symbol preamble | | Design; time on air from the Semtech formula |
