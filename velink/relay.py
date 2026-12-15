"""Vehicle-local warning and copy rules. Synthetic IDs only. See docs/TRD.md."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from math import isfinite
from uuid import UUID

from velink.privacy import HASH_HEX_CHARS
from velink.rules import CHAIN_LENGTH, is_over_limit, is_violation_speed


def vehicle_key(vehicle: str, secret: str) -> bytes:
    """Each vehicle holds only its own key. The authority holds the secret, so it can work out any key."""
    return hmac.new(secret.encode("utf-8"), vehicle.encode("utf-8"), hashlib.sha256).digest()


def _ref(key: bytes, event_id: str) -> str:
    return hmac.new(key, event_id.encode("utf-8"), hashlib.sha256).hexdigest()[:HASH_HEX_CHARS]


def authority_ref(vehicle: str, event_id: str, secret: str) -> str:
    """What subject_ref would be if this vehicle were the subject. Only the authority can compute it."""
    return _ref(vehicle_key(vehicle, secret), event_id)


@dataclass(frozen=True)
class Incident:
    """All copies have the original ID and evidence. No carrier ID or FASTag on the wire.

    event_id and subject_ref both depend on the subject's secret key, so a carrier can't find the
    vehicle by trying candidates. It can still read the times and speeds: they are not encrypted.
    """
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
        self._run_id = run_id
        self._key = vehicle_key(vehicle, config["relay"]["secret"])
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
        seed = hmac.new(self._key, f"{self._run_id}/speed/{float(t).hex()}".encode("utf-8"), hashlib.sha256)
        event_id = str(UUID(bytes=seed.digest()[:16]))
        incident = Incident(event_id, _ref(self._key, event_id), times, speeds)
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
