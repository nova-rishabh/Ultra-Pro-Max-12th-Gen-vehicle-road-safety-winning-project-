"""Slower vehicle ahead in fog (idea presentation page 2)."""

import pytest

from velink.config import load_config
from velink.fog import SLOWER_VEHICLE_AHEAD, Beacon, follow_check

FOG = load_config()["fog"]


def check(me, other, now=0.0):
    return follow_check(me, other, now, FOG["max_age_s"], FOG["warn_within_s"])


def car(vid, pos, speed, t=0.0, road="NH-503", direction=1):
    return Beacon(vid, t, road, pos, speed, direction)


def test_page_2_example_closes_5_m_every_second_and_lasts_8_seconds():
    result = check(car("yellow", 0, 36), car("ahead", 40, 18))
    assert result.closing_ms == pytest.approx(5.0)
    assert result.time_to_close_s == pytest.approx(8.0)
    assert result.alert == SLOWER_VEHICLE_AHEAD  # neither car is over the 40 km/h limit, but the driver is warned


def test_a_stale_or_missing_message_is_no_information_not_an_all_clear():
    assert check(car("yellow", 0, 36), None).status == "no_info"
    stale = car("ahead", 40, 18, t=-1.5)
    assert check(car("yellow", 0, 36), stale).status == "no_info"


def test_only_a_vehicle_ahead_on_the_same_road_and_direction_counts():
    me = car("yellow", 100, 36)
    assert check(me, car("behind", 60, 18)).status == "not_relevant"
    assert check(me, car("other road", 140, 18, road="side road")).status == "not_relevant"
    assert check(me, car("oncoming", 140, 18, direction=-1)).status == "not_relevant"


def test_a_vehicle_far_ahead_or_as_fast_is_watched_without_an_alert():
    assert check(car("yellow", 0, 36), car("far", 200, 18)).status == "watch"  # 40 s to close
    assert check(car("yellow", 0, 36), car("same speed", 40, 36)).alert is None


def test_the_other_position_is_carried_forward_to_now():
    # Sent 0.5 s ago from 40 m ahead at 18 km/h: it is now 42.5 m ahead of a car that sent its own position now.
    result = check(car("yellow", 0, 36, t=1.0), car("ahead", 40, 18, t=0.5), now=1.0)
    assert result.gap_m == pytest.approx(42.5)
