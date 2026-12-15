"""Radar and FASTag reader models (TRD section 5, Sensors). T12.

The simulation turns true vehicle states into the noisy, incomplete readings a real unit gets.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from numpy.random import Generator

from velink.messages import RadarReading, TagRead
from velink.privacy import hash_tag


@dataclass(frozen=True)
class VehicleState:
    """One vehicle at one step, in road coordinates (metres along the road's reference direction)."""
    vid: str
    pos_m: float
    speed_kmh: float
    direction: int


@dataclass
class Radar:
    """Sees vehicles within `range_m` on the approach it watches.

    `approach` is the side it looks at: +1 watches positions below the unit (traffic coming in the
    +1 direction), -1 watches positions above it. A vehicle is detected for its whole pass or
    missed for its whole pass. Reported speed = true speed + N(0, speed_sd_kmh).
    """
    unit_id: str
    position_m: float
    approach: int
    range_m: float
    p_detect: float
    speed_sd_kmh: float
    period_steps: int
    rng: Generator
    _detected: dict[str, bool] = field(default_factory=dict)
    _tracks: dict[str, int] = field(default_factory=dict)
    track_to_vid: dict[int, str] = field(default_factory=dict)

    def distance(self, v: VehicleState) -> float | None:
        d = (self.position_m - v.pos_m) * self.approach
        return d if 0.0 <= d <= self.range_m else None

    def readings(self, step: int, t: float, vehicles: list[VehicleState]) -> list[RadarReading]:
        if step % self.period_steps:
            return []
        out = []
        for v in vehicles:
            d = self.distance(v)
            if d is None:
                continue
            if v.vid not in self._detected:
                self._detected[v.vid] = bool(self.rng.random() < self.p_detect)
            if not self._detected[v.vid]:
                continue
            track = self._tracks.setdefault(v.vid, len(self._tracks) + 1)
            self.track_to_vid[track] = v.vid
            speed = max(0.0, v.speed_kmh + float(self.rng.normal(0.0, self.speed_sd_kmh)))
            out.append(RadarReading(self.unit_id, t, track, speed, v.direction, d))
        return out


@dataclass
class TagReader:
    """Reads a tagged vehicle at the measurement line with probability `read_p`."""
    unit_id: str
    read_p: float
    salt: str
    rng: Generator

    def read(self, t: float, epc: str | None) -> TagRead | None:
        if epc is None or self.rng.random() >= self.read_p:
            return None
        return TagRead(self.unit_id, t, hash_tag(epc, self.salt))


def fake_epc(vid: str) -> str:
    """A made-up EPC per simulated vehicle; never a real tag number."""
    return f"SIM-EPC-{vid}"
