"""Real matching test: velink.match on vehicles from cameras A and B, checked against
ground_truth_match.csv. Writes results/realmatch.csv (docs/TRD.md section 7). Task T19b.

Usage: python road-video/match_real.py [--video-a NAME] [--video-b NAME] [--vehicles-a CSV] [--vehicles-b CSV]
           [--truth road-video/ground_truth_match.csv] [--calibration ...] [--out results/realmatch.csv]

Each vehicles row becomes a PassReport (t = t_b, already sync-corrected; no tag). B reports, in time order,
are matched with velink.match.match() against the pool of A reports, gap = position_m(B) - position_m(A);
a matched A report leaves the pool. Line_a/line_b must be drawn in the same road direction in both videos.

Scoring per hand pair (vehicle_note, frame_A, frame_B; rows starting "sync" are excluded): the software
vehicle at each camera is the one whose [frame_a, frame_b] span is nearest the hand frame, within
[video] frame_tolerance. correct = B's vehicle was matched to A's vehicle; wrong = matched to another one;
ambiguous / unmatched = the method's result (unmatched also when the video missed the vehicle at B).
matched_total, share_faster_at_B and mean_speed_change_kmh cover every software match, not only hand pairs.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import calib  # noqa: E402
from velink.config import load_config  # noqa: E402
from velink.match import match  # noqa: E402
from velink.messages import PassReport  # noqa: E402

SUMMARY_COLUMNS = ["correct", "wrong", "ambiguous", "unmatched", "matched_total",
                   "share_faster_at_B", "mean_speed_change_kmh"]
SYNC_PREFIX = "sync"
MATCHED_METHODS = ("time", "tag")
DECIMALS = 3

Outcome = dict[int, tuple[str, int | None]]  # B vehicle_id -> (method, matched A vehicle_id)


def to_report(row: dict[str, Any], src: str) -> PassReport:
    return PassReport(src=src, t=row["t_b"], speed_kmh=row["speed_kmh"], direction=row["direction"],
                      tag_hash=None, over_limit=False, warned=False)


def _match_one_way(up_rows: list[dict[str, Any]], down_rows: list[dict[str, Any]], up: str, down: str,
                   gap_m: float, match_cfg: dict[str, Any]) -> dict[int, tuple[str, int | None]]:
    """Match each downstream vehicle against the upstream pool, in time order; matches are consumed.
    Returns downstream vehicle_id -> (method, matched upstream vehicle_id)."""
    reports = [(to_report(r, up), r["vehicle_id"]) for r in up_rows]
    pool = [rep for rep, _ in reports]
    up_id = {id(rep): vid for rep, vid in reports}
    out: dict[int, tuple[str, int | None]] = {}
    for row in sorted(down_rows, key=lambda r: r["t_b"]):
        result = match(to_report(row, down), pool, gap_m, **match_cfg)
        if result.report is not None:
            pool = [rep for rep in pool if rep is not result.report]
        out[row["vehicle_id"]] = (result.method, None if result.report is None else up_id[id(result.report)])
    return out


def run_matching(a_rows: list[dict[str, Any]], b_rows: list[dict[str, Any]], gap_m: float,
                 match_cfg: dict[str, Any]) -> Outcome:
    """Direction +1 travels A to B, so B vehicles are matched against an A pool. Direction -1 travels
    B to A, so A vehicles are matched against a B pool. Keyed by B vehicle_id either way."""
    def side(rows: list[dict[str, Any]], d: int) -> list[dict[str, Any]]:
        return [r for r in rows if r["direction"] == d]

    outcome: Outcome = _match_one_way(side(a_rows, 1), side(b_rows, 1), "A", "B", gap_m, match_cfg)
    backwards = _match_one_way(side(b_rows, -1), side(a_rows, -1), "B", "A", gap_m, match_cfg)
    matched_b = {b: (method, a) for a, (method, b) in backwards.items() if b is not None}
    for row in side(b_rows, -1):
        outcome[row["vehicle_id"]] = matched_b.get(row["vehicle_id"], ("none", None))
    return outcome


def frame_distance(vehicle: dict[str, Any], frame: float) -> float:
    """0 if `frame` falls between the vehicle's two crossings, else the distance to the nearer one."""
    lo, hi = sorted((vehicle["frame_a"], vehicle["frame_b"]))
    return max(lo - frame, 0.0, frame - hi)


