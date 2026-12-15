"""Speeding, violation and wrong-way rules. Design: docs/TRD.md section 4 (velink/rules.py)."""

from __future__ import annotations

from velink.messages import PassReport

CHAIN_LENGTH = 3  # design: three units in a row (docs/PLAN.md section 6)


def is_over_limit(speed_kmh: float, limit_kmh: float) -> bool:
    """speed > limit. Lights the sign."""
    return speed_kmh > limit_kmh


def is_violation_speed(speed_kmh: float, limit_kmh: float, tolerance: float) -> bool:
    """speed > limit * (1 + tolerance)."""
    return speed_kmh > limit_kmh * (1.0 + tolerance)


def is_violation(chain: list[PassReport], limit_kmh: float, tolerance: float, unit_order: list[str]) -> bool:
    """True only if the last three reports are at consecutive units (in unit_order), in time order,
    share one non-None tag_hash, and all three speeds are violation speeds."""
    if len(chain) < CHAIN_LENGTH:
        return False
    last = chain[-CHAIN_LENGTH:]
    if any(r.src not in unit_order for r in last):
        return False
    positions = [unit_order.index(r.src) for r in last]
    if any(b - a != 1 for a, b in zip(positions, positions[1:])):
        return False
    if any(b.t < a.t for a, b in zip(last, last[1:])):
        return False
    tag = last[0].tag_hash
    if tag is None or any(r.tag_hash != tag for r in last):
        return False
    return all(is_violation_speed(r.speed_kmh, limit_kmh, tolerance) for r in last)


def is_wrong_way(direction: int, allowed_direction: int, speed_kmh: float, min_speed_kmh: float) -> bool:
    """Moving against the allowed direction, fast enough not to be noise or a stopped vehicle."""
    return direction != allowed_direction and speed_kmh >= min_speed_kmh
