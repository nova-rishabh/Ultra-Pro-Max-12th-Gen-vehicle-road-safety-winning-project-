"""The roadside unit. Behaviour by role: docs/TRD.md section 4 (velink/unit.py)."""

from __future__ import annotations

from typing import Any

from velink.messages import Envelope, Out, RadarReading, SignState, TagRead


class RoadsideUnit:
    def __init__(self, unit_id: str, role: str, position_m: float, config: dict[str, Any],
                 upstream: str | None, downstream: str | None, partner: str | None,
                 is_gateway: bool, allowed_direction: int | None) -> None:
        """role: "curve" or "stretch"."""
        raise NotImplementedError("T10: Shaurya")

    def on_radar(self, r: RadarReading) -> list[Out]:
        raise NotImplementedError("T10: Shaurya")

    def on_tag(self, r: TagRead) -> list[Out]:
        raise NotImplementedError("T10: Shaurya")

    def on_message(self, env: Envelope, t: float) -> list[Out]:
        raise NotImplementedError("T10: Shaurya")

    def tick(self, t: float) -> list[Out]:
        """Called every sim step: expire signs, purge tag hashes."""
        raise NotImplementedError("T10: Shaurya")

    def sign(self, t: float) -> SignState | None:
        raise NotImplementedError("T10: Shaurya")
