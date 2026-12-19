"""docs/TEST_PLAN.md section 4: road-video tools on a synthetic clip and small synthetic CSVs."""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

ROAD_VIDEO = Path(__file__).resolve().parent.parent / "road-video"
if str(ROAD_VIDEO) not in sys.path:
    sys.path.insert(0, str(ROAD_VIDEO))

import calib  # noqa: E402
import check  # noqa: E402
import match_real  # noqa: E402
import speed_from_video as sfv  # noqa: E402
from velink.config import load_config  # noqa: E402

# Synthetic clip: 320x120 at 30 fps, grey road, a white 40x24 box moving 4 px/frame.
WIDTH, HEIGHT, FPS = 320, 120, 30
GREY, WHITE = 128, 255
BOX_W, BOX_H, BOX_Y = 40, 24, 50
PX_PER_FRAME = 4
LEAD_FRAMES, FRAMES = 10, 110
LINE_A_X, LINE_B_X, DISTANCE_M = 100, 220, 12.0  # 120 px = 12 m, so 0.1 m/px
SYNC_OFFSET_S = 2.0
KNOWN_KMH = PX_PER_FRAME * FPS * (DISTANCE_M / (LINE_B_X - LINE_A_X)) * calib.KMH_PER_MS  # 43.2
PARAMS = sfv.VideoParams(history=500, var_threshold=16.0, detect_shadows=True, kernel_px=5,
                         min_area_px=200.0, max_match_px=60.0, max_missed_frames=5)


def _writer(tmp_path: Path) -> tuple[cv2.VideoWriter, Path]:
    for fourcc, ext in (("mp4v", ".mp4"), ("MJPG", ".avi")):
        path = tmp_path / f"synthetic{ext}"
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*fourcc), FPS, (WIDTH, HEIGHT))
        if writer.isOpened():
            return writer, path
    pytest.skip("OpenCV cannot write mp4v or MJPG video here")


def make_clip(tmp_path: Path, rightward: bool) -> Path:
    writer, path = _writer(tmp_path)
    for i in range(FRAMES):
        frame = np.full((HEIGHT, WIDTH, 3), GREY, np.uint8)
        if i >= LEAD_FRAMES:
            step = (i - LEAD_FRAMES) * PX_PER_FRAME
            x = step if rightward else WIDTH - BOX_W - step
            cv2.rectangle(frame, (x, BOX_Y), (x + BOX_W, BOX_Y + BOX_H), (WHITE,) * 3, -1)
        writer.write(frame)
    writer.release()
    return path


def entry_for(path: Path) -> dict[str, Any]:
    return {"file": path.name, "camera": "A", "position_m": 0.0, "sync_offset_s": SYNC_OFFSET_S, "fps": FPS,
            "line_a": [[LINE_A_X, 0], [LINE_A_X, HEIGHT - 1]], "line_b": [[LINE_B_X, 0], [LINE_B_X, HEIGHT - 1]],
            "distance_m": DISTANCE_M}


# speed_from_video.py

@pytest.mark.parametrize("rightward, direction", [(True, 1), (False, -1)])
def test_measured_speed_and_direction(tmp_path: Path, rightward: bool, direction: int) -> None:
    path = make_clip(tmp_path, rightward)
    rows = sfv.measure(path, entry_for(path), PARAMS)
    assert len(rows) == 1
    row = rows[0]
    assert row["speed_kmh"] == pytest.approx(KNOWN_KMH, rel=0.05)
    assert row["direction"] == direction
    first_line_frame = row["frame_a"] if rightward else row["frame_b"]
    assert min(row["t_a"], row["t_b"]) == pytest.approx(first_line_frame / FPS + SYNC_OFFSET_S, abs=1e-3)


def test_cli_writes_vehicles_csv(tmp_path: Path) -> None:
    path = make_clip(tmp_path, True)
    cal = tmp_path / "calibration.json"
    cal.write_text(json.dumps({"videos": [entry_for(path)]}), encoding="utf-8")
    out = tmp_path / "vehicles.csv"
    assert sfv.main([str(path), "--calibration", str(cal), "--out", str(out)]) == 0
    with open(out, newline="", encoding="utf-8") as f:
        assert csv.DictReader(f).fieldnames == calib.VEHICLE_COLUMNS
    assert len(calib.load_vehicles(out)) == 1


