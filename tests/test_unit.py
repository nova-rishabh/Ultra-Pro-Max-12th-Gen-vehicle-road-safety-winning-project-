"""docs/TEST_PLAN.md section 1, unit."""

from __future__ import annotations

import pytest

from velink.config import load_config
from velink.messages import (AuthorityRecord, Detection, Envelope, PassReport, RadarReading,
                             SignState, TagRead, Violation, WrongWay)
from velink.unit import RoadsideUnit

IDS = ["U1", "U2", "U3", "U4"]


@pytest.fixture
def config():
    return load_config()


def curve_pair(config):
    a = RoadsideUnit("CA", "curve", 0.0, config, None, None, "CB", False, +1)
    b = RoadsideUnit("CB", "curve", 120.0, config, None, None, "CA", False, -1)
    return a, b


def stretch(config, allowed: int | None = None) -> dict[str, RoadsideUnit]:
    units = {}
    for i, uid in enumerate(IDS):
        units[uid] = RoadsideUnit(uid, "stretch", 250.0 * (i + 1), config,
                                  IDS[i - 1] if i > 0 else None,
                                  IDS[i + 1] if i < len(IDS) - 1 else None,
                                  None, uid == IDS[-1], allowed)
    return units


class Bus:
    """Delivers envelopes instantly and runs ticks: a perfect radio, for logic tests."""

    def __init__(self, units: dict[str, RoadsideUnit]):
        self.units = units
        self.sent: list[Envelope] = []
        self.authority: list[AuthorityRecord] = []
        self.signs: list[SignState] = []

    def handle(self, outs, t):
        queue = list(outs)
        while queue:
            o = queue.pop(0)
            if isinstance(o, Envelope):
                self.sent.append(o)
                queue += self.units[o.dst].on_message(o, t)
            elif isinstance(o, AuthorityRecord):
                self.authority.append(o)
            elif isinstance(o, SignState):
                self.signs.append(o)

    def tick(self, t):
        for u in self.units.values():
            self.handle(u.tick(t), t)

    def drive(self, speeds, tag: str | None, t0=0.0, gap_s=15.0, track=1):
        """One vehicle crosses each unit's measurement line at t0 + k * gap_s with speeds[k]."""
        for k, (uid, speed) in enumerate(zip(IDS, speeds)):
            t = t0 + k * gap_s
            unit = self.units[uid]
            self.handle(unit.on_radar(RadarReading(uid, t, track, speed, 1, 39.0)), t)
            if tag is not None:
                unit.on_tag(TagRead(uid, t, tag))
            self.tick(t + 1.0)


def tm(speed_kmh: float, gap_m: float = 250.0) -> float:
    return gap_m / (speed_kmh / 3.6)


def test_curve_detection_lights_partner_sign_until_expected_time(config):
    a, b = curve_pair(config)
    outs = a.on_radar(RadarReading("CA", 10.0, 7, 36.0, +1, 50.0))
    assert len(outs) == 1 and isinstance(outs[0].payload, Detection) and outs[0].dst == "CB"
    assert a.on_radar(RadarReading("CA", 10.1, 7, 36.0, +1, 49.0)) == []  # one per track
    det = outs[0].payload
    assert det.eta_s == pytest.approx(5.0)
    b.on_message(outs[0], 10.05)
    until = 10.0 + 5.0 + 120.0 / 10.0 + 2.0
    assert b.sign(20.0) is not None and "36 km/h" in b.sign(20.0).text
    assert b.sign(until - 0.01) is not None
    b.tick(until)
    assert b.sign(until) is None


def test_curve_ignores_vehicles_moving_away(config):
    a, _ = curve_pair(config)
    assert a.on_radar(RadarReading("CA", 0.0, 1, 40.0, -1, 30.0)) == []


