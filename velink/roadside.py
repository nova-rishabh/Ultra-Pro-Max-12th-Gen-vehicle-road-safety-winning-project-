"""Roadside coverage (idea presentation page 7). Design: docs/TRD.md section 12."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RoadsideZone:
    """The stretch a roadside unit covers with its radar and its local vehicle radio.

    Inside it the unit, not the car's own device, sends the speed warnings. It keeps any case it
    records and sends the receipt to that vehicle only. Units next to each other exchange the zone
    limit; neither sends a vehicle's case to a passing vehicle.
    """
    unit: str
    from_m: float
    to_m: float

    def __post_init__(self) -> None:
        if not self.from_m < self.to_m:
            raise ValueError("A roadside zone must start before it ends")

    def covers(self, pos_m: float) -> bool:
        return self.from_m <= pos_m < self.to_m
