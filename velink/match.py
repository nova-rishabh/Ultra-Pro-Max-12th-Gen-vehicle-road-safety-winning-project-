"""Same-vehicle matching between neighbouring units (docs/TRD.md section 4), and the recheck at the
crossing by sign-on and sign-off windows (FINAL_PLAN M3, TRD section 14)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from velink.messages import PassReport

KMH_PER_MS = 3.6


@dataclass
class MatchResult:
    report: PassReport | None  # the matched upstream report, or None
    method: str  # "tag", "time", "ambiguous" or "none"


def _travel_time_s(gap_m: float, speed_kmh: float) -> float | None:
    if speed_kmh <= 0:
        return None
    return gap_m / (speed_kmh / KMH_PER_MS)


def match(new: PassReport, upstream: list[PassReport], gap_m: float, window_min_s: float,
          window_frac: float, ambiguity_s: float, warned_floor_kmh: float | None = None) -> MatchResult:
    """The caller removes a matched report from `upstream` (consumed, never matched twice).

    A warned vehicle may slow down after its reading, so with `warned_floor_kmh` set its expected
    arrival is a range: from its measured speed down to that floor. Inside the range the miss is zero,
    so a slowed driver and the vehicle behind tie and the result is "ambiguous", not a wrong match."""
    same_dir = [u for u in upstream if u.direction == new.direction
                and (u.tag_hash is None or new.tag_hash is None or u.tag_hash == new.tag_hash)]  # else another vehicle
    if new.tag_hash is not None:
        for u in same_dir:
            if u.tag_hash == new.tag_hash:
                return MatchResult(u, "tag")

    candidates: list[tuple[float, PassReport]] = []
    for u in same_dir:
        travel = _travel_time_s(gap_m, u.speed_kmh)
        if travel is None:
            continue
        window = max(window_min_s, window_frac * travel)
        earliest = latest = u.t + travel
        if u.warned and warned_floor_kmh is not None and u.speed_kmh > warned_floor_kmh:
            latest = u.t + gap_m / (warned_floor_kmh / KMH_PER_MS)
        miss = max(earliest - new.t, new.t - latest, 0.0)
        if miss <= window:
            candidates.append((miss, u))

    if not candidates:
        return MatchResult(None, "none")
    candidates.sort(key=lambda c: c[0])
    if len(candidates) == 1 or candidates[1][0] - candidates[0][0] > ambiguity_s:
        return MatchResult(candidates[0][1], "time")
    return MatchResult(None, "ambiguous")


# ---------------------------------------------------------------------- recheck by windows

P85 = 0.85  # the 85th-percentile speed, the usual traffic-engineering summary


@dataclass(frozen=True)
class Window:
    start: float
    end: float
    sign_on: bool


def sign_windows(total_s: float, window_s: float, first_on: bool) -> list[Window]:
    """Alternating sign-on and sign-off windows from 0 to `total_s`; the last may be shorter."""
    out, start, on = [], 0.0, first_on
    while start < total_s:
        end = min(start + window_s, total_s)
        out.append(Window(start, end, on))
        start, on = end, not on
    return out


def window_of(t: float, windows: list[Window], guard_s: float) -> Window | None:
    """The window a crossing reading at `t` counts in. None within `guard_s` after a switch, while
    vehicles that passed the sign under the old state may still be arriving, and outside the run."""
    for w in windows:
        if w.start <= t < w.end:
            return w if t >= w.start + guard_s else None
    return None


def crossing_stats(speeds_kmh: list[float], limit_kmh: float, eligible: int) -> dict[str, float]:
    """Speed statistics at the crossing. share_over = readings above the limit / valid readings;
    `eligible` counts every vehicle that crossed, so missing readings are reported beside it."""
    valid = len(speeds_kmh)
    over = sum(v > limit_kmh for v in speeds_kmh)
    ordered = sorted(speeds_kmh)
    return {"eligible": eligible, "valid": valid, "missing": eligible - valid,
            "valid_share": valid / eligible if eligible else math.nan,
            "over": over, "share_over": over / valid if valid else math.nan,
            "mean_kmh": sum(ordered) / valid if valid else math.nan,
            "p85_kmh": _quantile(ordered, P85)}


def _quantile(ordered: list[float], q: float) -> float:
    """Linear interpolation between order statistics (as numpy's default)."""
    if not ordered:
        return math.nan
    pos = q * (len(ordered) - 1)
    low = math.floor(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)