def test_stretch_sign_lights_only_over_limit(config):
    u = stretch(config)["U1"]
    outs = u.on_radar(RadarReading("U1", 0.0, 1, 50.0, 1, 39.0))
    assert any(isinstance(o, SignState) for o in outs)
    assert u.sign(1.0) is not None and "50 km/h" in u.sign(1.0).text
    u2 = stretch(config)["U1"]
    assert u2.on_radar(RadarReading("U1", 0.0, 1, 38.0, 1, 39.0)) == []
    assert u2.sign(1.0) is None


def test_measured_once_at_measurement_line(config):
    u = stretch(config)["U1"]
    assert u.on_radar(RadarReading("U1", 0.0, 1, 50.0, 1, 60.0)) == []  # before the line
    u.on_radar(RadarReading("U1", 0.5, 1, 50.0, 1, 39.0))
    u.on_radar(RadarReading("U1", 0.6, 1, 50.0, 1, 37.0))
    u.tick(2.0)
    assert [e["kind"] for e in u.log] == ["pass"]


def test_tagged_speeder_through_three_units_gives_one_violation(config):
    bus = Bus(stretch(config))
    bus.drive([50, 50, 50, 50], "tagA", gap_s=tm(50))
    assert len(bus.authority) == 1
    rec = bus.authority[0]
    assert isinstance(rec.record, Violation) and rec.record.photo
    assert rec.record.units == ("U1", "U2", "U3")
    assert "tagA" in bus.units["U3"].tag_store


def test_slowing_at_third_unit_gives_no_violation(config):
    bus = Bus(stretch(config))
    bus.drive([50, 50, 43, 43], "tagA", gap_s=tm(50))
    assert bus.authority == []


def test_untagged_speeder_gives_no_violation(config):
    bus = Bus(stretch(config))
    bus.drive([50, 50, 50, 50], None, gap_s=tm(50))
    assert bus.authority == []


def test_time_match_is_logged(config):
    bus = Bus(stretch(config))
    bus.drive([50, 50], None, gap_s=tm(50))
    log = [e for e in bus.units["U2"].log if e["kind"] == "pass"]
    assert log[0]["match"] == "time" and log[0]["matched_src"] == "U1"


def test_records_hop_to_gateway(config):
    bus = Bus(stretch(config))
    bus.drive([60, 60, 60, 60], "tagB", gap_s=tm(60))
    hops = [e for e in bus.sent if isinstance(e.payload, Violation)]
    assert [e.dst for e in hops] == ["U4"]
    assert bus.authority[0].kind == "violation"


def test_wrong_way_reaches_gateway(config):
    bus = Bus(stretch(config, allowed=+1))
    u1 = bus.units["U1"]
    bus.handle(u1.on_radar(RadarReading("U1", 0.0, 9, 40.0, -1, 30.0)), 0.0)
    assert bus.authority == []
    bus.handle(u1.on_radar(RadarReading("U1", 0.1, 9, 40.0, -1, 29.0)), 0.1)
    bus.handle(u1.on_radar(RadarReading("U1", 0.2, 9, 40.0, -1, 28.0)), 0.2)
    assert len(bus.authority) == 1 and isinstance(bus.authority[0].record, WrongWay)
    assert bus.authority[0].record.tag_hash is None


def test_no_sign_or_detection_carries_a_tag_hash(config):
    bus = Bus(stretch(config))
    bus.drive([60, 60, 60, 60], "secret-tag", gap_s=tm(60))
    for s in bus.signs:
        assert "secret-tag" not in s.text and "secret-tag" not in s.cause
    for e in bus.sent:
        assert not isinstance(e.payload, Detection) or "secret-tag" not in repr(e.payload)


def test_non_violator_tag_purged_after_keep_s(config):
    bus = Bus(stretch(config))
    bus.drive([30, 30, 30, 30], "slowtag", gap_s=tm(30))
    assert "slowtag" in bus.units["U1"].tag_store
    bus.tick(10_000.0)
    assert all("slowtag" not in u.tag_store for u in bus.units.values())


