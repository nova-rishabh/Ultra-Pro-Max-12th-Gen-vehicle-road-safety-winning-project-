"""Driver response to signs, Flow 2 only (TRD section 5, Drivers). T17.

A complier who passes a lit sign showing their speed slows to limit * U(0.9, 1.0) over
`slow_down_s` and keeps that maximum to the end of the stretch. Non-compliers don't change.
The share of compliers is an input we sweep, never a result: this model exists only to test
whether the units measure compliance correctly.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from numpy.random import Generator


@dataclass(frozen=True)
class SlowDown:
    vid: str
    target_kmh: float
    duration_s: float


@dataclass
class DriverModel:
    limit_kmh: float
    slow_down_s: float
    rng: Generator
    target_low: float   # config drivers.slow_target_low (TRD: limit x U(0.9, 1.0))
    target_high: float  # config drivers.slow_target_high
    _slowed: set[str] = field(default_factory=set)

    def on_warned(self, vid: str, is_complier: bool) -> SlowDown | None:
        """Called when `vid` passes a sign lit for it. Returns the speed command, if any."""
        if not is_complier or vid in self._slowed:
            return None
        self._slowed.add(vid)
        target = self.limit_kmh * float(self.rng.uniform(self.target_low, self.target_high))
        return SlowDown(vid, target, self.slow_down_s)
