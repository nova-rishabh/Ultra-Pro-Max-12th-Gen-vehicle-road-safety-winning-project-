"""Recheck by matched sign-on and sign-off windows (FINAL_PLAN M3). velink/match.py."""

import math

from velink.match import Window, crossing_stats, sign_windows, window_of


def test_windows_alternate_and_cover_the_run():
    ws = sign_windows(total_s=1800.0, window_s=600.0, first_on=True)
    assert [(w.start, w.end, w.sign_on) for w in ws] == [(0, 600, True), (600, 1200, False), (1200, 1800, True)]
    assert sign_windows(1500.0, 600.0, first_on=False)[-1] == Window(1200.0, 1500.0, False)


def test_reading_just_after_a_switch_belongs_to_no_window():
    ws = sign_windows(1200.0, 600.0, first_on=True)
    assert window_of(30.0, ws, guard_s=60.0) is None  # the run start is a switch too
    assert window_of(100.0, ws, guard_s=60.0).sign_on is True
    assert window_of(640.0, ws, guard_s=60.0) is None  # a driver warned before the switch may still be arriving
    assert window_of(700.0, ws, guard_s=60.0).sign_on is False
    assert window_of(1300.0, ws, guard_s=60.0) is None  # after the run


def test_crossing_stats_share_over_is_over_divided_by_valid_readings():
    s = crossing_stats([30.0, 38.0, 41.0, 50.0], limit_kmh=40.0, eligible=5)
    assert s["valid"] == 4 and s["eligible"] == 5 and s["missing"] == 1
    assert s["over"] == 2 and s["share_over"] == 0.5
    assert s["valid_share"] == 0.8
    assert s["mean_kmh"] == 39.75


def test_speed_at_the_limit_is_not_over():
    assert crossing_stats([40.0], 40.0, eligible=1)["over"] == 0


def test_no_readings_give_no_share_rather_than_zero():
    s = crossing_stats([], 40.0, eligible=3)
    assert math.isnan(s["share_over"]) and s["missing"] == 3


def test_unit_with_its_sign_off_still_measures_but_never_warns():
    from velink.config import load_config
    from velink.messages import RadarReading, SignState
    from velink.unit import RoadsideUnit

    unit = RoadsideUnit("U1", "stretch", 250.0, load_config(), None, "U2", None, False, 1)
    unit.sign_enabled = False
    outs = unit.on_radar(RadarReading("U1", 10.0, 1, 70.0, 1, 30.0))
    assert not any(isinstance(o, SignState) for o in outs)
    unit.tick(12.0)
    passes = [e for e in unit.log if e["kind"] == "pass"]
    assert passes and passes[0]["speed_kmh"] == 70.0 and passes[0]["over_limit"] and not passes[0]["warned"]

    unit.sign_enabled = True
    outs = unit.on_radar(RadarReading("U1", 20.0, 2, 70.0, 1, 30.0))
    assert any(isinstance(o, SignState) for o in outs)  # warns at once, on the first reading over the limit


def _run(windows=None):
    """A tiny finished crossing run: three vehicles crossed the recheck line, two were read."""
    meta = {"limit_kmh": 40.0, "crossing": {"sign_unit": "U1", "recheck_unit": "U2", "guard_s": 60.0,
                                            "windows": windows or []}}
    def p(unit, t, v, vid, match="none", mt=None, mv=None):
        return {"kind": "pass", "unit": unit, "t": t, "speed_kmh": v, "vid": vid, "over_limit": v > 40,
                "match": match, "matched_src": "U1" if mt else None, "matched_t": mt, "matched_speed_kmh": mv}
    events = [p("U1", 100.0, 55.0, "a"), p("U1", 101.0, 45.0, "b"), p("U1", 700.0, 50.0, "c"),
              p("U2", 120.0, 38.0, "a", "time", 100.0, 55.0), p("U2", 125.0, 44.0, "b", "ambiguous"),
              p("U2", 720.0, 49.0, "c", "time", 700.0, 50.0)]
    truth = [{"unit_id": "U2", "vehicle_id": v, "t_cross": t, "true_speed_kmh": s}
             for v, t, s in (("a", "120", "38"), ("b", "125", "44"), ("c", "720", "49"), ("d", "730", "30"))]
    return {"meta": meta, "events": events, "truth": truth}


def test_crossing_score_counts_eligible_valid_and_share_over():
    from sim.scoring import score_crossing
    s = score_crossing(_run())
    assert (s["eligible"], s["valid"], s["missing"], s["over"]) == (4, 3, 1, 2)
    assert abs(s["share_over"] - 2 / 3) < 1e-9
    assert s["true_share_over"] == 0.5  # truth: 44 and 49 of 4 vehicles


def test_recheck_score_splits_windows_and_counts_matches_apart():
    from sim.scoring import score_recheck
    rows = score_recheck(_run([[0.0, 600.0, True], [600.0, 1200.0, False]]))
    on, off = (next(r for r in rows if r["sign_on"] == state) for state in (True, False))
    assert (on["valid"], on["over"], off["valid"], off["over"]) == (2, 1, 1, 1)
    assert on["eligible"] == 2 and off["eligible"] == 2  # d crossed in the off window but was not read
    assert (on["confident"], on["ambiguous"], on["unmatched"]) == (1, 1, 0)
    assert on["mean_slowdown_kmh"] == 17.0 and off["mean_slowdown_kmh"] == 1.0
    assert on["wrong_matches"] == 0