def test_unknown_role_rejected(config):
    with pytest.raises(ValueError):
        RoadsideUnit("X", "bridge", 0.0, config, None, None, None, False, None)


def test_untagged_vehicle_does_not_take_next_vehicles_tag(config):
    u = stretch(config)["U1"]
    u.on_radar(RadarReading("U1", 10.0, 1, 50.0, 1, 39.0))  # two-wheeler, no tag
    u.on_radar(RadarReading("U1", 10.6, 2, 50.0, 1, 39.0))  # car
    u.on_tag(TagRead("U1", 10.6, "cartag"))
    for t in (11.0, 11.6, 12.0):
        u.tick(t)
    tagged = {e["track_id"]: e["tagged"] for e in u.log if e["kind"] == "pass"}
    assert tagged == {1: False, 2: True}


def test_stale_history_does_not_join_a_later_chain(config):
    bus = Bus(stretch(config))
    gap = tm(50)
    bus.drive([50, 50], "tagS", gap_s=gap)          # fast at U1 and U2, then missed at U3
    later = 5 * gap
    for k, uid in enumerate(["U2", "U3"]):          # same tag much later, at U2 and U3 only
        t = later + k * gap
        bus.handle(bus.units[uid].on_radar(RadarReading(uid, t, 50 + k, 50.0, 1, 39.0)), t)
        bus.units[uid].on_tag(TagRead(uid, t, "tagS"))
        bus.tick(t + 1.0)
    assert bus.authority == []


def drive_ticking(bus: Bus, tag: str | None, *stops: tuple[str, float, float]) -> None:
    """One vehicle measured at (unit, speed, time) stops, with a tick every second in between as in the simulation."""
    for k, (uid, speed, t) in enumerate(stops):
        unit = bus.units[uid]
        bus.handle(unit.on_radar(RadarReading(uid, t, 1, speed, 1, 39.0)), t)
        if tag is not None:
            unit.on_tag(TagRead(uid, t, tag))
        end = stops[k + 1][2] if k + 1 < len(stops) else t + 3.0
        while (t := t + 1.0) < end:
            bus.tick(t)


def passes(unit: RoadsideUnit) -> list[dict]:
    return [e for e in unit.log if e["kind"] == "pass"]


def test_tagged_driver_who_slows_is_still_matched_by_tag(config):
    """60 km/h at U1 predicts 15 s; slowing to 38 km/h takes 23 s, past the time window. The tag still matches."""
    bus = Bus(stretch(config))
    drive_ticking(bus, "tagT", ("U1", 60.0, 0.0), ("U2", 38.0, 23.0))
    assert (passes(bus.units["U2"])[0]["match"], passes(bus.units["U2"])[0]["matched_speed_kmh"]) == ("tag", 60)


def test_untagged_driver_past_the_time_window_is_not_matched(config):
    bus = Bus(stretch(config))
    # warned at 60 km/h: matchable until a 36 km/h drive (25 s) plus the 3 s window
    drive_ticking(bus, None, ("U1", 60.0, 0.0), ("U2", 38.0, 30.0))
    assert passes(bus.units["U2"])[0]["match"] == "none"


def test_untagged_warned_driver_who_slowed_is_still_matched(config):
    bus = Bus(stretch(config))
    drive_ticking(bus, None, ("U1", 60.0, 0.0), ("U2", 38.0, 23.0))
    assert passes(bus.units["U2"])[0]["match"] == "time"


def test_a_newer_report_of_the_same_tag_replaces_the_older_one(config):
    bus = Bus(stretch(config))
    bus.drive([60], "tagN", t0=0.0)
    bus.drive([50, 50], "tagN", t0=200.0, gap_s=tm(50), track=2)
    assert passes(bus.units["U2"])[0]["matched_t"] == 200.0


