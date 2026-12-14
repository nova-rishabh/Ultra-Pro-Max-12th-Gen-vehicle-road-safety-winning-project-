"""Shared helpers for the road-video tools: paths, calibration.json entries, vehicles CSVs.
docs/TRD.md section 7. No OpenCV here, so check.py and match_real.py stay light."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = HERE / "raw"
OUT = HERE / "out"
RESULTS = ROOT / "results"
CALIBRATION_PATH = HERE / "calibration.json"

KMH_PER_MS = 3.6
VEHICLE_COLUMNS = ["vehicle_id", "t_a", "t_b", "direction", "speed_kmh", "bbox_area_px", "frame_a", "frame_b"]
_FLOAT_COLUMNS = ["t_a", "t_b", "speed_kmh", "bbox_area_px", "frame_a", "frame_b"]
_INT_COLUMNS = ["vehicle_id", "direction"]


def load_entries(path: Path | str = CALIBRATION_PATH) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return list(json.load(f)["videos"])


def find_entry(entries: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """The entry whose `file` matches `name` (a path or a bare file name)."""
    wanted = Path(name).name
    for entry in entries:
        if Path(entry["file"]).name == wanted:
            return entry
    known = ", ".join(e["file"] for e in entries)
    raise KeyError(f"No calibration.json entry for {wanted!r}. Known: {known}")


def find_camera(entries: list[dict[str, Any]], camera: str) -> dict[str, Any]:
    """The first entry for camera "A" or "B"."""
    for entry in entries:
        if entry.get("camera") == camera:
            return entry
    raise KeyError(f"No calibration.json entry with camera {camera!r}")


def _segment_ok(segment: Any) -> bool:
    try:
        (x0, y0), (x1, y1) = segment
    except (TypeError, ValueError):
        return False
    return (x0, y0) != (x1, y1)


def validate_entry(entry: dict[str, Any]) -> None:
    """Fail fast on an entry that was never filled in (the EXAMPLE rows have zeros)."""
    name = entry.get("file", "?")
    if not float(entry.get("fps") or 0) > 0:
        raise ValueError(f"{name}: fps must be > 0 in calibration.json")
    if not float(entry.get("distance_m") or 0) > 0:
        raise ValueError(f"{name}: distance_m must be > 0 in calibration.json")
    for key in ("line_a", "line_b"):
        if not _segment_ok(entry.get(key)):
            raise ValueError(f"{name}: {key} must be two different pixel points [[x0, y0], [x1, y1]]")


def vehicles_path(entry: dict[str, Any]) -> Path:
    """Default output of speed_from_video.py for this entry."""
    return OUT / f"{Path(entry['file']).stem}_vehicles.csv"


def read_rows(path: Path | str) -> list[dict[str, str]]:
    """CSV rows with surrounding spaces stripped; blank lines skipped."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(f)]
    return [row for row in rows if any(row.values())]


def load_vehicles(path: Path | str) -> list[dict[str, Any]]:
    """A vehicles CSV written by speed_from_video.py, with numbers parsed."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run road-video/speed_from_video.py on the video first")
    vehicles = []
    for row in read_rows(path):
        parsed: dict[str, Any] = dict(row)
        parsed.update({k: float(row[k]) for k in _FLOAT_COLUMNS})
        parsed.update({k: int(row[k]) for k in _INT_COLUMNS})
        vehicles.append(parsed)
    return vehicles


def write_csv(rows: list[dict[str, Any]], columns: list[str], path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def run_cli(main: Callable[[], int]) -> int:
    """Run a tool's main(); report bad input (calibration, missing files) as one line, exit code 1."""
    try:
        return main()
    except (KeyError, ValueError, FileNotFoundError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
