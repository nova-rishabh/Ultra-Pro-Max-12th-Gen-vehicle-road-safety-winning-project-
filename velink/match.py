"""Same-vehicle matching between neighbouring units. Algorithm: docs/TRD.md section 4 (velink/match.py)."""

from __future__ import annotations

from dataclasses import dataclass

from velink.messages import PassReport


@dataclass
class MatchResult:
    report: PassReport | None  # the matched upstream report, or None
    method: str  # "tag", "time", "ambiguous" or "none"


def match(new: PassReport, upstream: list[PassReport], gap_m: float, window_min_s: float,
          window_frac: float, ambiguity_s: float) -> MatchResult:
    """The caller removes a matched report from `upstream` (consumed, never matched twice)."""
    raise NotImplementedError("T05: Shaurya")