def test_crossing_fraction() -> None:
    line = ((10.0, 0.0), (10.0, 20.0))
    assert sfv.crossing_fraction((8.0, 5.0), (12.0, 5.0), line) == pytest.approx(0.5)
    assert sfv.crossing_fraction((0.0, 5.0), (4.0, 5.0), line) is None
    assert sfv.crossing_fraction((8.0, 30.0), (12.0, 30.0), line) is None  # passes beyond the line's end


def test_unfilled_calibration_entry_is_rejected() -> None:
    example = calib.load_entries()[0]  # the EXAMPLE entry has zeros
    with pytest.raises(ValueError):
        calib.validate_entry(example)


def test_video_params_come_from_config() -> None:
    v = load_config()["video"]
    params = sfv.VideoParams.from_config(load_config())
    assert params.history == v["mog2_history"] and params.min_area_px == v["min_area_px"]
    assert params.max_missed_frames == v["max_missed_frames"]


# check.py

def test_hand_speed_from_frames() -> None:
    assert check.hand_speed_kmh(100, 130, 10.0, 30) == pytest.approx(36.0)  # 10 m in 1 s
    assert check.hand_speed_kmh(130, 100, 10.0, 30) == pytest.approx(36.0)
    with pytest.raises(ValueError):
        check.hand_speed_kmh(5, 5, 10.0, 30)


def vehicle(vid: int, frame_a: float, frame_b: float, speed: float, t_b: float = 0.0,
            direction: int = 1) -> dict[str, Any]:
    return {"vehicle_id": vid, "t_a": 0.0, "t_b": t_b, "direction": direction, "speed_kmh": speed,
            "bbox_area_px": 1000.0, "frame_a": frame_a, "frame_b": frame_b}


def test_compare_mae_and_unmatched() -> None:
    entry = {"fps": 30, "distance_m": 10.0}
    truth = [{"vehicle_note": "car", "frame_a": "100", "frame_b": "130"},   # 36 km/h
             {"vehicle_note": "bike", "frame_a": "300", "frame_b": "320"},  # 54 km/h
             {"vehicle_note": "bus", "frame_a": "900", "frame_b": "960"}]   # no software vehicle near
    vehicles = [vehicle(1, 102.0, 131.0, 38.0), vehicle(2, 299.0, 320.0, 50.0)]
    rows = check.compare(truth, vehicles, entry, tolerance=15)
    assert [r["abs_error_kmh"] for r in rows] == pytest.approx([2.0, 4.0, None])
    assert check.mean_abs_error(rows) == pytest.approx(3.0)
    assert [r["vehicle_note"] for r in check.worst(rows)] == ["bike", "car"]


def test_check_empty_truth_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    truth = tmp_path / "ground_truth.csv"
    truth.write_text("vehicle_note,frame_a,frame_b\n", encoding="utf-8")
    out = tmp_path / "video.csv"
    assert check.main(["--truth", str(truth), "--out", str(out)]) == 0
    assert "no hand-timed vehicles yet" in capsys.readouterr().out.lower()
    assert not out.exists()


# match_real.py

def write_vehicles(path: Path, rows: list[dict[str, Any]]) -> Path:
    return calib.write_csv(rows, calib.VEHICLE_COLUMNS, path)


A_ROWS = [vehicle(1, 290, 300, 60.0, t_b=10.0), vehicle(2, 1190, 1200, 60.0, t_b=40.0),
          vehicle(3, 2090, 2100, 90.0, t_b=70.0)]
# 250 m at 60 km/h = 15 s: B1 fits A1, B2 fits A2; B3 is far outside every window.
B_ROWS = [vehicle(1, 750, 759, 50.0, t_b=25.3), vehicle(2, 1650, 1656, 70.0, t_b=55.2),
          vehicle(3, 5990, 6000, 60.0, t_b=200.0)]
TRUTH = [{"vehicle_note": "car one", "frame_A": "295", "frame_B": "755"},     # correct
         {"vehicle_note": "car two", "frame_A": "2095", "frame_B": "1653"},   # B2 is really A3: wrong
         {"vehicle_note": "car three", "frame_A": "2095", "frame_B": "5995"},  # unmatched
         {"vehicle_note": "sync 1", "frame_A": "295", "frame_B": "755"}]      # excluded


