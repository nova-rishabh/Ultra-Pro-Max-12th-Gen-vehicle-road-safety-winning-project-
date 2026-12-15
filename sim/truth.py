"""Ground truth: true speeds, labels, blind-zone times, encounters, false fines (TRD section 5). T12.

Nothing here is visible to velink. It is what the simulation scores the units against.
"""

from __future__ import annotations

import bisect
import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

from sim.sensors import VehicleState

TRUTH_COLUMNS = ["vehicle_id", "vclass", "has_tag", "v2v", "complier", "unit_id",
                 "t_cross", "true_speed_kmh", "direction", "t_exit"]
ENCOUNTER_COLUMNS = ["vid_a", "vid_b", "t_overlap_start", "t_overlap_end",
                     "warned_units_a", "warned_units_b", "late_units_a", "late_units_b",
                     "dist_a_m", "dist_b_m", "dist_enter_a_m", "dist_enter_b_m"]


@dataclass(frozen=True)
class Labels:
    vclass: str
    has_tag: bool
    v2v: bool
    complier: bool
    direction: int


@dataclass
class Truth:
    labels: dict[str, Labels] = field(default_factory=dict)
    crossings: list[dict] = field(default_factory=list)
    warned: dict[tuple[str, str], float] = field(default_factory=dict)  # (unit, vid) -> t
    _prev_pos: dict[str, float] = field(default_factory=dict)

    def add_vehicle(self, vid: str, labels: Labels) -> None:
        self.labels[vid] = labels

    def crossed(self, v: VehicleState, line_m: float) -> bool:
        """True on the step a vehicle first passes `line_m` in its direction of travel."""
        prev = self._prev_pos.get(v.vid)
        if prev is None:
            return False
        return (prev - line_m) * v.direction < 0 <= (v.pos_m - line_m) * v.direction

    def end_step(self, vehicles: list[VehicleState]) -> None:
        for v in vehicles:
            self._prev_pos[v.vid] = v.pos_m

    def record_crossing(self, vid: str, unit_id: str, t: float, speed_kmh: float,
                        t_exit: float | None = None) -> None:
        lab = self.labels[vid]
        self.crossings.append({"vehicle_id": vid, "vclass": lab.vclass, "has_tag": lab.has_tag,
                               "v2v": lab.v2v, "complier": lab.complier, "unit_id": unit_id,
                               "t_cross": round(t, 2), "true_speed_kmh": round(speed_kmh, 3),
                               "direction": lab.direction, "t_exit": t_exit})

    def write_csv(self, path: Path) -> None:
        _write_rows(path, TRUTH_COLUMNS, self.crossings)


