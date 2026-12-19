"""Compare a vehicles CSV with ground_truth.csv: mean absolute speed error and the 3 worst cases.
docs/TEST_PLAN.md section 4. Task T19.

Usage: python road-video/check.py [--video NAME] [--vehicles road-video/out/<stem>_vehicles.csv]
           [--truth road-video/ground_truth.csv] [--calibration road-video/calibration.json] [--out results/video.csv]

Hand speed = distance_m * fps / |frame_b - frame_a| * 3.6. Each hand-timed vehicle is paired with the software
vehicle going the same way whose frame_a is nearest, within [video] frame_tolerance frames. --video defaults to the first
calibration.json entry. Writes results/video.csv (one row per hand-timed vehicle).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import calib  # noqa: E402
from velink.config import load_config  # noqa: E402

RESULT_COLUMNS = ["vehicle_note", "hand_speed_kmh", "sw_speed_kmh", "abs_error_kmh"]
WORST_N = 3
DECIMALS = 2


def hand_speed_kmh(frame_a: float, frame_b: float, distance_m: float, fps: float) -> float:
    if frame_a == frame_b:
        raise ValueError(f"frame_a and frame_b are both {frame_a}: cannot time this vehicle")
    return distance_m * fps / abs(frame_b - frame_a) * calib.KMH_PER_MS


def same_way(vehicles: list[dict[str, Any]], frame_a: float, frame_b: float) -> list[dict[str, Any]]:
    """The vehicles that crossed the two lines in the same order as the hand-timed one."""
    direction = 1 if frame_a < frame_b else -1
    return [v for v in vehicles if v["direction"] == direction]


def nearest_vehicle(frame: float, vehicles: list[dict[str, Any]], key: str,
                    tolerance: float) -> dict[str, Any] | None:
    """The vehicle whose `key` frame is nearest `frame`, if within `tolerance` frames."""
    if not vehicles:
        return None
    best = min(vehicles, key=lambda v: abs(v[key] - frame))
    return best if abs(best[key] - frame) <= tolerance else None


def compare(truth: list[dict[str, str]], vehicles: list[dict[str, Any]], entry: dict[str, Any],
            tolerance: float) -> list[dict[str, Any]]:
    """One row per hand-timed vehicle; sw_speed_kmh and abs_error_kmh are None when no software vehicle pairs."""
    fps, distance = float(entry["fps"]), float(entry["distance_m"])
    rows = []
    for t in truth:
        frame_a, frame_b = float(t["frame_a"]), float(t["frame_b"])
        hand = hand_speed_kmh(frame_a, frame_b, distance, fps)
        sw = nearest_vehicle(frame_a, same_way(vehicles, frame_a, frame_b), "frame_a", tolerance)
        sw_speed = None if sw is None else sw["speed_kmh"]
        rows.append({"vehicle_note": t["vehicle_note"], "hand_speed_kmh": hand, "sw_speed_kmh": sw_speed,
                     "abs_error_kmh": None if sw_speed is None else abs(sw_speed - hand)})
    return rows


def mean_abs_error(rows: list[dict[str, Any]]) -> float | None:
    errors = [r["abs_error_kmh"] for r in rows if r["abs_error_kmh"] is not None]
    return sum(errors) / len(errors) if errors else None


def worst(rows: list[dict[str, Any]], n: int = WORST_N) -> list[dict[str, Any]]:
    matched = [r for r in rows if r["abs_error_kmh"] is not None]
    return sorted(matched, key=lambda r: r["abs_error_kmh"], reverse=True)[:n]


def _fmt(value: float | None) -> str:
    return "" if value is None else f"{value:.{DECIMALS}f}"


def summary(rows: list[dict[str, Any]]) -> str:
    matched = [r for r in rows if r["abs_error_kmh"] is not None]
    unmatched = [r for r in rows if r["abs_error_kmh"] is None]
    mae = mean_abs_error(rows)
    lines = [f"Hand-timed vehicles: {len(rows)}; matched {len(matched)}; unmatched {len(unmatched)}",
             f"Mean absolute speed error: {_fmt(mae) or 'n/a'} km/h",
             f"{WORST_N} worst cases (add the reason after watching the clip: hidden, merged, glare, shake):"]
    lines += [f"  {r['vehicle_note']}: hand {_fmt(r['hand_speed_kmh'])}, software {_fmt(r['sw_speed_kmh'])}, "
              f"error {_fmt(r['abs_error_kmh'])} km/h" for r in worst(rows)]
    lines += [f"  unmatched: {r['vehicle_note']} (hand {_fmt(r['hand_speed_kmh'])} km/h)" for r in unmatched]
    return "\n".join(lines)


def to_csv_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: (_fmt(v) if k != "vehicle_note" else v) for k, v in r.items()} for r in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", default=None, help="file name in calibration.json (default: first entry)")
    parser.add_argument("--vehicles", default=None, help="default: road-video/out/<stem>_vehicles.csv")
    parser.add_argument("--truth", default=str(calib.HERE / "ground_truth.csv"))
    parser.add_argument("--calibration", default=str(calib.CALIBRATION_PATH))
    parser.add_argument("--out", default=str(calib.RESULTS / "video.csv"))
    args = parser.parse_args(argv)

    truth = calib.read_rows(args.truth)
    if not truth:
        print(f"No hand-timed vehicles yet in {args.truth}: nothing to check, no results written.")
        return 0
    entries = calib.load_entries(args.calibration)
    entry = calib.find_entry(entries, args.video) if args.video else entries[0]
    calib.validate_entry(entry)
    vehicles = calib.load_vehicles(args.vehicles or calib.vehicles_path(entry))
    tolerance = float(load_config()["video"]["frame_tolerance"])
    rows = compare(truth, vehicles, entry, tolerance)
    out = calib.write_csv(to_csv_rows(rows), RESULT_COLUMNS, args.out)
    print(f"Video: {entry['file']}")
    print(summary(rows))
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(calib.run_cli(main))