def test_match_real_scoring() -> None:
    config = load_config()
    outcome = match_real.run_matching(A_ROWS, B_ROWS, 250.0, config["match"])
    assert outcome == {1: ("time", 1), 2: ("time", 2), 3: ("none", None)}
    pairs = match_real.score(TRUTH, A_ROWS, B_ROWS, outcome, tolerance=15)
    assert [p["status"] for p in pairs] == ["correct", "wrong", "unmatched"]
    result = match_real.summarize(pairs, match_real.speed_changes(A_ROWS, B_ROWS, outcome))
    assert result == {"correct": 1, "wrong": 1, "ambiguous": 0, "unmatched": 1, "matched_total": 2,
                      "share_faster_at_B": 0.5, "mean_speed_change_kmh": 0.0}


def test_matched_upstream_report_is_consumed() -> None:
    a = [vehicle(1, 0, 10, 60.0, t_b=10.0)]
    b = [vehicle(1, 0, 10, 60.0, t_b=25.0), vehicle(2, 20, 30, 60.0, t_b=25.5)]
    outcome = match_real.run_matching(a, b, 250.0, load_config()["match"])
    assert outcome == {1: ("time", 1), 2: ("none", None)}


def test_match_real_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cal = tmp_path / "calibration.json"
    entries = [{"file": "a.mp4", "camera": "A", "position_m": 0.0}, {"file": "b.mp4", "camera": "B",
                                                                       "position_m": 250.0, "fps": 30}]
    cal.write_text(json.dumps({"videos": entries}), encoding="utf-8")
    truth = tmp_path / "truth.csv"
    calib.write_csv(TRUTH, ["vehicle_note", "frame_A", "frame_B"], truth)
    out = tmp_path / "realmatch.csv"
    args = ["--calibration", str(cal), "--truth", str(truth), "--out", str(out),
            "--vehicles-a", str(write_vehicles(tmp_path / "a.csv", A_ROWS)),
            "--vehicles-b", str(write_vehicles(tmp_path / "b.csv", B_ROWS))]
    assert match_real.main(args) == 0
    assert "car two" in capsys.readouterr().out
    [row] = calib.read_rows(out)
    assert (row["correct"], row["wrong"], row["unmatched"], row["matched_total"]) == ("1", "1", "1", "2")