def nearest_id(frame: float, vehicles: list[dict[str, Any]], tolerance: float) -> int | None:
    def key(v: dict[str, Any]) -> tuple[float, float]:
        return frame_distance(v, frame), abs((v["frame_a"] + v["frame_b"]) / 2.0 - frame)

    if not vehicles:
        return None
    best = min(vehicles, key=key)
    return best["vehicle_id"] if frame_distance(best, frame) <= tolerance else None


def classify(sw_a: int | None, sw_b: int | None, outcome: Outcome) -> tuple[str, int | None]:
    """Status of one hand pair and the A vehicle the method chose."""
    if sw_b is None:
        return "unmatched", None
    method, got = outcome.get(sw_b, ("none", None))
    if method not in MATCHED_METHODS:
        return ("ambiguous" if method == "ambiguous" else "unmatched"), None
    return ("correct" if got == sw_a else "wrong"), got


def score(truth: list[dict[str, str]], a_rows: list[dict[str, Any]], b_rows: list[dict[str, Any]],
          outcome: Outcome, tolerance: float) -> list[dict[str, Any]]:
    """One entry per non-sync hand pair: note, frames, software ids, status, the A id the method chose."""
    pairs = []
    for t in truth:
        if t["vehicle_note"].lower().startswith(SYNC_PREFIX):
            continue
        frame_a, frame_b = float(t["frame_A"]), float(t["frame_B"])
        sw_a, sw_b = nearest_id(frame_a, a_rows, tolerance), nearest_id(frame_b, b_rows, tolerance)
        status, got = classify(sw_a, sw_b, outcome)
        pairs.append({"vehicle_note": t["vehicle_note"], "frame_A": frame_a, "frame_B": frame_b,
                      "sw_a": sw_a, "sw_b": sw_b, "status": status, "matched_a": got})
    return pairs


def speed_changes(a_rows: list[dict[str, Any]], b_rows: list[dict[str, Any]], outcome: Outcome) -> list[float]:
    """speed at B minus speed at A for every software match."""
    a_speed = {r["vehicle_id"]: r["speed_kmh"] for r in a_rows}
    b_speed = {r["vehicle_id"]: r["speed_kmh"] for r in b_rows}
    return [b_speed[b] - a_speed[a] for b, (method, a) in outcome.items() if method in MATCHED_METHODS]


def summarize(pairs: list[dict[str, Any]], changes: list[float]) -> dict[str, Any]:
    counts = {k: sum(p["status"] == k for p in pairs) for k in ("correct", "wrong", "ambiguous", "unmatched")}
    faster = sum(c > 0 for c in changes) / len(changes) if changes else None
    mean_change = statistics.fmean(changes) if changes else None
    return {**counts, "matched_total": len(changes), "share_faster_at_B": faster, "mean_speed_change_kmh": mean_change}


def suggested_sync_offset(truth: list[dict[str, str]], a_rows: list[dict[str, Any]], entry_b: dict[str, Any],
                          gap_m: float, tolerance: float) -> float | None:
    """TRD 7 refinement from the sync vehicles: B offset so that t_B = t_A + gap / v_A for a vehicle going from A to B, or
    t_A - gap / v_A for one going from B to A. Median over them."""
    a_by_id = {r["vehicle_id"]: r for r in a_rows}
    offsets = []
    for t in truth:
        if not t["vehicle_note"].lower().startswith(SYNC_PREFIX):
            continue
        sw_a = nearest_id(float(t["frame_A"]), a_rows, tolerance)
        if sw_a is None or a_by_id[sw_a]["speed_kmh"] <= 0:
            continue
        a = a_by_id[sw_a]
        t_b_raw = float(t["frame_B"]) / float(entry_b["fps"])
        offsets.append(a["t_b"] + a["direction"] * gap_m / (a["speed_kmh"] / calib.KMH_PER_MS) - t_b_raw)
    return statistics.median(offsets) if offsets else None


