"""Same-vehicle matching between neighbouring units. Algorithm: docs/TRD.md section 4 (velink/match.py)."""

from __future__ import annotations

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
          window_frac: float, ambiguity_s: float) -> MatchResult:
    """The caller removes a matched report from `upstream` (consumed, never matched twice)."""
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
        miss = abs(new.t - (u.t + travel))
        if miss <= window:
            candidates.append((miss, u))

    if not candidates:
        return MatchResult(None, "none")
    candidates.sort(key=lambda c: c[0])
    if len(candidates) == 1 or candidates[1][0] - candidates[0][0] > ambiguity_s:
        return MatchResult(candidates[0][1], "time")
    return MatchResult(None, "ambiguous")
