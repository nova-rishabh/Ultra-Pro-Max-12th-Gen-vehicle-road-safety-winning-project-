# Test plan

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (checks for false fines and FASTag matching; the current test count is in the README). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

How we know each part works. Unit tests live in `tests/` and run with `pytest`. Design in [TRD.md](TRD.md).

## 1. Unit tests (velink/, write them before or with the code)
### privacy (`tests/test_privacy.py`)
- `hash_tag` gives the same hash for the same EPC and salt, a different one for a different salt, and 16 hex characters.
- `TagStore.purge` deletes a hash last seen more than `keep_s` ago, keeps a newer one, and never deletes a flagged one.

### rules (`tests/test_rules.py`)
- `is_over_limit(41, 40)` True; `is_over_limit(40, 40)` False.
- `is_violation_speed(44, 40, 0.10)` False (44 is not above 44.0); `is_violation_speed(44.1, 40, 0.10)` True.
- `is_violation`: three reports at consecutive units, same tag, all above 44.0 -> True. Any of: only two reports; a gap (units 1, 2, 4); different tags; a `None` tag; one speed at 44.0 -> False.
- `is_wrong_way(-1, +1, 30, 5)` True; `is_wrong_way(-1, +1, 3, 5)` False (too slow to count); `is_wrong_way(+1, +1, 30, 5)` False.

### match (`tests/test_match.py`)
Use `gap_m = 250`, `window_min_s = 1.5`, `window_frac = 0.2`, `ambiguity_s = 1.0`.
- Tag match wins even when the time is off.
- Upstream at t = 0, 60 km/h -> expected arrival 15.0 s. New report at 15.8 s, no tag -> `"time"` match. At 19.0 s -> `"none"` (window is 3.0 s).
- Two upstream candidates whose expected arrivals are 0.4 s apart, new report between them -> `"ambiguous"`. Expected arrivals 1.5 s apart, new report exactly at the first one's expected time -> the first is matched.
- Opposite direction is never matched.
- A consumed upstream report is not matched twice.

### lora (`tests/test_lora.py`)
- `airtime_s(20)` is 0.0566 s (within 0.0005).
- Airtime grows with payload and with spreading factor.
- `Link(loss=0)` always delivers; `Link(loss=1)` never delivers; with `loss=0.5`, `retries=3` and a fixed seed, the delivery rate over 10,000 sends is about 1 - 0.5**4 (within 2%).

### unit (`tests/test_unit.py`)
- Curve: a radar reading of an approaching vehicle makes exactly one `Detection` to the partner; the partner's sign lights and turns off at the expected time.
- Stretch: a vehicle at 50 km/h with limit 40 lights the sign; at 38 it doesn't.
- Stretch chain: feed the same tagged vehicle at 50 km/h through units 1 to 3 -> one `Violation`, tag flagged, `photo=True`. At 50, 50, 43 -> no `Violation`.
- An untagged vehicle over the limit at three units -> no `Violation`.
- Records reach the gateway through the downstream chain; the gateway emits an `AuthorityRecord`.
- No `Envelope` sent to any vehicle ever contains a `tag_hash` (privacy).

## 2. Simulation checks (sim/, run by hand, results noted in LOG.md)
- **Smoke:** `python sim/run.py --scenario village --seed 1 --minutes 5` finishes without errors and writes all four output files.
- **Sanity, perfect sensors:** with radar noise 0, detection 1.0, tag read 1.0, loss 0: false fines = 0; measured share who slowed equals the true share exactly when every vehicle is matched.
- **Sanity, nobody slows:** `true_compliance = 0` -> measured share who slowed is near 0.
- **Sanity, curve:** with `v2v_share = 1.0`, V2V alone warns about the same share of encounters as our units or more (within range); with `v2v_share = 0`, V2V warns none.
- **Reproducible:** the same seed and settings give identical `events.jsonl`.
- **Placeholder guard:** a run with placeholder traffic prints the warning.

## 3. Experiments: what each must show to be usable
| Experiment | Usable when |
|---|---|
| `mix` | 10 seeds per level; encounters > 30 per run (else lengthen the run); chart of three lines vs `v2v_share` |
| `measure` | Error reported per level with min to max over seeds; unmatched counted |
| `fines` | False fines reported for every setting, including any that are above zero |
| `wrongway` | Detected, missed and false alarms reported |
| `offline` | Delivered share and delay reported per loss level |
| `rain` | The same tables in rain conditions |
We report whatever the numbers are. "Passed" means the experiment ran properly and is reported honestly, not that the number looks good.

## 4. Road video checks
- `check.py`: mean absolute speed error on the 30 hand-timed vehicles, plus the 3 worst cases with a reason (hidden, two vehicles merged, glare).
- Vehicles counted by software vs the hand count for the same 15 minutes.
- Dusk clip: same check, reported separately in the failure section.
- `match_real.py`: on the 30 hand-matched vehicles, report correct, wrong, ambiguous and unmatched matches. A wrong match is the worst error (it could fine the wrong driver), so list every one with a reason.

## 5. Release checks (Sat 19)
- Delete the local clone, clone fresh, follow the README word for word on a second laptop if possible. Every command works.
- Every number in the README, deck, video and idea text traces to `results/` or [SOURCES.md](SOURCES.md).
- Video under 2 minutes; deck 10 slides or fewer; idea text has all 8 parts.
- No raw video, plates, faces, keys or personal details in the repo.