def _fmt(value: Any) -> Any:
    return "" if value is None else round(value, DECIMALS) if isinstance(value, float) else value


def report_text(pairs: list[dict[str, Any]], result: dict[str, Any]) -> str:
    lines = [f"Hand pairs scored: {len(pairs)}",
             "  " + ", ".join(f"{k} {_fmt(result[k])}" for k in SUMMARY_COLUMNS)]
    missed = sum(p["sw_b"] is None for p in pairs)
    lines.append(f"  of the unmatched, {missed} were not detected by the video tool at B")
    wrong = [p for p in pairs if p["status"] == "wrong"]
    lines.append(f"Wrong matches ({len(wrong)}); add a reason for each after watching both clips:")
    lines += [f"  {p['vehicle_note']}: frame_A {p['frame_A']:g}, frame_B {p['frame_B']:g}; B vehicle {p['sw_b']} "
              f"matched to A vehicle {p['matched_a']}, hand says A vehicle {p['sw_a']}" for p in wrong]
    return "\n".join(lines)


def _camera_entries(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any]]:
    entries = calib.load_entries(args.calibration)
    a = calib.find_entry(entries, args.video_a) if args.video_a else calib.find_camera(entries, "A")
    b = calib.find_entry(entries, args.video_b) if args.video_b else calib.find_camera(entries, "B")
    return a, b


def _gap_m(entry_a: dict[str, Any], entry_b: dict[str, Any]) -> float:
    gap = float(entry_b["position_m"]) - float(entry_a["position_m"])
    if gap <= 0:
        raise ValueError(f"position_m of B ({entry_b['file']}) must be greater than A's ({entry_a['file']})")
    return gap


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video-a", default=None, help="camera A file name (default: entry with camera A)")
    parser.add_argument("--video-b", default=None, help="camera B file name (default: entry with camera B)")
    parser.add_argument("--vehicles-a", default=None)
    parser.add_argument("--vehicles-b", default=None)
    parser.add_argument("--truth", default=str(calib.HERE / "ground_truth_match.csv"))
    parser.add_argument("--calibration", default=str(calib.CALIBRATION_PATH))
    parser.add_argument("--out", default=str(calib.RESULTS / "realmatch.csv"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    truth = calib.read_rows(args.truth)
    if not [t for t in truth if not t["vehicle_note"].lower().startswith(SYNC_PREFIX)]:
        print(f"No hand-matched vehicles yet in {args.truth} (sync vehicles excluded): no results written.")
        return 0
    entry_a, entry_b = _camera_entries(args)
    gap_m = _gap_m(entry_a, entry_b)
    a_rows = calib.load_vehicles(args.vehicles_a or calib.vehicles_path(entry_a))
    b_rows = calib.load_vehicles(args.vehicles_b or calib.vehicles_path(entry_b))
    config = load_config()
    tolerance = float(config["video"]["frame_tolerance"])
    outcome = run_matching(a_rows, b_rows, gap_m, config["match"])
    pairs = score(truth, a_rows, b_rows, outcome, tolerance)
    result = summarize(pairs, speed_changes(a_rows, b_rows, outcome))
    out = calib.write_csv([{k: _fmt(result[k]) for k in SUMMARY_COLUMNS}], SUMMARY_COLUMNS, args.out)
    print(f"Cameras: A {entry_a['file']}, B {entry_b['file']}, gap {gap_m:g} m")
    print(report_text(pairs, result))
    offset = suggested_sync_offset(truth, a_rows, entry_b, gap_m, tolerance)
    if offset is not None:
        print(f"Sync vehicles suggest sync_offset_s = {offset:.{DECIMALS}f} for B "
              f"(calibration.json has {entry_b.get('sync_offset_s')}); rerun speed_from_video.py if you change it.")
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(calib.run_cli(main))
