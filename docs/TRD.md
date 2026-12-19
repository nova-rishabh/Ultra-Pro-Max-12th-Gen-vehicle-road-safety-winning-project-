# TRD: VE Link (working name)

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (FASTag reads, violation records, the fines experiments and the toll relay; section 13 on hazard alerts is current). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Technical requirements and design. What to build is in [PRD.md](PRD.md); tests in [TEST_PLAN.md](TEST_PLAN.md); who does what and when in [TASKS.md](TASKS.md). Every number used below as a model parameter lives in [ASSUMPTIONS.md](ASSUMPTIONS.md) and `config/default.toml`.

Version 1.0, Mon 14 Dec 2026. Changes go through [DECISIONS.md](DECISIONS.md).

## 1. Architecture

```
            real road video                         OpenStreetMap
                  |                                       |
        road-video/speed_from_video.py            sim/network/*.net.xml
                  |  speeds, volume, mix                  |
                  v                                       v
   +------------------------------- sim/run.py (SUMO via libsumo) ------------------------------+
   |   SUMO vehicles --> sim/sensors.py (radar, FASTag reader: noise, misses)                   |
   |                          |  RadarReading / TagRead                                         |
   |                          v                                                                 |
   |                 velink.RoadsideUnit  x N   <-- the product logic, pure Python             |
   |                          |  messages                                                       |
   |                          v                                                                 |
   |                 velink.lora (airtime, loss, retries) --> other units --> gateway           |
   |                          |                                     |                           |
   |          sign state --> sim/drivers.py (warned drivers may slow) --> SUMO speed commands  |
   |                                                                |                           |
   |   ground truth (true speeds, true compliance)           authority inbox (mock e-challan)  |
   +--------------------------------------------|-------------------------|---------------------+
                                                v                         v
                                      sim/out/*.jsonl, *.csv   -->  sim/experiments.py --> results/*.csv
                                                                                |
                                                                     dashboard/app.py (Streamlit)
```

**The one boundary that matters:** `velink/` is the product. It knows nothing about SUMO. It receives sensor readings and messages, and returns messages. `sim/` is the test world around it: it turns SUMO vehicles into noisy sensor readings, delivers radio messages with delay and loss, makes drivers react to signs, and records the truth so we can score the product. The same `velink/` code would run on a real unit later.

## 2. Repository layout
```
config/default.toml     all parameters (mirrors docs/ASSUMPTIONS.md)
velink/                 product logic (no SUMO, no file I/O except config)
  __init__.py
  config.py             load_config() -> dict (tomllib)       [set up]
  messages.py           message dataclasses and payload sizes
  privacy.py            hash_tag(), TagStore with expiry
  rules.py              speeding, violation, wrong-way rules
  match.py              same-vehicle matching between units
  lora.py               airtime, Link (loss, delay, retries)
  unit.py               RoadsideUnit
sim/
  network/              OSM extracts and .net.xml (+ README with source and licence)
  scenarios/            curve.toml, village.toml, *.rou.xml, *.sumocfg
  sensors.py            Radar, TagReader models
  drivers.py            driver response to signs
  truth.py              ground-truth recorder
  run.py                one simulation run: scenario + seed -> sim/out/<run_id>/
  experiments.py        sweeps -> results/<name>.csv
road-video/
  calibration.json      per video: fps, two lines in pixels, distance in metres
  speed_from_video.py   video -> vehicles.csv
  ground_truth.csv      30 vehicles timed by hand
  raw/                  raw video, never committed (.gitignore)
dashboard/app.py
results/
tests/
```

## 3. Data model (velink/messages.py)
All messages are frozen dataclasses with a `PAYLOAD_BYTES` class constant (used for LoRa airtime). Times are seconds since run start (float); speeds are km/h; positions are metres along the road; `direction` is `+1` or `-1` along the road's reference direction.

