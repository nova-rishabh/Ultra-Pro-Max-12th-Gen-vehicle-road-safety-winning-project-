"""Message types exchanged by roadside units. Design: docs/TRD.md section 3.

Times are seconds since run start, speeds km/h, positions metres along the road,
direction +1 or -1 along the road's reference direction.
PAYLOAD_BYTES is our designed compact binary size, used only for LoRa airtime.
"""

from __future__ import annotations

from dataclasses import dataclass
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
