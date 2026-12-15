"""Vehicle-local warning and copy rules (idea presentation pages 5 to 8). Synthetic IDs only. See docs/TRD.md."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from math import inf, isfinite
from uuid import UUID

from velink.privacy import HASH_HEX_CHARS
from velink.rules import CHAIN_LENGTH, is_over_limit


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
    """One instance per equipped vehicle for the duration of a simulation run.

    The device checks the car's speed against the stored limit once every check interval. A check
    above the limit is a warning; a check at or below it clears the count. The third warning in a
    row records an incident, unless the cooldown since the last incident is still running. Either
    way the run of warnings is finished: a new incident needs a return to the limit and three
    fresh warnings. The cooldown is the vehicle's own, so it follows the car across zones.
    """

    def __init__(self, run_id: str, vehicle: str, config: dict):
        self.vehicle = vehicle
        self._run_id = run_id
        self._key = vehicle_key(vehicle, config["relay"]["secret"])
        self._limit = config["rules"]["limit_kmh"]
        self._range = config["v2v"]["range_m"]
        relay = config["relay"]
        self._interval = relay["warning_interval_s"]
        self._cooldown = relay["cooldown_s"]
        self._cap = relay["max_carriers"]
        self._contact = relay["contact_s"]
        self._expiry = relay["expiry_s"]
        self._forwarding = relay["forwarding"]
        positive = (self._interval, self._cooldown, self._range, self._expiry)
        if not all(isfinite(x) and x > 0 for x in positive) or not (isfinite(self._contact) and self._contact >= 0):
            raise ValueError("Expected positive finite check interval, cooldown, range and expiry, and a contact time of 0 or more")
        if type(self._cap) is not int or self._cap < 1:
            raise ValueError("Expected a positive integer carrier limit")
        self._last_sample = -1.0
        self._next_check: float | None = None
        self._eligible_at = 0.0
        self._finished = False  # a full run of warnings waits for a return to the limit
        self._warnings: list[tuple[float, float]] = []
        self._tokens: dict[str, int] = {}  # copies this vehicle may still hand out, per incident
        self.own: dict[str, Incident] = {}
        self.carried: dict[str, Incident] = {}
        self.labels: dict[str, str] = {}  # "A-001" for each own incident; shown on this car only, never sent
        self.receipts: dict[str, str] = {}  # own incidents a roadside unit handled: event_id -> unit

    def sample(self, t: float, speed: float) -> tuple[int, Incident | None]:
        """Return the warning number (zero for no new warning) and any new incident.

        Readings between checks are ignored. A sequence finishing inside the cooldown is
        discarded, never delayed or charged later.
        """
        if not isfinite(t) or not isfinite(speed) or t < 0 or speed < 0 or t < self._last_sample:
            raise ValueError("Expected non-negative finite speed and monotone time")
        if t == self._last_sample or (self._next_check is not None and t < self._next_check - 1e-9):
            return 0, None
        self._last_sample = t
        self._next_check = t + self._interval
        if not is_over_limit(speed, self._limit):
            self._warnings.clear()
            self._finished = False
            return 0, None
        if self._finished:
            return 0, None

        self._warnings.append((t, speed))
        count = len(self._warnings)
        if count < CHAIN_LENGTH:
            return count, None
        self._finished = True
        if t < self._eligible_at:
            return count, None
        times, speeds = zip(*self._warnings)
        seed = hmac.new(self._key, f"{self._run_id}/speed/{float(t).hex()}".encode("utf-8"), hashlib.sha256)
        event_id = str(UUID(bytes=seed.digest()[:16]))
        incident = Incident(event_id, _ref(self._key, event_id), times, speeds)
        self.own[event_id] = incident
        self.labels[event_id] = f"{self.vehicle}-{len(self.labels) + 1:03d}"
        self._tokens[event_id] = self._cap
        self._eligible_at = t + self._cooldown
        return count, incident

    def receipt(self, event_id: str, unit: str) -> None:
        """A roadside unit handled this incident and sent its private receipt: no relay copies."""
        if event_id not in self.own:
            raise ValueError("A receipt is only for the vehicle's own incident")
        self.receipts[event_id] = unit
        self._tokens[event_id] = 0

    def share(self, peer: Onboard, distance_m: float, t: float, contact_s: float = inf) -> list[Incident]:
        """Hand copies to `peer` after an unbroken contact of at least `contact_s` seconds.

        Each incident starts with `max_carriers` copies to hand out. A copy given away takes one;
        with forwarding on, the receiver also gets half of what the giver has left (binary spray),
        so copies can travel more than one hop and never exceed `max_carriers` vehicles in all.
        Expired copies are not passed on.
        """
        if self.vehicle == peer.vehicle or not 0 <= distance_m <= self._range or contact_s < self._contact - 1e-9:
            return []
        sent = []
        for key, incident in (*self.own.items(), *self.carried.items()):
            tokens = self._tokens.get(key, 0)
            if tokens <= 0 or key in peer.own or key in peer.carried or self.expired(incident, t):
                continue
            give = tokens // 2 if self._forwarding else 0
            peer.carried[key] = incident
            peer._tokens[key] = give
            self._tokens[key] = tokens - 1 - give
            sent.append(incident)
        return sent

    def cooldown_left(self, t: float) -> float:
        """Seconds until this vehicle may have another incident."""
        return max(0.0, self._eligible_at - t)

    def expired(self, incident: Incident, t: float) -> bool:
        return t - incident.created > self._expiry
