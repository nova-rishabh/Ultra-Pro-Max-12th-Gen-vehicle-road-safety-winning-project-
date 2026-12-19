"""Slower vehicle ahead in fog (idea presentation page 2, a proposed extension).

Each equipped car broadcasts its position, speed and direction of travel with a timestamp, like
the U.S. DOT Basic Safety Message. The receiver checks that a message is recent and that the
other vehicle is ahead on the same road, then compares the gap and closing speed. The alert
sounds at once: no three warnings and no record.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import inf, isfinite

SLOWER_VEHICLE_AHEAD = "Slower vehicle ahead."


@dataclass(frozen=True)
class Beacon:
    """One broadcast: who, when (s), which road, position along it (m), speed (km/h), direction (+1/-1)."""
    vid: str
    t: float
    road: str
    pos_m: float
    speed_kmh: float
    direction: int


@dataclass(frozen=True)
class FollowCheck:
    """`status` is `warn`, `watch` (ahead but not closing soon), `not_relevant` (other road, other
    direction, or behind) or `no_info`. A missing or stale message gives `no_info`, never an all-clear."""
    status: str
    gap_m: float = inf
    closing_ms: float = 0.0
    time_to_close_s: float = inf

    @property
    def alert(self) -> str | None:
        return SLOWER_VEHICLE_AHEAD if self.status == "warn" else None


def follow_check(me: Beacon, other: Beacon | None, now: float, max_age_s: float, warn_within_s: float) -> FollowCheck:
    """The receiver's risk check. Both positions are carried forward to `now` at their sent speeds."""
    if not (isfinite(max_age_s) and max_age_s > 0 and isfinite(warn_within_s) and warn_within_s > 0):
        raise ValueError("Expected a positive message age limit and warning time")
    if other is None or now - other.t > max_age_s or other.t > now:
        return FollowCheck("no_info")
    if other.road != me.road or other.direction != me.direction:
        return FollowCheck("not_relevant")
    other_pos = other.pos_m + other.direction * other.speed_kmh / 3.6 * (now - other.t)
    my_pos = me.pos_m + me.direction * me.speed_kmh / 3.6 * (now - me.t)
    gap = me.direction * (other_pos - my_pos)
    if gap <= 0:
        return FollowCheck("not_relevant")
    closing = (me.speed_kmh - other.speed_kmh) / 3.6
    if closing <= 0:
        return FollowCheck("watch", gap, closing)
    to_close = gap / closing
    return FollowCheck("warn" if to_close <= warn_within_s else "watch", gap, closing, to_close)