def test_match_real_empty_truth(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    truth = tmp_path / "truth.csv"
    truth.write_text("vehicle_note,frame_A,frame_B\nsync 1,10,20\n", encoding="utf-8")
    out = tmp_path / "realmatch.csv"
    assert match_real.main(["--truth", str(truth), "--out", str(out)]) == 0
    assert "no hand-matched vehicles yet" in capsys.readouterr().out.lower()
    assert not out.exists()


# Regressions and speed-ups (15 Dec)

def test_vehicle_hidden_for_a_few_frames_keeps_its_track() -> None:
    """20 px a frame, hidden for 4 frames: it reappears 100 px on, which is still 20 px a frame."""
    lines = (((100.0, 0.0), (100.0, 99.0)), ((300.0, 0.0), (300.0, 99.0)))
    state = sfv.TrackerState()
    for frame in range(20):
        hidden = 8 <= frame < 12
        blobs = [] if hidden else [sfv.Blob((20.0 * frame, 50.0), 900.0)]
        state = sfv.step(state, blobs, frame, lines, PARAMS)
    tracks = state.finished + state.live
    assert len(tracks) == 1
    assert (tracks[0].frame_a, tracks[0].frame_b) == (pytest.approx(5.0), pytest.approx(15.0))


@pytest.mark.parametrize("rightward", [True, False])
def test_crop_and_scale_do_not_change_the_measurement(tmp_path: Path, rightward: bool) -> None:
    path = make_clip(tmp_path, rightward)
    full = sfv.measure(path, entry_for(path), PARAMS)[0]
    fast = sfv.measure(path, entry_for(path), replace(PARAMS, scale=0.5, roi_along_m=6.0, roi_across_m=3.0))[0]
    assert fast["direction"] == full["direction"]
    assert fast["speed_kmh"] == pytest.approx(full["speed_kmh"], rel=0.02)
    assert fast["bbox_area_px"] == pytest.approx(full["bbox_area_px"], rel=0.25)


def test_region_covers_both_lines_with_room_for_a_long_vehicle() -> None:
    entry = {"line_a": [[600, 500], [600, 850]], "line_b": [[1300, 500], [1300, 850]], "distance_m": 20.0}
    x0, y0, x1, y1 = sfv.region(entry, (1080, 1920), replace(PARAMS, roi_along_m=12.0, roi_across_m=4.0))
    assert (x0, x1) == (180, 1720) and (y0, y1) == (360, 990)  # 35 px per metre


def test_sync_offset_handles_vehicles_going_from_b_to_a() -> None:
    entry_b = {"fps": 30.0}
    away = {"vehicle_id": 1, "t_b": 40.0, "speed_kmh": 50.0, "direction": -1, "frame_a": 1200.0, "frame_b": 1200.0}
    truth = [{"vehicle_note": "sync bus", "frame_A": "1200", "frame_B": "600"}]  # at B first, 18 s before A
    offset = match_real.suggested_sync_offset(truth, [away], entry_b, 250.0, 15.0)
    assert offset == pytest.approx(40.0 - 18.0 - 20.0)


def test_check_pairs_only_vehicles_going_the_same_way() -> None:
    entry = {"fps": 30.0, "distance_m": 20.0}
    vehicles = [{"frame_a": 101.0, "frame_b": 61.0, "direction": -1, "speed_kmh": 54.0},
                {"frame_a": 104.0, "frame_b": 154.0, "direction": 1, "speed_kmh": 43.2}]
    rows = check.compare([{"vehicle_note": "car", "frame_a": "100", "frame_b": "150"}], vehicles, entry, 15.0)
    assert rows[0]["sw_speed_kmh"] == 43.2


def test_missing_video_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Cannot open video"):
        sfv.measure(tmp_path / "none.mp4", entry_for(tmp_path / "none.mp4"), PARAMS)


LANES = (((100.0, 0.0), (100.0, 99.0)), ((300.0, 0.0), (300.0, 99.0)))


def test_a_new_vehicle_is_not_taken_for_one_that_just_left() -> None:
    """A car leaves at the right edge; two frames later another enters there, going the other way."""
    state = sfv.TrackerState()
    for frame in range(50):
        right, left = 20.0 * frame, 400.0 - 20.0 * (frame - 22)
        blobs = [sfv.Blob((x, y), 900.0) for x, y, seen in
                 ((right, 60.0, frame <= 19), (left, 40.0, frame >= 22 and left >= 0)) if seen]
        state = sfv.step(state, blobs, frame, LANES, PARAMS)
    crossed = [t for t in state.finished + state.live if t.frame_a is not None and t.frame_b is not None]
    assert len(crossed) == 2


def test_a_hidden_vehicle_is_not_swapped_for_one_going_the_other_way() -> None:
    state = sfv.TrackerState()
    for frame in range(8):
        state = sfv.step(state, [sfv.Blob((20.0 * frame, 60.0), 900.0)], frame, LANES, PARAMS)
    for frame in (8, 9):
        state = sfv.step(state, [], frame, LANES, PARAMS)
    state = sfv.step(state, [sfv.Blob((90.0, 60.0), 900.0)], 10, LANES, PARAMS)  # behind where it was
    assert len(state.live) == 2


def test_lines_outside_the_picture_are_reported() -> None:
    entry = {"file": "x.mp4", "line_a": [[5000, 5], [5000, 90]], "line_b": [[5200, 5], [5200, 90]], "distance_m": 20.0}
    with pytest.raises(ValueError, match="outside the picture"):
        sfv.region(entry, (100, 200), replace(PARAMS, roi_along_m=1.0, roi_across_m=1.0))


@pytest.mark.parametrize("size", [(21, 21), (40, 12), (26, 22)])
@pytest.mark.parametrize("scale", [1.0, 0.5])
def test_smallest_vehicles_are_kept_at_every_scale(size: tuple[int, int], scale: float) -> None:
    """Just over min_area_px = 400 at full resolution, so it must be found at half resolution too."""
    work = replace(PARAMS, min_area_px=400.0, scale=scale).scaled()
    subtractor = sfv.make_subtractor(work)
    frame = np.full((120, 160, 3), GREY, np.uint8)
    box = (0, 0, 160, 120)
    for _ in range(5):
        sfv.detect_blobs(subtractor, sfv.working_frame(frame, box, scale), work)
    frame[40:40 + size[1], 60:60 + size[0]] = WHITE
    assert len(sfv.detect_blobs(subtractor, sfv.working_frame(frame, box, scale), work)) == 1
