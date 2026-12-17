# Assumptions in the simulation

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
| Slowest trip between units that still counts as a tag match | 10 km/h on average (90 s for 250 m) | | Assumption: slower is a stop or another trip |
| Wrong-way vehicles injected (synthetic radar tracks) | 0 per hour by default | 0 to 20 per hour | Assumption: SUMO can't drive against a one-way carriageway (TRD 5) |
| Wrong-way minimum speed | 5 km/h | | Assumption |
| Driver slow-down time | 4 s, to limit x U(0.9, 1.0) | | Assumption (only used to test our measurement) |
| LoRa retries and backoff | 3 retries, 2 s apart | | Design choice |
| LoRa duty-cycle limit | not modelled | | India's limit not found; listed as a limitation |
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
