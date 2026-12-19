"""Message types exchanged by roadside units and retrofit boxes. Design: docs/TRD.md sections 3 and 13.

Times are seconds since run start, speeds km/h, positions metres along the road,
direction +1 or -1 along the road's reference direction.
PAYLOAD_BYTES is our designed compact binary size, used only for LoRa airtime.
"""

from __future__ import annotations

import heapq
import itertools
import math
import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import ClassVar, Union


# Inputs from sensors (never sent by radio)

@dataclass(frozen=True)
class RadarReading:
    unit_id: str
    t: float
    track_id: int
    speed_kmh: float
    direction: int
    distance_m: float


@dataclass(frozen=True)
class TagRead:
    unit_id: str
    t: float
    tag_hash: str


# Outputs that stay on the unit (never sent by radio)

@dataclass(frozen=True)
class SignState:
    unit_id: str
    t: float
    text: str
    until_t: float
    cause: str


@dataclass(frozen=True)
class AuthorityRecord:
    """Written by the gateway for the authority (mock e-challan request)."""
    kind: str  # "violation" or "wrong_way"
    record: Union["Violation", "WrongWay"]
    t_received: float


# Radio messages

@dataclass(frozen=True)
class Detection:
    PAYLOAD_BYTES: ClassVar[int] = 12
    src: str
    t: float
    speed_kmh: float
    eta_s: float
    direction: int


@dataclass(frozen=True)
class PassReport:
    PAYLOAD_BYTES: ClassVar[int] = 20
    src: str
    t: float
    speed_kmh: float
    direction: int
    tag_hash: str | None
    over_limit: bool
    warned: bool


@dataclass(frozen=True)
class Violation:
    PAYLOAD_BYTES: ClassVar[int] = 48
    record_id: str
    tag_hash: str
    units: tuple[str, str, str]
    times: tuple[float, float, float]
    speeds: tuple[float, float, float]
    photo: bool


@dataclass(frozen=True)
class WrongWay:
    PAYLOAD_BYTES: ClassVar[int] = 24
    record_id: str
    unit_id: str
    t: float
    speed_kmh: float
    tag_hash: str | None


@dataclass(frozen=True)
class Ack:
    PAYLOAD_BYTES: ClassVar[int] = 6
    msg_id: str
    src: str


Payload = Union[Detection, PassReport, Violation, WrongWay, Ack]


@dataclass(frozen=True)
class Envelope:
    HEADER_BYTES: ClassVar[int] = 8
    msg_id: str
    src: str
    dst: str
    hops: int
    payload: Payload

    def size_bytes(self) -> int:
        return self.HEADER_BYTES + self.payload.PAYLOAD_BYTES


Out = Union[Envelope, SignState, AuthorityRecord]


# Hazard alerts with priorities (FINAL_PLAN M1). Sent over ESP-NOW between retrofit boxes and over
# LoRa between sign units. Byte layout: docs/TRD.md section 13.

ESPNOW_MAX_PAYLOAD = 250  # bytes per ESP-NOW frame (Espressif, ESP-NOW v1; docs/SOURCES.md)
ALERT_MAX_PAYLOAD = 32    # design: keeps every alert one short frame
_HEADER = struct.Struct("<BIHIHB")  # type|priority, sender, seq, created ms, lifetime ds, payload length
MS_PER_S = 1000
DS_PER_S = 10


class Priority(IntEnum):
    """Lower value goes first."""
    HIGHEST = 0  # oncoming vehicle at a blind bend
    HIGH = 1     # slower vehicle ahead in fog, or a hazard ahead
    MEDIUM = 2   # speed advisory from a sign unit
    LOW = 3      # statistics and logs


class AlertType(IntEnum):
    ONCOMING_AT_BEND = 1
    SLOW_VEHICLE_IN_FOG = 2
    HAZARD_AHEAD = 3
    SPEED_ADVISORY = 4
    STATISTICS = 5


PRIORITY_OF = {
    AlertType.ONCOMING_AT_BEND: Priority.HIGHEST,
    AlertType.SLOW_VEHICLE_IN_FOG: Priority.HIGH,
    AlertType.HAZARD_AHEAD: Priority.HIGH,
    AlertType.SPEED_ADVISORY: Priority.MEDIUM,
    AlertType.STATISTICS: Priority.LOW,
}


@dataclass(frozen=True)
class Alert:
    """`sender_id` is random per trip, never a plate. Times are seconds on a shared clock (GNSS time)."""
    type: AlertType
    sender_id: int
    seq: int
    created_t: float
    expires_t: float
    payload: bytes = b""

    @property
    def priority(self) -> Priority:
        return PRIORITY_OF[self.type]


def encode(a: Alert) -> bytes:
    if len(a.payload) > ALERT_MAX_PAYLOAD:
        raise ValueError(f"payload of {len(a.payload)} bytes; at most {ALERT_MAX_PAYLOAD}")
    lifetime_ds = round((a.expires_t - a.created_t) * DS_PER_S)
    head = _HEADER.pack(int(a.type) << 4 | int(a.priority) << 2, a.sender_id, a.seq,
                        round(a.created_t * MS_PER_S) & 0xFFFFFFFF, lifetime_ds, len(a.payload))
    return head + a.payload