def test_a_report_matched_by_time_cannot_be_matched_again_by_tag(config):
    bus = Bus(stretch(config))
    u2 = bus.units["U2"]
    bus.drive([50], "tagC", t0=0.0)
    for track, t, tag in ((1, tm(50), None), (2, tm(50) + 5.0, "tagC")):
        bus.handle(u2.on_radar(RadarReading("U2", t, track, 50.0, 1, 39.0)), t)
        if tag:
            u2.on_tag(TagRead("U2", t, tag))
        bus.tick(t + 1.0)
    assert [e["match"] for e in passes(u2)] == ["time", "none"]


def test_unmatched_tag_hash_is_forgotten_after_keep_s(config):
    bus = Bus(stretch(config))
    bus.drive([60], "tagF")
    bus.tick(config["fastag"]["keep_s"] + 5.0)
    assert "tagF" not in repr(bus.units["U2"]._state)


def test_repeat_speeder_who_eases_off_but_stays_over_the_threshold_gets_a_violation(config):
    """70 then 48 and 48 km/h is over the threshold at all three units, though slower than the first speed predicts."""
    bus = Bus(stretch(config))
    drive_ticking(bus, "tagR", ("U1", 70.0, 0.0), ("U2", 48.0, 18.0), ("U3", 48.0, 37.6))
    assert len(bus.authority) == 1


def test_a_second_trip_is_not_matched_to_the_first(config):
    """U2 misses the tag on trip 1 and U1 misses it on trip 2. Trip 1's warning must not count as obeyed."""
    bus = Bus(stretch(config))
    drive_ticking(bus, "tagX", ("U1", 60.0, 0.0))
    for k in range(4, 317):
        bus.tick(float(k))
    drive_ticking(bus, "tagX", ("U2", 38.0, 318.0))
    assert passes(bus.units["U2"])[0]["match"] == "none"


@pytest.mark.parametrize("speed", [1.0, 20.0])
def test_no_tag_hash_outlives_keep_s_however_slow_the_vehicle(config, speed):
    config["fastag"]["keep_s"] = 30.0
    bus = Bus(stretch(config))
    drive_ticking(bus, "tagS", ("U1", speed, 0.0))
    for k in range(4, 36):
        bus.tick(float(k))
    assert all("tagS" not in repr(u._state) and "tagS" not in u.tag_store for u in bus.units.values())


def test_fine_needs_the_radar_margin_above_the_threshold(config):
    """44 km/h is the threshold. A reading just above it can be radar error, so it is not enough."""
    margin = config["rules"]["radar_margin_kmh"]
    for speed, fines in ((44.0 + margin - 0.1, 0), (44.0 + margin + 0.1, 1)):
        bus = Bus(stretch(config))
        bus.drive([speed] * 4, "tagM", gap_s=tm(speed))
        assert len(bus.authority) == fines


def test_sign_shows_no_number_when_another_vehicle_is_in_the_zone(config):
    u = stretch(config)["U1"]
    u.on_radar(RadarReading("U1", 0.0, 2, 30.0, 1, 35.0))  # a compliant vehicle already in the zone
    u.on_radar(RadarReading("U1", 0.0, 1, 50.0, 1, 39.0))
    assert u.sign(0.5).text == "Slow down"


def test_sign_does_not_replace_another_drivers_number(config):
    u = stretch(config)["U1"]
    u.on_radar(RadarReading("U1", 0.0, 1, 50.0, 1, 39.0))
    assert "50 km/h" in u.sign(0.5).text
    u.on_radar(RadarReading("U1", 2.0, 2, 60.0, 1, 39.5))  # track 1 not read since 0.0 s: left the zone
    assert u.sign(2.5).text == "Slow down"


def test_sign_shows_the_number_for_a_vehicle_alone(config):
    u = stretch(config)["U1"]
    u.on_radar(RadarReading("U1", 0.0, 2, 30.0, 1, 35.0))
    u.on_radar(RadarReading("U1", 1.0, 1, 50.0, 1, 39.0))  # track 2 stale by then
    assert "50 km/h" in u.sign(1.5).text