@dataclass
class CurveTruth:
    """Blind-zone entry and exit per vehicle, positions near the curve, and sign timelines."""
    blind_start_m: float
    blind_end_m: float
    step_s: float
    inside: dict[str, list] = field(default_factory=dict)  # vid -> [enter, exit or None, speed at entry]
    positions: dict[str, dict[int, float]] = field(default_factory=dict)
    lit_steps: dict[str, list[int]] = field(default_factory=dict)  # unit -> sorted lit steps
    detected_at: dict[str, float] = field(default_factory=dict)   # vid -> first detection time

    def observe(self, step: int, t: float, vehicles: list[VehicleState]) -> None:
        for v in vehicles:
            self.positions.setdefault(v.vid, {})[step] = v.pos_m
            in_zone = self.blind_start_m <= v.pos_m <= self.blind_end_m
            span = self.inside.get(v.vid)
            if in_zone and span is None:
                self.inside[v.vid] = [t, None, v.speed_kmh]
            elif not in_zone and span is not None and span[1] is None:
                span[1] = t

    def sign_lit(self, unit_id: str, step: int) -> None:
        self.lit_steps.setdefault(unit_id, []).append(step)

    def was_lit(self, unit_id: str, step: int) -> bool:
        steps = self.lit_steps.get(unit_id, [])
        i = bisect.bisect_left(steps, step)
        return i < len(steps) and steps[i] == step

    def encounters(self, labels: dict[str, Labels], sign_for_direction: dict[int, str],
                   reaction_s: float) -> list[dict]:
        """Every pair of opposing vehicles whose times in the blind zone overlap."""
        spans = {vid: s for vid, s in self.inside.items() if s[1] is not None}
        east = sorted((s[0], s[1], vid) for vid, s in spans.items() if labels[vid].direction == 1)
        west = [(s[0], s[1], vid) for vid, s in spans.items() if labels[vid].direction == -1]
        rows = []
        for w_in, w_out, wv in west:
            for e_in, e_out, ev in east:
                if e_in > w_out:
                    break
                if e_out < w_in:
                    continue
                rows.append(self._score(ev, wv, max(e_in, w_in), min(e_out, w_out),
                                        sign_for_direction, reaction_s))
        rows.sort(key=lambda r: r["t_overlap_start"])
        return rows

    def _score(self, a: str, b: str, start: float, end: float,
               sign_for_direction: dict[int, str], reaction_s: float) -> dict:
        return {"vid_a": a, "vid_b": b, "t_overlap_start": round(start, 2),
                "t_overlap_end": round(end, 2),
                "warned_units_a": self._warned(a, b, sign_for_direction[1], reaction_s),
                "warned_units_b": self._warned(b, a, sign_for_direction[-1], reaction_s),
                "late_units_a": self._late(a, b, sign_for_direction[1], reaction_s),
                "late_units_b": self._late(b, a, sign_for_direction[-1], reaction_s),
                "dist_a_m": self._distance_at_check(a, b, reaction_s),
                "dist_b_m": self._distance_at_check(b, a, reaction_s),
                "dist_enter_a_m": self._distance_at(a, b, self._enter_step(a)),
                "dist_enter_b_m": self._distance_at(b, a, self._enter_step(b))}

    def _enter_step(self, vid: str) -> int:
        enter = self.inside[vid][0]
        assert enter is not None
        return round(enter / self.step_s)

    def _check_step(self, vid: str, reaction_s: float) -> int:
        enter = self.inside[vid][0]
        assert enter is not None
        return round((enter - reaction_s) / self.step_s)

    def _warned(self, vid: str, other: str, sign_unit: str, reaction_s: float) -> bool:
        """Its sign is lit `reaction_s` before it enters, and the opposing vehicle was detected by then."""
        step = self._check_step(vid, reaction_s)
        det = self.detected_at.get(other)
        return det is not None and det <= step * self.step_s + 1e-9 and self.was_lit(sign_unit, step)

    def _late(self, vid: str, other: str, sign_unit: str, reaction_s: float) -> bool:
        """Not in time, but its sign lit for the opposing vehicle before it entered the blind zone."""
        det = self.detected_at.get(other)
        if det is None or self._warned(vid, other, sign_unit, reaction_s):
            return False
        first = max(self._check_step(vid, reaction_s) + 1, math.ceil(det / self.step_s - 1e-9))
        steps = self.lit_steps.get(sign_unit, [])
        i = bisect.bisect_left(steps, first)
        return i < len(steps) and steps[i] <= self._enter_step(vid)

    def _distance_at_check(self, vid: str, other: str, reaction_s: float) -> float:
        return self._distance_at(vid, other, self._check_step(vid, reaction_s))

    def _distance_at(self, vid: str, other: str, step: int) -> float:
        a = self.positions.get(vid, {}).get(step)
        b = self.positions.get(other, {}).get(step)
        if a is None or b is None:
            return math.inf
        return round(abs(a - b), 2)


def write_encounters(path: Path, rows: list[dict]) -> None:
    _write_rows(path, ENCOUNTER_COLUMNS, rows)


def _write_rows(path: Path, columns: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)
