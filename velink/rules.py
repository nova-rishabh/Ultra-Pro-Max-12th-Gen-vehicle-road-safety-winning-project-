"""Speeding, violation and wrong-way rules. Design: docs/TRD.md section 4 (velink/rules.py)."""

from __future__ import annotations

from velink.messages import PassReport


def is_over_limit(speed_kmh: float, limit_kmh: float) -> bool:
    """speed > limit. Lights the sign."""
    raise NotImplementedError("T04: Shaurya")


def is_violation_speed(speed_kmh: float, limit_kmh: float, tolerance: float) -> bool:
    """speed > limit * (1 + tolerance)."""
    raise NotImplementedError("T04: Shaurya")


def is_violation(chain: list[PassReport], limit_kmh: float, tolerance: float, unit_order: list[str]) -> bool:
    """True only if the last three reports are at consecutive units (in unit_order), share one
    non-None tag_hash, and all three speeds are violation speeds."""
    raise NotImplementedError("T04: Shaurya")


def is_wrong_way(direction: int, allowed_direction: int, speed_kmh: float, min_speed_kmh: float) -> bool:
    raise NotImplementedError("T04: Shaurya")
