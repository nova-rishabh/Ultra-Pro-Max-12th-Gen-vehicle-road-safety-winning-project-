"""Write phone/cases.json: the in-car rules' answers for scripted drives, worked out by velink.

The phone demo (phone/rules.js) is a JavaScript copy of two in-car rules: the speed check
(velink.relay.Onboard.sample) and the fog check (velink.fog.follow_check). phone/rules.test.mjs runs
the same inputs through the copy and must give the same answers, so the two can't drift apart.
tests/test_phone.py checks this file is up to date. Run `python phone/make_cases.py` after changing
either rule or config/default.toml.
"""

from __future__ import annotations

import json
import sys
from math import inf
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from velink.config import load_config  # noqa: E402
from velink.fog import Beacon, follow_check  # noqa: E402
from velink.relay import Onboard  # noqa: E402
from velink.rules import CHAIN_LENGTH  # noqa: E402

OUT = ROOT / "phone" / "cases.json"

# (name, deck page, title, seconds, ((from time s, km/h), ...)). Speeds from the idea presentation.
DRIVES = (
    ("second_warning", 5, "Car A gets a second warning", 15.0, ((0.0, 58.0), (10.0, 56.0))),
    ("incident", 6, "Third reading over the limit: incident A-001", 25.0, ((0.0, 58.0), (10.0, 56.0), (20.0, 54.0))),
    ("slows_down", 8, "At 39 km/h, the warnings stop", 30.0, ((0.0, 58.0), (10.0, 56.0), (20.0, 39.0))),
    ("cooldown", 8, "The four-minute cooldown, then A-002", 270.0,
     ((0.0, 58.0), (10.0, 56.0), (20.0, 54.0), (30.0, 38.0), (40.0, 50.0), (50.0, 52.0), (60.0, 55.0),
      (70.0, 39.0), (230.0, 38.0), (240.0, 46.0), (250.0, 48.0), (260.0, 50.0))),
)

# Edge cases for the copy, not shown in the demo: (name, title, ((t s, km/h), ...)).
EDGE_DRIVES = (
    ("stays_over", "Still over the limit after an incident: silent until a return to the limit",
     tuple((float(t), 58.0) for t in range(0, 51, 10)) + ((60.0, 30.0), (70.0, 58.0))),
    ("check_timing", "Repeated time, readings between checks, and the 1e-9 tolerance on the next check",
     ((0.0, 50.0), (0.0, 50.0), (5.0, 50.0), (9.9999999999, 50.0), (19.9999999, 50.0), (20.0, 50.0), (30.0, 40.0))),
)

# (name, title, me, other, now). Beacons are (vid, t, road, pos_m, speed_kmh, direction). Page 2 example:
# 36 km/h behind 18 km/h with a 40 m gap, which closes in 8 s.
FOG = (
    ("page2", "Deck page 2: 36 km/h behind 18 km/h, 40 m apart", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 40.0, 18.0, 1), 0.0),
    ("far", "Same speeds, 100 m apart: closes in 20 s, so watch", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 100.0, 18.0, 1), 0.0),
    ("faster_ahead", "The car ahead is faster", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 40.0, 50.0, 1), 0.0),
    ("stale", "The last message is 1.5 s old: no information, never clear", ("me", 1.5, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 40.0, 18.0, 1), 1.5),
    ("missing", "No message at all", ("me", 0.0, "r", 0.0, 36.0, 1), None, 0.0),
    ("other_road", "The other car is on a different road", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "s", 40.0, 18.0, 1), 0.0),
    ("oncoming", "The other car travels the other way", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 40.0, 18.0, -1), 0.0),
    ("behind", "The other car is behind", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", -40.0, 18.0, 1), 0.0),
    ("carried_forward", "A 0.5 s old message is carried forward to now", ("me", 0.5, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 40.0, 18.0, 1), 0.5),
    ("exactly_max_age", "A message exactly 1 s old still counts", ("me", 1.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 45.0, 18.0, 1), 1.0),
    ("from_the_future", "A message stamped after now gives no information", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.5, "r", 40.0, 18.0, 1), 0.0),
    ("other_direction_of_travel", "Both cars travel towards lower positions; the slower one is ahead", ("me", 0.0, "r", 100.0, 36.0, -1), ("ahead", 0.0, "r", 60.0, 18.0, -1), 0.0),
    ("same_speed", "Same speed: the gap does not close", ("me", 0.0, "r", 0.0, 36.0, 1), ("ahead", 0.0, "r", 40.0, 36.0, 1), 0.0),
)


