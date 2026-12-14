"""Vehicle-local warning and copy rules. Synthetic IDs only. See docs/TRD.md."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from uuid import NAMESPACE_URL, uuid5

from velink.privacy import hash_tag
from velink.rules import CHAIN_LENGTH, is_over_limit, is_violation_speed


@dataclass(frozen=True)
class Incident:
    """All copies have the original ID and evidence. No carrier ID or FASTag on the wire."""
    event_id: str
    subject_ref: str
    times: tuple[float, ...]
    speeds: tuple[float, ...]

    @property
    def created(self) -> float:
        return self.times[-1]


class Onboard:
    """One instance per equipped vehicle for the duration of a simulation run."""

    def __init__(self, run_id: str, vehicle: str, config: dict):
        self.vehicle = vehicle
        self._namespace = uuid5(NAMESPACE_URL, f"velink/{run_id}/{vehicle}")
        self._limit = config["rules"]["limit_kmh"]
        self._tolerance = config["rules"]["tolerance"]
        self._range = config["v2v"]["range_m"]
        relay = config["relay"]
        self._interval = relay["warning_interval_s"]
        self._cooldown = relay["cooldown_s"]
        self._cap = relay["max_carriers"]
        if not all(isfinite(x) and x > 0 for x in (self._interval, self._cooldown, self._range)):
            raise ValueError("Expected positive finite warning interval, cooldown and range")
        if type(self._cap) is not int or self._cap < 1:
            raise ValueError("Expected a positive integer carrier limit")
        self._last_sample = -1.0
        self._eligible_at = 0.0
        self._warnings: list[tuple[float, float]] = []
        self._sent: dict[str, set[str]] = {}
        self.own: dict[str, Incident] = {}
        self.carried: dict[str, Incident] = {}

    def sample(self, t: float, speed: float) -> tuple[int, Incident | None]:
        """Return the warning number (zero for no new warning) and any new incident.

        A complete sequence latches until speed returns to the limit. A sequence
        finishing inside cooldown is discarded, never delayed or charged later.
        """
        if not isfinite(t) or not isfinite(speed) or t < 0 or speed < 0 or t < self._last_sample:
            raise ValueError("Expected non-negative finite speed and monotone time")
        if t == self._last_sample:
            return 0, None
        self._last_sample = t
        if not is_over_limit(speed, self._limit):
            self._warnings.clear()
            return 0, None
        if len(self._warnings) == CHAIN_LENGTH:
            return 0, None
        if not is_violation_speed(speed, self._limit, self._tolerance):
            self._warnings.clear()
            return 0, None
        if self._warnings and t < self._warnings[-1][0] + self._interval:
            return 0, None

        self._warnings.append((t, speed))
        count = len(self._warnings)
        if count < CHAIN_LENGTH or t < self._eligible_at:
            return count, None
        times, speeds = zip(*self._warnings)
        event_id = str(uuid5(self._namespace, f"speed/{float(t).hex()}"))
        incident = Incident(event_id, hash_tag(self.vehicle, event_id), times, speeds)
        self.own[event_id] = incident
        self._sent[event_id] = set()
        self._eligible_at = t + self._cooldown
        return count, incident

    def share(self, peer: Onboard, distance_m: float) -> list[Incident]:
        """One hop, one copy per distinct peer. A carrier cannot re-broadcast a copy."""
        if self.vehicle == peer.vehicle or not 0 <= distance_m <= self._range:
            return []
        sent = []
        for key, incident in self.own.items():
            recipients = self._sent[key]
            if len(recipients) >= self._cap or peer.vehicle in recipients:
                continue
            peer.carried[key] = incident
            recipients.add(peer.vehicle)
            sent.append(incident)
        return sent