| Message | Fields | Bytes | Sent by, to |
|---|---|---|---|
| `RadarReading` (input, not sent) | `unit_id: str, t: float, track_id: int, speed_kmh: float, direction: int, distance_m: float` | | sensor -> unit |
| `TagRead` (input, not sent) | `unit_id: str, t: float, tag_hash: str` | | sensor -> unit |
| `Detection` | `src: str, t: float, speed_kmh: float, eta_s: float, direction: int` | 12 | curve unit -> opposite curve unit |
| `SignState` (output, not sent) | `unit_id: str, t: float, text: str, until_t: float, cause: str` | | unit -> sign (sim/drivers) |
| `PassReport` | `src: str, t: float, speed_kmh: float, direction: int, tag_hash: str or None, over_limit: bool, warned: bool` | 20 | stretch unit -> next stretch unit |
| `Violation` | `record_id: str, tag_hash: str, units: tuple[str,str,str], times: tuple[float,float,float], speeds: tuple[float,float,float], photo: bool` | 48 | unit -> ... -> gateway |
| `WrongWay` | `record_id: str, unit_id: str, t: float, speed_kmh: float, tag_hash: str or None` | 24 | unit -> ... -> gateway |
| `Ack` | `msg_id: str, src: str` | 6 | next hop -> sender |
| `Envelope` | `msg_id: str, src: str, dst: str, hops: int, payload: one of the above` | +8 | wraps every radio message |

Byte sizes are our design for a compact binary encoding (IDs as 4-byte ints, speeds as 1-byte km/h, times as 4-byte floats). We don't implement the binary encoding; we only use the sizes for airtime.

## 4. Module interfaces
Signatures are fixed; Shaurya implements the bodies. Every function that uses randomness takes a `numpy.random.Generator`; no module-level random state.

### velink/privacy.py
```python
def hash_tag(tag_epc: str, salt: str) -> str: ...      # sha256(salt + epc), first 16 hex chars
class TagStore:
    def __init__(self, keep_s: float): ...              # keep_s = 600 (10 minutes)
    def seen(self, tag_hash: str, t: float) -> None: ...
    def flag(self, tag_hash: str) -> None: ...           # part of a violation: never purged
    def purge(self, t: float) -> int: ...                # delete unflagged hashes older than keep_s; return count
    def __contains__(self, tag_hash: str) -> bool: ...
```

### velink/rules.py
```python
def is_over_limit(speed_kmh: float, limit_kmh: float) -> bool: ...                     # speed > limit
def is_violation_speed(speed_kmh: float, limit_kmh: float, tolerance: float) -> bool: ...  # speed > limit * (1 + tolerance)
def is_violation(chain: list[PassReport], limit_kmh: float, tolerance: float, unit_order: list[str]) -> bool: ...
    # True only if: len(chain) >= 3, the last three are at consecutive units in unit_order and in time order,
    # all three have the same non-None tag_hash, and all three speeds are violation speeds.
def is_wrong_way(direction: int, allowed_direction: int, speed_kmh: float, min_speed_kmh: float) -> bool: ...
```

### velink/match.py
```python
@dataclass
class MatchResult:
    report: PassReport | None      # the matched upstream report, or None
    method: str                    # "tag", "time", "ambiguous", "none"

def match(new: PassReport, upstream: list[PassReport], gap_m: float, window_min_s: float,
          window_frac: float, ambiguity_s: float, warned_floor_kmh: float | None = None) -> MatchResult: ...
```
Algorithm:
1. Keep only upstream reports with the same `direction`, and drop those whose tag differs from the new one: two different tags are two vehicles.
2. If `new.tag_hash` is not None and an upstream report has the same `tag_hash`: return it, method `"tag"`.
3. Otherwise, for each upstream report `u`: expected arrival `t_exp = u.t + gap_m / (u.speed_kmh / 3.6)`. Window `w = max(window_min_s, window_frac * gap_m / (u.speed_kmh / 3.6))`. Candidates: `|new.t - t_exp| <= w`.
   If `u.warned` and `warned_floor_kmh` is set (and below `u.speed_kmh`), the expected arrival is the range from `t_exp` to `u.t + gap_m / (warned_floor_kmh / 3.6)`; the miss is the distance from `new.t` to that range (zero inside it). A driver who slows for the sign then ties with the vehicle behind and the result is ambiguous, not a wrong pair.
