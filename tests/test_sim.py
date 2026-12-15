"""Simulation pieces (TEST_PLAN section 2): sensors, drivers, truth, traffic, scoring and short runs."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from sim.drivers import DriverModel
from sim.scoring import load_run, score_fines, score_matching, score_measure, score_mix, score_offline
from sim.sensors import Radar, TagReader, VehicleState, fake_epc
from sim.traffic import load_traffic, schedule
from sim.truth import CurveTruth, Labels, Truth
from velink.privacy import hash_tag


def radar(**kw) -> Radar:
    args = dict(unit_id="U1", position_m=250.0, approach=1, range_m=70.0, p_detect=1.0,
                speed_sd_kmh=0.0, period_steps=1, rng=np.random.default_rng(0))
    args.update(kw)
    return Radar(**args)


def test_radar_sees_only_its_approach_within_range():
    r = radar()
    vehicles = [VehicleState("a", 200.0, 50.0, 1), VehicleState("b", 100.0, 50.0, 1),
                VehicleState("c", 260.0, 50.0, 1)]
    readings = r.readings(0, 0.0, vehicles)
    assert [(x.distance_m, x.speed_kmh) for x in readings] == [(50.0, 50.0)]
    assert r.track_to_vid[readings[0].track_id] == "a"


def test_radar_miss_lasts_the_whole_pass():
    r = radar(p_detect=0.0)
    v = VehicleState("a", 200.0, 50.0, 1)
    assert all(r.readings(s, s * 0.1, [v]) == [] for s in range(20))


def test_radar_period_and_stable_track():
    r = radar(period_steps=2)
    v = VehicleState("a", 200.0, 50.0, 1)
    tracks = [x.track_id for s in range(6) for x in r.readings(s, s * 0.1, [v])]
    assert tracks == [1, 1, 1]


def test_tag_reader_hashes_and_skips_untagged():
    reader = TagReader("U1", 1.0, "salt", np.random.default_rng(0))
    read = reader.read(1.0, fake_epc("pa1"))
    assert read is not None and read.tag_hash == hash_tag(fake_epc("pa1"), "salt")
    assert reader.read(1.0, None) is None
    assert TagReader("U1", 0.0, "salt", np.random.default_rng(0)).read(1.0, "x") is None


def test_driver_slows_compliers_once_only():
    d = DriverModel(40.0, 4.0, np.random.default_rng(0), 0.9, 1.0)
    cmd = d.on_warned("a", True)
    assert cmd is not None and 36.0 <= cmd.target_kmh <= 40.0 and cmd.duration_s == 4.0
    assert d.on_warned("a", True) is None
    assert d.on_warned("b", False) is None


def test_truth_crossing_detected_once():
    t = Truth()
    t.add_vehicle("a", Labels("passenger", True, False, False, 1))
    t.end_step([VehicleState("a", 205.0, 50.0, 1)])
    assert t.crossed(VehicleState("a", 211.0, 50.0, 1), 210.0)
    t.end_step([VehicleState("a", 211.0, 50.0, 1)])
    assert not t.crossed(VehicleState("a", 215.0, 50.0, 1), 210.0)


def test_curve_truth_finds_overlapping_opposing_vehicles():
    ct = CurveTruth(100.0, 200.0, 0.1)
    labels = {"e": Labels("passenger", True, False, False, 1), "w": Labels("passenger", True, False, False, -1),
              "late": Labels("passenger", True, False, False, -1)}
    for step in range(400):
        t = step * 0.1
        ct.observe(step, t, [VehicleState("e", 50.0 + 10.0 * t, 36.0, 1),
                             VehicleState("w", 260.0 - 10.0 * t, 36.0, -1),
                             VehicleState("late", 600.0 - 10.0 * t, 36.0, -1)])
    rows = ct.encounters(labels, {1: "CA", -1: "CB"}, 2.5)
    assert [(r["vid_a"], r["vid_b"]) for r in rows] == [("e", "w")]
    assert rows[0]["warned_units_a"] is False  # nothing was detected or lit


def test_traffic_schedule_is_reproducible_and_scales():
    traffic = load_traffic("village")
    routes = [{"id": "r", "direction": 1}]
    a = schedule(traffic, routes, 10, np.random.default_rng(3))
    b = schedule(traffic, routes, 10, np.random.default_rng(3))
    double = schedule(traffic, routes, 10, np.random.default_rng(3), volume_factor=2.0)
    assert a == b
    assert len(double) > 1.5 * len(a)
    assert all(x.t < 600 for x in a)


def test_score_mix_counts_both_sides():
    run = {"meta": {"seed": 1}, "encounters": [
        {"vid_a": "a", "vid_b": "b", "warned_units_a": "True", "warned_units_b": "False",
         "dist_a_m": "100", "dist_b_m": "inf"}]}
    s0 = score_mix(run, 0.0, 300.0)
    assert (s0["encounters"], s0["warned_units"], s0["share_units"], s0["warned_v2v"]) == (1, 1, 0.5, 0)
    s1 = score_mix(run, 1.0, 300.0)
    assert (s1["warned_v2v"], s1["warned_both"]) == (1, 1)


def test_score_mix_tells_late_from_missed():
    """Idea presentation p.10: count late and missed warnings for roadside units, V2V and both."""
    run = {"meta": {"seed": 1}, "encounters": [
        {"vid_a": "a", "vid_b": "b", "warned_units_a": "False", "warned_units_b": "False",
         "late_units_a": "True", "late_units_b": "False",
         "dist_a_m": "400", "dist_b_m": "400", "dist_enter_a_m": "250", "dist_enter_b_m": "350"}]}
    s0 = score_mix(run, 0.0, 300.0)
    assert (s0["late_units"], s0["late_v2v"], s0["late_both"], s0["missed_both"]) == (1, 0, 1, 1)
    s1 = score_mix(run, 1.0, 300.0)
    assert (s1["late_units"], s1["late_v2v"], s1["late_both"], s1["missed_both"]) == (1, 1, 1, 1)


# ---------------------------------------------------------------------- short real runs

@pytest.fixture(scope="module")
def village_run(tmp_path_factory) -> Path:
    from sim.run import run
    return run("village", 1, 5.0, {}, out_root=tmp_path_factory.mktemp("out"), quiet=True)


def test_village_smoke_writes_all_files(village_run):
    for name in ("run.json", "events.jsonl", "truth.csv", "authority_inbox.jsonl"):
        assert (village_run / name).exists()
    meta = json.loads((village_run / "run.json").read_text())
    assert meta["vehicles"] > 0 and meta["placeholder_traffic"] in (True, False)


def test_village_run_is_reproducible(village_run, tmp_path):
    from sim.run import run
    again = run("village", 1, 5.0, {}, out_root=tmp_path, quiet=True)
    assert (again / "events.jsonl").read_text() == (village_run / "events.jsonl").read_text()


def test_perfect_sensors_give_no_false_fines(tmp_path):
    from sim.run import run
    perfect = {"radar.speed_sd_kmh": 0.0, "radar.p_detect": 1.0, "fastag.read_p": 1.0, "lora.loss": 0.0}
    r = load_run(run("village", 2, 10.0, perfect, out_root=tmp_path, quiet=True))
    assert score_fines(r)["false_fines"] == 0
    assert score_offline(r)["records"] == score_offline(r)["delivered"]


def test_nobody_slows_when_compliance_is_zero(tmp_path):
    from sim.run import run
    r = load_run(run("village", 3, 10.0, {"drivers.true_compliance": 0.0}, out_root=tmp_path, quiet=True))
    s = score_measure(r)
    assert s["true_share"] < 0.2 and s["measured_share"] < 0.2


def test_curve_run_writes_encounters(tmp_path):
    from sim.run import run
    r = load_run(run("curve", 1, 5.0, {}, out_root=tmp_path, quiet=True))
    assert r["encounters"], "expected some hidden-vehicle encounters in 5 minutes"
    assert score_mix(r, 0.0, 300.0)["warned_v2v"] == 0
    assert not math.isnan(score_mix(r, 1.0, 300.0)["share_v2v"])


# Review findings on the speed-up and the sweep ranges (15 Dec)

def test_last_unit_near_the_road_end_does_not_crash(tmp_path):
    """Five units put the last one at 1250 m, the end of the road, where vehicles leave the simulation."""
    from sim.run import run
    r = load_run(run("village", 1, 2.0, {"stretch.units": 5}, out_root=tmp_path, quiet=True))
    assert any(t["unit_id"] == "U5" for t in r["truth"])


def test_unit_past_the_road_end_is_refused_clearly(tmp_path):
    from sim.run import run
    with pytest.raises(ValueError, match="past the end of the road"):
        run("village", 1, 1.0, {"stretch.gap_m": 500.0}, out_root=tmp_path, quiet=True)


@pytest.mark.parametrize("overrides", [{}, {"sim.step_s": 0.5, "radar.range_m": 40.0}])
def test_watching_only_near_vehicles_misses_no_crossing(tmp_path, overrides):
    from sim.run import Simulation
    fast = Simulation("village", 1, 3.0, overrides)
    fast.run(tmp_path / "fast")
    slow = Simulation("village", 1, 3.0, overrides)
    slow.watch = None  # reads every vehicle at every step
    slow.run(tmp_path / "slow")
    for name in ("truth.csv", "events.jsonl"):
        assert (tmp_path / "fast" / name).read_text() == (tmp_path / "slow" / name).read_text()


def test_minutes_as_int_or_float_give_the_same_run_id(tmp_path):
    from sim.run import run
    assert run("curve", 1, 1, {}, out_root=tmp_path, quiet=True) == run("curve", 1, 1.0, {}, out_root=tmp_path, quiet=True)


def test_score_matching_counts_wrong_matches():
    def e(unit, t, vid, match="first", src=None, src_t=None):
        return {"kind": "pass", "unit": unit, "t": t, "speed_kmh": 50.0, "vid": vid, "match": match,
                "matched_src": src, "matched_t": src_t, "matched_speed_kmh": 50.0 if src else None}
    s = score_matching({"events": [e("U1", 1.0, "a"), e("U1", 2.0, "b"), e("U2", 19.0, "a", "tag", "U1", 1.0),
                                   e("U2", 20.0, "c", "time", "U1", 2.0), e("U2", 30.0, "d", "ambiguous"),
                                   e("U2", 40.0, "f", "none")]})
    assert s == {"tag_matches": 1, "tag_wrong": 0, "time_matches": 1, "time_wrong": 1, "ambiguous": 1, "no_match": 1}