def _speed_at(profile: tuple[tuple[float, float], ...], t: float) -> float:
    return [kmh for t0, kmh in profile if t0 <= t + 1e-9][-1]


def _finite(x: float) -> float | None:
    """JSON has no infinity: None stands for it."""
    return None if x == inf else round(x, 9)


def _run(name: str, readings, config: dict) -> tuple[list, list]:
    car = Onboard(f"phone-{name}", "A", config)
    samples, expected = [], []
    for t, speed in readings:
        count, incident = car.sample(t, speed)
        samples.append([t, speed])
        expected.append({"warning": count, "incident": car.labels[incident.event_id] if incident else None,
                         "cooldown_left_s": car.cooldown_left(t)})
    return samples, expected


def drive_case(name: str, page: int, title: str, seconds: float, profile, config: dict) -> dict:
    step = config["phone"]["gps_step_s"]
    readings = [(k * step, _speed_at(profile, k * step)) for k in range(round(seconds / step) + 1)]
    samples, expected = _run(name, readings, config)
    return {"name": name, "page": page, "title": title, "vehicle": "A", "samples": samples, "expected": expected}


def edge_case(name: str, title: str, readings, config: dict) -> dict:
    samples, expected = _run(name, readings, config)
    return {"name": name, "title": title, "vehicle": "A", "samples": samples, "expected": expected}


def fog_case(name: str, title: str, me, other, now: float, config: dict) -> dict:
    fog = config["fog"]
    check = follow_check(Beacon(*me), Beacon(*other) if other else None, now, fog["max_age_s"], fog["warn_within_s"])
    beacon = lambda b: dict(zip(("vid", "t", "road", "pos_m", "speed_kmh", "direction"), b)) if b else None
    return {"name": name, "title": title, "me": beacon(me), "other": beacon(other), "now": now,
            "expected": {"status": check.status, "alert": check.alert, "gap_m": _finite(check.gap_m),
                         "closing_ms": _finite(check.closing_ms), "time_to_close_s": _finite(check.time_to_close_s)}}


def build() -> dict:
    config = load_config()
    relay, fog, phone = config["relay"], config["fog"], config["phone"]
    return {
        "source": "phone/make_cases.py from velink.relay.Onboard and velink.fog.follow_check",
        "config": {"limit_kmh": config["rules"]["limit_kmh"], "warning_interval_s": relay["warning_interval_s"],
                   "cooldown_s": relay["cooldown_s"], "warnings_for_incident": CHAIN_LENGTH,
                   "max_carriers": relay["max_carriers"],
                   "fog_max_age_s": fog["max_age_s"], "fog_warn_within_s": fog["warn_within_s"],
                   "gps_step_s": phone["gps_step_s"], "fog_me_kmh": phone["fog_me_kmh"], "fog_ahead_kmh": phone["fog_ahead_kmh"],
                   "fog_start_gap_m": phone["fog_start_gap_m"], "fog_end_gap_m": phone["fog_end_gap_m"]},
        "drives": [drive_case(*d, config) for d in DRIVES],
        "edge_drives": [edge_case(*d, config) for d in EDGE_DRIVES],
        "fog": [fog_case(*f, config) for f in FOG],
    }


def main() -> int:
    OUT.write_text(json.dumps(build(), indent=1, allow_nan=False) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