4. One candidate: method `"time"`. None: `"none"`. Several: take the nearest only if the second nearest is more than `ambiguity_s` further away, else `"ambiguous"` (no match).
5. A matched upstream report is consumed (can't match twice).
Defaults in config: `window_min_s = 1.5`, `window_frac = 0.2`, `ambiguity_s = 1.0`, `warned_floor_kmh = 36.0`.

### velink/lora.py
```python
def airtime_s(payload_bytes: int, sf: int = 7, bw_hz: float = 125e3, cr: int = 1,
              preamble: int = 8, crc: bool = True, explicit_header: bool = True) -> float: ...
```
Semtech formula (AN1200.13): `Tsym = 2**sf / bw`; `Tpre = (preamble + 4.25) * Tsym`; `DE = 1 if Tsym > 0.016 else 0`; `n = 8 + max(ceil((8*PL - 4*sf + 28 + 16*crc - 20*(not explicit_header)) / (4*(sf - 2*DE))) * (cr + 4), 0)`; `airtime = Tpre + n * Tsym`. Check value: 20 bytes, SF7, 125 kHz, CR 4/5 -> about 56.6 ms.

```python
class Link:
    def __init__(self, loss: float, retries: int, backoff_s: float, rng: Generator,
                 sf: int = 7, bw_hz: float = 125e3, cr: int = 1, preamble: int = 8): ...
    def send(self, env: Envelope, t: float) -> float | None: ...
        # time the message is delivered to the next hop (t + airtime + ack airtime + backoffs),
        # or None if all attempts were lost. Each attempt is lost with probability `loss`.
```
Not modelled: channel collisions, duty-cycle limits (India's limit not found; listed as a limitation).

### velink/unit.py
```python
class RoadsideUnit:
    def __init__(self, unit_id: str, role: str, position_m: float, config: dict,
                 upstream: str | None, downstream: str | None, partner: str | None,
                 is_gateway: bool, allowed_direction: int | None): ...
    # role: "curve" or "stretch"
    def on_radar(self, r: RadarReading) -> list[Out]: ...
    def on_tag(self, r: TagRead) -> list[Out]: ...
    def on_message(self, env: Envelope, t: float) -> list[Out]: ...
    def tick(self, t: float) -> list[Out]: ...     # called every sim step: expire signs, purge tags
    def sign(self, t: float) -> SignState | None: ...
# Out = Envelope (to send by radio) | SignState | AuthorityRecord (gateway only)
```
Behaviour by role:
- **curve:** on a radar reading of a vehicle approaching the curve (direction toward the curve, first reading of that track), send a `Detection` to `partner` with `eta_s = distance_to_blind_zone / speed`. On receiving a `Detection`, light own sign "Vehicle coming, {speed} km/h" until `t + eta_s + blind_zone_length / speed + 2 s`.
- **stretch:** a vehicle is measured once, when it crosses the unit's measurement line (`measure_offset_m` before the unit). Attach any `TagRead` for that vehicle within `tag_window_s`. If over the limit, light own sign with the driver's speed for `sign_hold_s`. Match against upstream `PassReport`s (`match.py`); extend the vehicle's chain; if `is_violation(chain)`, with `radar_margin_kmh` added on top of the tolerance, emit a `Violation` (with `photo=True`), flag the tag hash, and forward it toward the gateway. Send own `PassReport` to `downstream`.
- **wrong way (stretch on a divided road):** if `is_wrong_way(...)` on two consecutive readings of a track, emit a `WrongWay` toward the gateway.
- **gateway:** turns each `Violation` and `WrongWay` into an `AuthorityRecord` (written by the sim to `authority_inbox.jsonl`).
- **every unit:** forwards records not addressed to it one hop toward the gateway; stores tag hashes in `TagStore` and in the reports it still needs for matching. No hash of a non-violator is kept longer than `keep_s`; a report is usable for a tag match until a vehicle averaging `tag_min_speed_kmh` would have arrived.

### Compliance (who slowed), computed from unit outputs only
For each `PassReport` at unit k with `warned = True` that was matched at unit k+1: slowed if `speed at k+1 <= limit`. Measured share = slowed / matched. Unmatched warned vehicles are counted separately, never guessed. `sim/experiments.py` computes this from `events.jsonl`; the truth comes from `truth.py`.

## 5. Simulation (sim/)
### SUMO setup
- `pip install -r requirements.txt` installs SUMO 1.29 (`eclipse-sumo`) plus `libsumo` and `traci`, which are separate packages. Use `libsumo` (same API as TraCI, faster). Step length 0.1 s.
- Every run is `python sim/run.py --scenario village --seed 3 --set v2v_share=0.25 ...` and writes `sim/out/<scenario>-<seed>-<hash of settings>/` with `events.jsonl`, `truth.csv`, `authority_inbox.jsonl`, `run.json` (settings, seed, SUMO version).
- Seeds 1 to 10 for every experiment point. Report mean and min to max.

### Road networks
- Build from OpenStreetMap: export the area (openstreetmap.org Export, or `python $SUMO_HOME/tools/osmGet.py`), then `netconvert --osm-files area.osm --geometry.remove --ramps.guess --junctions.join --tls.guess-signals --output-file area.net.xml`, then cut to the stretch in `netedit`. Keep the OSM file and the exact commands in `sim/network/README.md` (ODbL credit).
- **Scenario A, curve:** a real two-lane undivided road with a sharp curve on a hill or ghat road: the road turns 60 degrees or more within 150 m, with a hill, cut or buildings on the inside (check in satellite view). Record name, lat/lon and why it qualifies. Units: one at each end of the blind zone, radars looking outward along each approach. Blind zone (`blind_start_m`, `blind_end_m` along the road) set from the satellite view and stated as our estimate.
- **Scenario B, village:** a real divided (four-lane) state or national highway through a village, 1 to 1.5 km, houses on both sides. **Best case: the same road we film.** Four units 250 m apart on one carriageway, unit 4 is the gateway.
- Both: write the chosen road into [DECISIONS.md](DECISIONS.md) the day it's chosen.

### Traffic
- `sim/scenarios/traffic.toml` holds hourly volume per vehicle class and speed distribution per class. Until the road video is processed (Thu 17), it holds placeholder values marked `source = "placeholder"`; `run.py` prints a warning when any placeholder is in use. No result with placeholders goes in the README.
- SUMO vehicle types: `motorcycle`, `passenger`, `truck`, `bus`, and auto-rickshaw as `passenger` with its own speed distribution (we don't claim SUMO models autos well). Speeds via `speedFactor` distributions fitted to the video, `sigma` default.
- Each vehicle gets labels at insertion (stored in truth, not visible to `velink`): `has_tag` (all classes except motorcycle), `v2v` (Bernoulli `v2v_share`), `complier` (Bernoulli `true_compliance`).

### Sensors (sim/sensors.py)
- **Radar:** each unit sees vehicles within `radar_range_m` on its watched approach. Per vehicle per pass, detected with probability `radar_p_detect` (or `radar_p_detect_rain`); a missed vehicle is missed for the whole pass (no flicker). Reported speed = true speed + N(0, `radar_speed_sd_kmh`). Readings every `radar_period_s` (0.1 s) while in range; `track_id` stable per vehicle per unit.
- **FASTag reader:** at the measurement line, a vehicle with `has_tag` is read with probability `tag_read_p`. The sim builds a fake EPC per vehicle and the unit hashes it.
- **Wrong-way vehicles:** SUMO can't drive against the lane direction on a one-way carriageway, so the sim injects synthetic wrong-way radar tracks (speeds drawn from the video's distribution, opposite direction) at a set rate. Stated as such in the README.

### Drivers (sim/drivers.py)
- Flow 2 only. When a vehicle passes a lit sign showing its speed and is a `complier`, it slows to `limit * U(0.9, 1.0)` over `slow_down_s` (4 s) with `slowDown`, then keeps that max speed until the end of the stretch. Non-compliers don't change. `true_compliance` is an input we sweep. This model exists only to test whether our measurement is right.
- Flow 1: no reaction modelled. We measure whether the warning arrives in time, not what the driver does.

### Ground truth (sim/truth.py)
- Every vehicle's true speed at every unit's measurement line, its labels, and when it entered and left each blind zone.
- **Hidden-vehicle encounter (Flow 1):** two vehicles in opposite directions whose times inside the blind zone overlap.
- **Warned in time:** for each vehicle in an encounter, at the moment it is `reaction_s` (2.5 s) from the blind zone entry, its sign is lit because of the opposing vehicle (unit system), or both vehicles are `v2v` and within `v2v_range_m` of each other (V2V system). Both systems: either.
- **False fine:** a `Violation` where the vehicle's true speed at any of the three units was not above `limit * (1 + tolerance)`, or where the three reports are not the same true vehicle.

## 6. Experiments (sim/experiments.py)
`python sim/experiments.py mix` (and `measure`, `fines`, `wrongway`, `offline`, `rain`, `all`). Each writes `results/<name>.csv` and a chart `results/<name>.png`.

| Name | Scenario | Swept | Columns written |
|---|---|---|---|
| `mix` | curve | `v2v_share` 0, 0.1, 0.25, 0.5, 1.0 | v2v_share, seed, encounters, warned_units, warned_v2v, warned_both, late_units, late_v2v, late_both, missed_both, share_units, share_v2v, share_both (late: after the reaction point but before the blind zone; idea presentation p.10) |
| `measure` | village | `true_compliance` 0, 0.25, 0.5, 0.75, 1.0 | true_compliance, seed, warned, matched, unmatched, measured_share, true_share, error, and how many tag and time matches joined two different vehicles |
| `fines` | village | `radar_speed_sd_kmh` 0.5, 1, 2, 3; `tag_read_p` 0.7, 0.9, 1.0; volume x1, x2 | settings, seed, violations, false_fines, true_repeat_speeders_tagged, recall |
| `wrongway` | village | injection rate | rate, seed, injected, detected, false_alarms |
| `offline` | village | `lora_loss` 0, 0.05, 0.1, 0.2 | loss, seed, records, delivered, median_delay_s, max_delay_s |
| `rain` | both | `radar_p_detect_rain` | as `mix` and `fines` |

Speed-up: `v2v_share` and the V2V side of `mix` don't change traffic, so one SUMO run per seed can be scored at every `v2v_share` level by relabelling vehicles after the run. Use this.

## 7. Road video tool (road-video/)
- Input: a video file in `road-video/raw/` and its entry in `calibration.json`: `fps`, `line_a` and `line_b` as pixel segments across the road, `distance_m` between them along the road, `direction_names`.
- Method: OpenCV MOG2 background subtraction, morphological clean-up, contours above a minimum area, centroid tracking with nearest-neighbour association. A vehicle's speed = `distance_m / (t_b - t_a)` from the frames where its centroid crosses each line.
- Output `road-video/out/vehicles.csv`: `vehicle_id, t_a, t_b, direction, speed_kmh, bbox_area_px`.
- Vehicle class comes from the 15-minute hand count, not from the software.
- Check: `ground_truth.csv` has 30 vehicles with crossing frames found by hand (`vehicle_note, frame_a, frame_b`); `python road-video/check.py` reports mean absolute error and the worst cases.
- Known weak spots, to report: vehicles hiding each other, two-wheelers close together, headlight glare at dusk, camera shake.
- Privacy: no frames with readable plates or faces are committed; only CSVs and, at most, a blurred clip.

### Two cameras and the real matching test (road-video/match_real.py)
- Two videos, camera A (at a sign) and camera B (about 250 m after it), each with its own `calibration.json` entry including `camera` ("A" or "B") and `position_m` (B minus A, measured along the road).
- Clock sync: `sync_offset_s` per video from the counted "3, 2, 1, now" on a phone call, then refined with the 5 noted landmark vehicles: offset = median of (t_B - t_A - gap / v_A) for those vehicles. The 5 sync vehicles are excluded from scoring.
- `speed_from_video.py` runs on each video. `match_real.py` turns each row into a `PassReport` (no tag, `direction` from the video) and calls `velink.match.match()` with the real gap, so the product code is tested on real traffic.
- Check: `ground_truth_match.csv` lists 30 vehicles matched by hand (`vehicle_note, frame_A, frame_B`). Output `results/realmatch.csv`: correct, wrong, ambiguous, unmatched, and the share of matched vehicles faster at B than at A, with the mean speed change.
- State plainly: this tests time-based matching only (no FASTag in video), on one road, one hour.

## 8. Dashboard (dashboard/app.py)
`streamlit run dashboard/app.py`. Reads `sim/out/<run>/` and `results/`. Pages: Map (units on both roads, pydeck), Curve (timeline of detections, sign states, encounters warned or not), Village (per sign: warned, matched, share who slowed), Records (violations and wrong-way, hashed IDs only), Results (each experiment's chart and table). No live SUMO connection needed; it replays a finished run.

## 9. Configuration (config/default.toml)
One file, one section per area, names exactly as used in code. Every value has a comment with its source or "assumption", matching [ASSUMPTIONS.md](ASSUMPTIONS.md). `run.py --set key=value` overrides for sweeps. `velink.config.load_config()` reads it.

## 10. Coding rules
- Python 3.11+, type hints everywhere, dataclasses for messages.
- `velink/` must not import `sumo`, `libsumo`, `traci`, `pandas`, `streamlit` or `cv2`.
- No magic numbers: every parameter from config.
- Each run is reproducible from its `run.json` (seed and settings).
- `pytest` must pass before every pull request.
- Log what you did in [LOG.md](LOG.md) at the end of each session.

## 11. Risks
| Risk | What we do |
|---|---|
| SUMO install or `libsumo` fails on Shaurya's laptop | Fall back to `traci` (slower, same API); keep runs to 1 simulated hour |
| No suitable curve found in OSM by Tue night | Use the best real curve found and state that the blind zone is our estimate |
| Road video not ready by Thu | Keep placeholders, block README results until real data is in; never publish placeholder results |
| Time-matching mixes up vehicles in dense traffic | It's measured (`ambiguous`, false fines) and reported, not hidden |
| `libsumo` prints a pyarrow version warning (pyarrow comes with Streamlit) | Harmless in our check: a libsumo run of 50 steps worked on 15 Dec. If libsumo misbehaves, run the sim in a venv without Streamlit, or use `traci` |
| Runs too slow for 10 seeds | Drop to 5 seeds and say so |

## 12. Offline vehicle relay and roadside coverage (idea presentation pages 5 to 8)

The idea presentation (`docs/VE_Link_Official_Idea_Presentation.pdf`) is the spec for this
section (DECISIONS.md, 15 Dec). Two ways to run it:

```sh
python sim/deck.py all                                          # the presentation's runs, pages 5 to 8, on a straight road
python sim/run.py --scenario village --seed 1 --minutes 5 --relay   # the same rules in SUMO traffic on the village road
streamlit run dashboard/app.py
```

`sim/deck.py` steps a few scripted cars through `sim.relay.RelayRun` at 0.1 s and writes
`sim/out/deck/<name>.json`. `tests/test_deck.py` checks every time the presentation gives
(A-001 at 00:20, B's copy at 00:23, the reader at 00:50, the two-hop copy at 00:37 and
delivery at 00:45, 3 min 20 s of cooldown left at 01:00, A-002 at 04:20). In SUMO, relay mode
uses the driver response model; the placeholder warnings still apply, and it does not
estimate real enforcement outcomes. Use `--set v2v.share=0.5` for partial participation.

1. **Speed checks (`velink.relay.Onboard`).** The vehicle's device checks its speed against the
   stored limit every 10 s. A check above the limit is a warning; one at or below it clears the
   count. The third warning in a row records an incident (`A-001`, a label shown only on that
   car). Then the run of warnings is finished: a new incident needs a return to the limit and
   three fresh warnings. The cooldown, 240 s from one incident to the next, belongs to the
   vehicle, so it follows it across zones. A third warning inside the cooldown is dropped,
   never delayed or charged later; the event records the time left.
2. **Roadside coverage (`velink.roadside.RoadsideZone`).** Inside a unit's zone the unit sends
   the warnings by radio and the car confirms each one. At the third, the unit records the case
   (time, speeds, limit), keeps it, and sends a receipt to that car only. No relay copy is
   made. Neighbouring units exchange the zone limit. A car without a radio only sees the sign.
   Every radio message is in `RelayRun.messages`, so tests check who received what.
3. **Copies.** A UUID identifies the incident. It and `subject_ref` are keyed hashes (HMAC) with
   a key only the origin and the authority know, so a carrier cannot find the vehicle by trying
   candidates. A copy passes only to a vehicle going the same way after 0.8 s of unbroken radio
   contact. Each incident starts with four copies to hand out; with forwarding on, a giver
   passes half of what it has left to the receiver (binary spray), so copies can take more than
   one hop and never reach more than four vehicles. A copy older than 180 s is not passed on.
4. **Toll reader.** A carrier or the origin crossing the toll delivers its copies. The SQLite
   ledger keeps the first copy of each event ID; later copies are duplicates. A copy that
   disagrees is listed as a conflict for a person. An expired copy or an offline reader
   delivers nothing; local warnings still work.

The event log separates `relay_warning`, `relay_incident`, `relay_copy`, `relay_delivery`,
`relay_cooldown`, `relay_expired`, `relay_reader_offline`, `relay_left`, `roadside_record` and
`roadside_sign`. `in_transit` counts records still on the road when the run ends and
`undelivered` those that can no longer arrive.

Only synthetic references are used. The incident's times and speeds are readable by a carrier:
they are not encrypted. There is no live FASTag access, encryption, authentication, toll
integration or monetary deduction. Local vehicle state lasts one run.

## 13. Hazard alerts with priorities (FINAL_PLAN M1, `velink/messages.py`)

Sent over ESP-NOW between retrofit boxes and over LoRa between sign units. One alert is one frame.

| Bytes | Field | Notes |
|---|---|---|
| 0 | type (high 4 bits), priority (bits 3 to 2), version (bits 1 to 0, now 0) | priority is fixed by type: oncoming vehicle at a blind bend = Highest; slower vehicle in fog, hazard ahead = High; speed advisory = Medium; statistics = Low |
| 1 to 4 | sender ID, uint32 | random per trip, never a plate |
| 5 to 6 | sequence number, uint16 | |
| 7 to 10 | created time, uint32 ms | GNSS time, mod 2^32 |
| 11 to 12 | lifetime, uint16 in 0.1 s | expiry = created + lifetime (at most 6553 s) |
| 13 | payload length | at most 32 |
| 14 on | payload | location-bound types (bend, fog, hazard) start with an 11-byte Place: lat, lon (int32, 1e-7 degrees), heading (uint16, 0.01 degrees), flags (bit 0 position from GNSS, bit 1 time from GNSS); then e.g. speed, distance |

Little-endian. Header 14 bytes, so an alert is 14 to 46 bytes: far inside ESP-NOW's 250-byte payload, and at SF7, 125 kHz a 16-byte alert takes about 51 ms of LoRa airtime (`sim/radio_load.py`).

Receivers (`Receiver`) drop an alert that has expired or that repeats a sender and sequence already held. `Receiver.status` returns `WARN` or `NO_INFORMATION`. There is no "all clear": a missing or stale alert means no information. Senders queue alerts in `TxQueue`: highest priority first, oldest first within a priority; an alert that expires while waiting is dropped. Clocks: both ends use GNSS time. The retrofit firmware has no GNSS yet, so on receipt it restarts an alert's lifetime from its own clock: an alert's age in the sender's queue is lost, and only an alert sent with lifetime 0 counts as expired. Relevance (`velink.messages.relevance`, `alert::relevance`): an alert is shown with the buzzer only if its Place and the receiver's own Place both come from GNSS, the hazard is within `alerts.relevance_radius_m` and within `alerts.relevance_cone_deg` of the receiver's heading, and the reporter's heading is within the same angle of the receiver's. Otherwise it is too far, behind, in the other direction, or unverified (shown as an unverified report, never with the buzzer). Alerts are not authenticated: sender trust, replay protection and rate limits are open. ESP-NOW broadcast has no acknowledgement, so a sender sends each alert `radio_load.repeats` times and never retries after a collision.
