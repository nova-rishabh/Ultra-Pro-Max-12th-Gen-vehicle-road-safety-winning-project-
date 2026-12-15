"""Video -> road-video/out/<stem>_vehicles.csv (vehicle_id, t_a, t_b, direction, speed_kmh, bbox_area_px,
then frame_a, frame_b for check.py). Method: docs/TRD.md section 7. Task T19.

Usage: python road-video/speed_from_video.py <video file or name in calibration.json>
           [--calibration road-video/calibration.json] [--out road-video/out/<stem>_vehicles.csv]

MOG2 background subtraction, morphological open/close, contours above a minimum area, nearest-neighbour
centroid tracking. A vehicle crosses a line in the frame where the segment from its previous to its current
centroid crosses that line's pixel segment (interpolated to a fraction of a frame).
Times are seconds from video start plus the entry's sync_offset_s. Tunables: [video] in config/default.toml.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterator

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import calib  # noqa: E402
from velink.config import load_config  # noqa: E402

MOG2_FOREGROUND = 255  # OpenCV MOG2 mask value for foreground (shadows are 127)
MASK_ON = 255
DECIMALS = 3
FPS_MISMATCH = 0.01  # warn if the file's fps differs from calibration.json by more than this

Point = tuple[float, float]
Segment = tuple[Point, Point]


@dataclass(frozen=True)
class VideoParams:
    history: int
    var_threshold: float
    detect_shadows: bool
    kernel_px: int
    min_area_px: float
    max_match_px: float
    max_missed_frames: int

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> VideoParams:
        v = config["video"]
        return cls(int(v["mog2_history"]), float(v["mog2_var_threshold"]), bool(v["detect_shadows"]),
                   int(v["kernel_px"]), float(v["min_area_px"]), float(v["max_match_px"]),
                   int(v["max_missed_frames"]))


@dataclass(frozen=True)
class Blob:
    centroid: Point
    area_px: float  # bounding-box area


@dataclass(frozen=True)
class Track:
    track_id: int
    centroid: Point
    frame: int  # last frame the vehicle was seen
    missed: int
    area_px: float  # largest bounding-box area seen
    frame_a: float | None = None
    frame_b: float | None = None


# Geometry

def _cross(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def crossing_fraction(p0: Point, p1: Point, line: Segment) -> float | None:
    """Fraction (0..1) along p0->p1 where it crosses `line`, or None if it doesn't."""
    (qx0, qy0), (qx1, qy1) = line
    rx, ry = p1[0] - p0[0], p1[1] - p0[1]
    sx, sy = qx1 - qx0, qy1 - qy0
    denom = _cross(rx, ry, sx, sy)
    if denom == 0:
        return None
    dx, dy = qx0 - p0[0], qy0 - p0[1]
    t = _cross(dx, dy, sx, sy) / denom
    u = _cross(dx, dy, rx, ry) / denom
    if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
        return t
    return None


def _segment(entry: dict[str, Any], key: str) -> Segment:
    (x0, y0), (x1, y1) = entry[key]
    return (float(x0), float(y0)), (float(x1), float(y1))


# Detection

def make_subtractor(params: VideoParams) -> cv2.BackgroundSubtractorMOG2:
    return cv2.createBackgroundSubtractorMOG2(history=params.history, varThreshold=params.var_threshold,
                                              detectShadows=params.detect_shadows)


def detect_blobs(subtractor: cv2.BackgroundSubtractorMOG2, frame: np.ndarray, params: VideoParams) -> list[Blob]:
    # Steady-state rate from the first frames on: MOG2's warm-up rate (1/frame number) would absorb
    # slow vehicles seen early in the clip into the background.
    raw = subtractor.apply(frame, learningRate=1.0 / params.history)
    mask = np.where(raw == MOG2_FOREGROUND, MASK_ON, 0).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (params.kernel_px, params.kernel_px))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    blobs = []
    for contour in contours:
        if cv2.contourArea(contour) < params.min_area_px:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        blobs.append(Blob((x + w / 2.0, y + h / 2.0), float(w * h)))
    return blobs


# Tracking

def associate(tracks: list[Track], blobs: list[Blob], max_px: float
              ) -> tuple[list[tuple[Track, Blob]], list[Track], list[Blob]]:
    """Greedy nearest-neighbour pairs within max_px; returns (pairs, unmatched tracks, unmatched blobs)."""
    candidates = sorted(
        (math.dist(t.centroid, b.centroid), ti, bi)
        for ti, t in enumerate(tracks) for bi, b in enumerate(blobs)
        if math.dist(t.centroid, b.centroid) <= max_px
    )
    used_t: set[int] = set()
    used_b: set[int] = set()
    pairs = []
    for _, ti, bi in candidates:
        if ti in used_t or bi in used_b:
            continue
        used_t.add(ti)
        used_b.add(bi)
        pairs.append((tracks[ti], blobs[bi]))
    lost = [t for i, t in enumerate(tracks) if i not in used_t]
    new = [b for i, b in enumerate(blobs) if i not in used_b]
    return pairs, lost, new