def decode(data: bytes) -> Alert:
    first, sender, seq, created_ms, lifetime_ds, n = _HEADER.unpack_from(data)
    payload = data[_HEADER.size:_HEADER.size + n]
    if len(payload) != n:
        raise ValueError("truncated alert")
    created = created_ms / MS_PER_S
    return Alert(AlertType(first >> 4), sender, seq, created, created + lifetime_ds / DS_PER_S, payload)


class Status(IntEnum):
    """What a receiver knows about one alert type. There is deliberately no "all clear": a missing or
    stale alert means no information, so the driver keeps their own caution (TRD section 13)."""
    WARN = 1
    NO_INFORMATION = 0


class Receiver:
    """Drops expired alerts and repeats (same sender and sequence); keeps the rest until they expire."""

    def __init__(self) -> None:
        self._held: dict[tuple[int, int], Alert] = {}

    def accept(self, a: Alert, now: float) -> str:
        """Returns "accepted", "expired" or "duplicate"."""
        self._forget(now)
        if now >= a.expires_t:
            return "expired"
        key = (a.sender_id, a.seq)
        if key in self._held:
            return "duplicate"
        self._held[key] = a
        return "accepted"

    def active(self, now: float) -> list[Alert]:
        """Unexpired alerts, highest priority first, newest first within a priority."""
        self._forget(now)
        return sorted(self._held.values(), key=lambda a: (a.priority, -a.created_t))

    def status(self, alert_type: AlertType, now: float) -> Status:
        return Status.WARN if any(a.type == alert_type for a in self.active(now)) else Status.NO_INFORMATION

    def _forget(self, now: float) -> None:
        """An expired alert's key can go too: a late repeat of it is dropped as expired anyway."""
        self._held = {k: a for k, a in self._held.items() if now < a.expires_t}


class TxQueue:
    """Alerts waiting for the radio: highest priority first, oldest first within a priority."""

    def __init__(self) -> None:
        self._heap: list[tuple[int, float, int, Alert]] = []
        self._order = itertools.count()

    def push(self, a: Alert) -> None:
        heapq.heappush(self._heap, (int(a.priority), a.created_t, next(self._order), a))

    def pop(self, now: float) -> Alert | None:
        """The next alert to send, skipping (and dropping) any that expired while waiting."""
        while self._heap:
            a = heapq.heappop(self._heap)[3]
            if now < a.expires_t:
                return a
        return None

    def __len__(self) -> int:
        return len(self._heap)


# ---------------------------------------------------------------------- where an alert applies (19 Dec review)
# Location-bound alerts (bend, fog, hazard) start their payload with a Place: without it a receiver
# cannot tell whether the hazard is on its road, ahead of it, or in its direction of travel.

_PLACE = struct.Struct("<iiHB")  # lat, lon in 1e-7 degrees; heading in 0.01 degrees; flags
PLACE_BYTES = _PLACE.size        # 11
FLAG_GNSS_POSITION = 1           # position and heading from GNSS, not typed in or guessed
FLAG_GNSS_TIME = 2               # created time is GNSS time, so expiry is comparable across vehicles
E7 = 1e7
CENTI = 100
EARTH_RADIUS_M = 6_371_000.0


@dataclass(frozen=True)
class Place:
    lat: float
    lon: float
    heading_deg: float  # direction of travel of the reporting vehicle, clockwise from north
    gnss_position: bool = True
    gnss_time: bool = True


def encode_place(p: Place) -> bytes:
    flags = (FLAG_GNSS_POSITION if p.gnss_position else 0) | (FLAG_GNSS_TIME if p.gnss_time else 0)
    return _PLACE.pack(round(p.lat * E7), round(p.lon * E7), round((p.heading_deg % 360) * CENTI), flags)


def decode_place(payload: bytes) -> Place | None:
    """The Place at the start of a payload, or None if the payload is too short to hold one."""
    if len(payload) < PLACE_BYTES:
        return None
    lat, lon, heading, flags = _PLACE.unpack_from(payload)
    return Place(lat / E7, lon / E7, heading / CENTI, bool(flags & FLAG_GNSS_POSITION), bool(flags & FLAG_GNSS_TIME))


def _distance_bearing(a: Place, b: Place) -> tuple[float, float]:
    """Metres and initial bearing (degrees) from a to b on a sphere."""
    la1, la2 = math.radians(a.lat), math.radians(b.lat)
    dla, dlo = la2 - la1, math.radians(b.lon - a.lon)
    h = math.sin(dla / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlo / 2) ** 2
    dist = 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))
    y = math.sin(dlo) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dlo)
    return dist, math.degrees(math.atan2(y, x)) % 360


def _angle_between(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def relevance(hazard: Place | None, me: Place | None, radius_m: float, cone_deg: float) -> str:
    """Whether a location-bound alert concerns this vehicle: "relevant" (near, ahead and in the same
    direction of travel), or why not: "unverified" (no GNSS position on either side, so it can be shown
    only as an unverified report, never with the buzzer), "too_far", "behind" or "other_direction"."""
    if hazard is None or me is None or not hazard.gnss_position or not me.gnss_position:
        return "unverified"
    dist, bearing = _distance_bearing(me, hazard)
    if dist > radius_m:
        return "too_far"
    if _angle_between(hazard.heading_deg, me.heading_deg) > cone_deg:
        return "other_direction"
    if dist > 0 and _angle_between(bearing, me.heading_deg) > cone_deg:
        return "behind"
    return "relevant"
