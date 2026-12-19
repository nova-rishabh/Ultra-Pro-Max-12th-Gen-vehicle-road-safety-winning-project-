"""Hazard alerts with priorities (FINAL_PLAN M1). Byte layout in TRD section 13."""

from velink.messages import (ESPNOW_MAX_PAYLOAD, Alert, AlertType, Priority, Receiver, Status, TxQueue,
                             decode, encode)


def _alert(**kw) -> Alert:
    base = dict(type=AlertType.ONCOMING_AT_BEND, sender_id=0x1A2B3C4D, seq=7,
                created_t=100.0, expires_t=104.0, payload=bytes([42, 1]))
    return Alert(**{**base, **kw})


def test_alert_survives_encode_and_decode():
    a = _alert()
    assert decode(encode(a)) == a


def test_encoded_alert_is_small():
    # 14-byte header + payload: fits one ESP-NOW frame (250 bytes) and keeps LoRa airtime short
    assert len(encode(_alert(payload=b""))) == 14
    assert len(encode(_alert(payload=bytes(32)))) == 46 <= ESPNOW_MAX_PAYLOAD


def test_each_type_has_its_priority():
    assert _alert(type=AlertType.ONCOMING_AT_BEND).priority == Priority.HIGHEST
    assert _alert(type=AlertType.SLOW_VEHICLE_IN_FOG).priority == Priority.HIGH
    assert _alert(type=AlertType.HAZARD_AHEAD).priority == Priority.HIGH
    assert _alert(type=AlertType.SPEED_ADVISORY).priority == Priority.MEDIUM
    assert _alert(type=AlertType.STATISTICS).priority == Priority.LOW


def test_receiver_drops_expired_alert():
    rx = Receiver()
    assert rx.accept(_alert(expires_t=104.0), now=104.5) == "expired"
    assert rx.status(AlertType.ONCOMING_AT_BEND, now=104.5) is Status.NO_INFORMATION


def test_receiver_drops_duplicate_from_same_sender_and_sequence():
    rx = Receiver()
    assert rx.accept(_alert(), now=100.1) == "accepted"
    assert rx.accept(_alert(), now=100.3) == "duplicate"
    assert rx.accept(_alert(seq=8), now=100.3) == "accepted"
    assert rx.accept(_alert(sender_id=99), now=100.3) == "accepted"


def test_fresh_alert_warns_and_stale_one_means_no_information_never_clear():
    rx = Receiver()
    rx.accept(_alert(), now=100.1)
    assert rx.status(AlertType.ONCOMING_AT_BEND, now=103.9) is Status.WARN
    assert rx.status(AlertType.ONCOMING_AT_BEND, now=104.1) is Status.NO_INFORMATION
    assert rx.status(AlertType.HAZARD_AHEAD, now=101.0) is Status.NO_INFORMATION
    assert {s.name for s in Status} == {"WARN", "NO_INFORMATION"}  # there is no "all clear"


def test_receiver_shows_highest_priority_first():
    rx = Receiver()
    rx.accept(_alert(type=AlertType.SPEED_ADVISORY, seq=1), now=100.1)
    rx.accept(_alert(type=AlertType.ONCOMING_AT_BEND, seq=2), now=100.2)
    rx.accept(_alert(type=AlertType.HAZARD_AHEAD, seq=3), now=100.3)
    assert [a.seq for a in rx.active(now=101.0)] == [2, 3, 1]


def test_send_queue_pops_by_priority_then_age_and_skips_expired():
    q = TxQueue()
    q.push(_alert(type=AlertType.STATISTICS, seq=1, expires_t=200.0))
    q.push(_alert(type=AlertType.HAZARD_AHEAD, seq=2, expires_t=101.0))
    q.push(_alert(type=AlertType.HAZARD_AHEAD, seq=3, expires_t=110.0))
    q.push(_alert(type=AlertType.ONCOMING_AT_BEND, seq=4, expires_t=110.0))
    assert [q.pop(now=102.0).seq for _ in range(3)] == [4, 3, 1]  # seq 2 expired while waiting
    assert q.pop(now=102.0) is None


# ---------------------------------------------------------------------- relevance (19 Dec review)
from velink.messages import PLACE_BYTES, Place, decode_place, encode_place, relevance  # noqa: E402

M_PER_DEG_LAT = 111_195.0  # on the 6371 km sphere
R, CONE = 500.0, 45.0
ME = Place(31.0, 77.0, 0.0)  # heading north


def north(m: float, heading: float = 0.0, **kw) -> Place:
    return Place(31.0 + m / M_PER_DEG_LAT, 77.0, heading, **kw)


def test_place_round_trips_in_11_bytes():
    p = Place(31.4631234, 76.2945678, 271.25, gnss_position=True, gnss_time=False)
    data = encode_place(p)
    assert len(data) == PLACE_BYTES == 11
    q = decode_place(data + b"extra")
    assert abs(q.lat - p.lat) < 1e-7 and abs(q.lon - p.lon) < 1e-7 and q.heading_deg == 271.25
    assert q.gnss_position and not q.gnss_time
    assert decode_place(b"\x00" * 10) is None


def test_hazard_ahead_in_my_direction_is_relevant():
    assert relevance(north(200), ME, R, CONE) == "relevant"


def test_hazard_behind_me_is_not():
    assert relevance(north(-200), ME, R, CONE) == "behind"


def test_hazard_on_the_opposite_carriageway_is_not():
    assert relevance(north(200, heading=180.0), ME, R, CONE) == "other_direction"


def test_far_hazard_is_not():
    assert relevance(north(2000), ME, R, CONE) == "too_far"


def test_hazard_on_a_parallel_road_beside_me_is_not_ahead():
    beside = Place(31.0, 77.0 + 60 / (M_PER_DEG_LAT * 0.857), 0.0)  # 60 m east, same heading
    assert relevance(beside, ME, R, CONE) == "behind"


def test_without_gnss_position_an_alert_is_only_unverified():
    assert relevance(None, ME, R, CONE) == "unverified"
    assert relevance(north(200, gnss_position=False), ME, R, CONE) == "unverified"
    assert relevance(north(200), None, R, CONE) == "unverified"