def _crossing_frame(track: Track, blob: Blob, frame: int, line: Segment) -> float | None:
    s = crossing_fraction(track.centroid, blob.centroid, line)
    return None if s is None else track.frame + s * (frame - track.frame)


def advance(track: Track, blob: Blob, frame: int, line_a: Segment, line_b: Segment) -> Track:
    """Move a track to its new detection, recording the first crossing of each line."""
    frame_a = track.frame_a if track.frame_a is not None else _crossing_frame(track, blob, frame, line_a)
    frame_b = track.frame_b if track.frame_b is not None else _crossing_frame(track, blob, frame, line_b)
    return replace(track, centroid=blob.centroid, frame=frame, missed=0,
                   area_px=max(track.area_px, blob.area_px), frame_a=frame_a, frame_b=frame_b)


@dataclass(frozen=True)
class TrackerState:
    live: tuple[Track, ...] = ()
    finished: tuple[Track, ...] = ()
    next_id: int = 1


def step(state: TrackerState, blobs: list[Blob], frame: int, lines: tuple[Segment, Segment],
         params: VideoParams) -> TrackerState:
    pairs, lost, new = associate(list(state.live), blobs, params.max_match_px)
    moved = [advance(t, b, frame, *lines) for t, b in pairs]
    aged = [replace(t, missed=t.missed + 1) for t in lost]
    kept = [t for t in aged if t.missed <= params.max_missed_frames]
    ended = [t for t in aged if t.missed > params.max_missed_frames]
    born = [Track(state.next_id + i, b.centroid, frame, 0, b.area_px) for i, b in enumerate(new)]
    return TrackerState(tuple(moved + kept + born), state.finished + tuple(ended), state.next_id + len(born))


# Output

def to_row(track: Track, entry: dict[str, Any]) -> dict[str, Any] | None:
    """A vehicles.csv row (vehicle_id filled in later), or None if it didn't cross both lines."""
    if track.frame_a is None or track.frame_b is None or track.frame_a == track.frame_b:
        return None
    fps, offset = float(entry["fps"]), float(entry.get("sync_offset_s") or 0.0)
    t_a, t_b = track.frame_a / fps + offset, track.frame_b / fps + offset
    speed = float(entry["distance_m"]) / abs(t_b - t_a) * calib.KMH_PER_MS
    return {"t_a": round(t_a, DECIMALS), "t_b": round(t_b, DECIMALS),
            "direction": 1 if track.frame_a < track.frame_b else -1,
            "speed_kmh": round(speed, DECIMALS), "bbox_area_px": round(track.area_px, DECIMALS),
            "frame_a": round(track.frame_a, DECIMALS), "frame_b": round(track.frame_b, DECIMALS)}


def rows_from_tracks(tracks: list[Track], entry: dict[str, Any]) -> list[dict[str, Any]]:
    rows = [r for r in (to_row(t, entry) for t in tracks) if r is not None]
    rows.sort(key=lambda r: min(r["t_a"], r["t_b"]))
    return [{"vehicle_id": i, **r} for i, r in enumerate(rows, start=1)]


# Video

def iter_frames(video_path: Path, expected_fps: float) -> Iterator[np.ndarray]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Cannot open video {video_path}")
    try:
        file_fps = cap.get(cv2.CAP_PROP_FPS)
        if file_fps and abs(file_fps - expected_fps) > FPS_MISMATCH:
            print(f"warning: {video_path.name} reports {file_fps:.3f} fps, calibration.json says {expected_fps}; "
                  "using calibration.json", file=sys.stderr)
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            yield frame
    finally:
        cap.release()


def measure(video_path: Path | str, entry: dict[str, Any], params: VideoParams) -> list[dict[str, Any]]:
    """Every vehicle that crossed both lines, as vehicles.csv rows sorted by first crossing."""
    calib.validate_entry(entry)
    lines = (_segment(entry, "line_a"), _segment(entry, "line_b"))
    subtractor = make_subtractor(params)
    state = TrackerState()
    for frame_no, frame in enumerate(iter_frames(Path(video_path), float(entry["fps"]))):
        state = step(state, detect_blobs(subtractor, frame, params), frame_no, lines, params)
    return rows_from_tracks(list(state.finished + state.live), entry)


def resolve_video(name: str, entry: dict[str, Any]) -> Path:
    path = Path(name)
    return path if path.exists() else calib.RAW / entry["file"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", help="video file, or its file name in calibration.json (looked up in raw/)")
    parser.add_argument("--calibration", default=str(calib.CALIBRATION_PATH))
    parser.add_argument("--out", default=None, help="default: road-video/out/<stem>_vehicles.csv")
    args = parser.parse_args(argv)

    entry = calib.find_entry(calib.load_entries(args.calibration), args.video)
    rows = measure(resolve_video(args.video, entry), entry, VideoParams.from_config(load_config()))
    out = calib.write_csv(rows, calib.VEHICLE_COLUMNS, args.out or calib.vehicles_path(entry))
    print(f"{len(rows)} vehicles crossed both lines -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(calib.run_cli(main))
