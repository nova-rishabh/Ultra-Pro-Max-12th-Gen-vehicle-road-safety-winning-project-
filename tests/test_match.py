"""docs/TEST_PLAN.md section 1, match."""

from velink.match import match
from velink.messages import PassReport

GAP, WMIN, WFRAC, AMB = 250.0, 1.5, 0.2, 1.0


def rep(t: float, speed: float = 60.0, tag: str | None = None, direction: int = 1, src: str = "U1") -> PassReport:
    return PassReport(src, t, speed, direction, tag, False, False)


def run(new, upstream):
    return match(new, upstream, GAP, WMIN, WFRAC, AMB)


def test_tag_match_wins_even_when_time_is_off():
    up = rep(0.0, tag="aa")
    result = run(rep(100.0, tag="aa", src="U2"), [rep(0.0), up])
    assert result.method == "tag" and result.report is up


def test_time_match_inside_window():
    up = rep(0.0)  # 60 km/h -> expected arrival 15.0 s, window 3.0 s
    result = run(rep(15.8, src="U2"), [up])
    assert result.method == "time" and result.report is up


def test_no_match_outside_window():
    assert run(rep(19.0, src="U2"), [rep(0.0)]).method == "none"


def test_ambiguous_when_two_candidates_close():
    a, b = rep(0.0), rep(0.4)
    result = run(rep(15.2, src="U2"), [a, b])
    assert result.method == "ambiguous" and result.report is None


def test_nearest_taken_when_second_is_far_enough():
    a, b = rep(0.0), rep(1.5)
    result = run(rep(15.0, src="U2"), [a, b])
    assert result.method == "time" and result.report is a


def test_opposite_direction_never_matched():
    assert run(rep(15.0, src="U2"), [rep(0.0, direction=-1)]).method == "none"
    assert run(rep(15.0, tag="aa", src="U2"), [rep(0.0, tag="aa", direction=-1)]).method == "none"


def test_consumed_report_not_matched_twice():
    up = rep(0.0)
    pool = [up]
    first = run(rep(15.0, src="U2"), pool)
    pool.remove(first.report)
    assert run(rep(15.1, src="U2"), pool).method == "none"


def test_empty_upstream():
    assert run(rep(15.0, src="U2"), []).method == "none"


def test_a_vehicle_with_a_different_tag_is_never_matched_by_time():
    """Two different tags are two different vehicles. The other car's report must stay for that car."""
    kw = dict(gap_m=250.0, window_min_s=1.5, window_frac=0.2, ambiguity_s=1.0)
    up = PassReport("U1", 0.0, 60.0, 1, "carA", True, True)
    assert match(PassReport("U2", 15.0, 60.0, 1, "carB", True, True), [up], **kw).method == "none"
    assert match(PassReport("U2", 15.0, 60.0, 1, None, True, True), [up], **kw).method == "time"  # tag not read


# Slowdown-aware window for warned vehicles (safety review, 19 Dec: drivers who slow for the sign
# arrive after their own window and were matched to the vehicle behind).
FLOOR = 36.0


def warned(t: float, speed: float = 60.0) -> PassReport:
    return PassReport("U1", t, speed, 1, None, True, True)


def run_floor(new, upstream):
    return match(new, upstream, GAP, WMIN, WFRAC, AMB, warned_floor_kmh=FLOOR)


def test_warned_driver_who_slows_is_still_matched():
    # 60 km/h, then an even slowdown to 40 over 4 s: arrives after 21.5 s, outside the 12-18 s window
    up = warned(0.0)
    assert run(rep(21.5, src="U2"), [up]).method == "none"
    result = run_floor(rep(21.5, src="U2"), [up])
    assert result.method == "time" and result.report is up


def test_slowdown_window_does_not_take_the_vehicle_behind():
    # the slowed leader (21.5 s) and a follower 6 s behind at 60 km/h (21.0 s) are indistinguishable
    leader, follower = warned(0.0), rep(6.0)
    assert run_floor(rep(21.3, src="U2"), [leader, follower]).method == "ambiguous"


def test_floor_never_applies_to_unwarned_vehicles():
    assert run_floor(rep(21.5, src="U2"), [rep(0.0)]).method == "none"


def test_warned_vehicle_cannot_arrive_much_earlier_than_its_speed_allows():
    assert run_floor(rep(10.0, src="U2"), [warned(0.0)]).method == "none"
