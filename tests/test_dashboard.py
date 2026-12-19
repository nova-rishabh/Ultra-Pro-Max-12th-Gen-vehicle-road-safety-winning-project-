"""Dashboard (T24): loaders in dashboard/data.py and a smoke test of every page with and without data."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from dashboard import data

APP = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
PAGES = ["Crossing replay", "Recheck", "Radio load", "Bench test", "Blind bend", "Blind bend run", "Map"]
LIMIT = 40.0


def _write_run(root: Path, run_id: str, meta: dict, events: list[dict], *,
               encounters: str | None = None, inbox: list[dict] | None = None) -> Path:
    d = root / run_id
    d.mkdir(parents=True)
    (d / "run.json").write_text(json.dumps({"run_id": run_id, **meta}), encoding="utf-8")
    (d / "events.jsonl").write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
    (d / "authority_inbox.jsonl").write_text(
        "\n".join(json.dumps(r) for r in inbox or []), encoding="utf-8")
    (d / "truth.csv").write_text("vehicle_id,unit_id,t_cross,true_speed_kmh\n", encoding="utf-8")
    if encounters is not None:
        (d / "encounters.csv").write_text(encounters, encoding="utf-8")
    return d


def _pass(unit: str, t: float, speed: float, warned: bool, src: str | None = None,
          src_t: float | None = None, match: str = "first", src_speed: float | None = None) -> dict:
    return {"t": t, "kind": "pass", "unit": unit, "speed_kmh": speed, "direction": 1, "tagged": True,
            "over_limit": speed > LIMIT, "warned": warned, "match": match, "vid": "v",
            "matched_src": src, "matched_t": src_t, "matched_speed_kmh": src_speed}


VILLAGE_META = {
    "scenario": "village", "seed": 1, "minutes": 1, "limit_kmh": LIMIT,
    "placeholder_traffic": True, "placeholder_network": True, "blind_zone": None,
    "units": [{"unit_id": u, "role": "stretch", "position_m": p, "is_gateway": u == "U3"}
              for u, p in (("U1", 250.0), ("U2", 500.0), ("U3", 750.0))],
}
CURVE_META = {
    "scenario": "curve", "seed": 1, "minutes": 1, "limit_kmh": LIMIT,
    "placeholder_traffic": False, "placeholder_network": False, "blind_zone": [270.0, 424.0],
    "units": [{"unit_id": "CA", "role": "curve", "position_m": 270.0, "is_gateway": False},
              {"unit_id": "CB", "role": "curve", "position_m": 424.0, "is_gateway": False}],
}
VILLAGE_EVENTS = [
    # Three warned at U1: one slows at U2, one stays fast at U2, one is never matched.
    _pass("U1", 10.0, 60.0, True),
    _pass("U1", 20.0, 55.0, True),
    _pass("U1", 30.0, 52.0, True),
    _pass("U1", 40.0, 35.0, False),
    _pass("U2", 28.0, 38.0, False, "U1", 10.0, "tag", 60.0),
    _pass("U2", 38.0, 54.0, True, "U1", 20.0, "time", 55.0),
    _pass("U3", 56.0, 50.0, True, "U2", 38.0, "tag", 54.0),
    {"t": 56.5, "kind": "violation", "unit": "U3", "record_id": "U3-R1", "units": ["U1", "U2", "U3"],
     "times": [20.0, 38.0, 56.0], "speeds": [55.0, 54.0, 50.0]},
    {"t": 20.0, "kind": "radio", "unit": "U1", "msg_id": "U1:1", "src": "U1", "dst": "U2",
     "payload": "PassReport", "sent_t": 20.0, "delivered_t": None},
]


@pytest.fixture
def dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    runs, results = tmp_path / "sim" / "out", tmp_path / "results"
    monkeypatch.setattr(data, "RUNS_DIR", runs)
    monkeypatch.setattr(data, "RESULTS_DIR", results)
    return runs, results


@pytest.fixture
def filled(dirs: tuple[Path, Path]) -> tuple[Path, Path]:
    runs, results = dirs
    _write_run(runs, "village-1-aaaa", VILLAGE_META, VILLAGE_EVENTS,
               inbox=[{"kind": "violation", "record_id": "U3-R1", "t_received": 56.5,
                       "units": ["U1", "U2", "U3"], "speeds": [55.0, 54.0, 50.0], "tag_hash": "ab12"}])
    _write_run(runs, "curve-1-aaaa", CURVE_META, [
        {"t": 5.0, "kind": "detection", "unit": "CB", "speed_kmh": 40.0, "eta_s": 6.0, "dst": "CA"},
        {"t": 5.0, "kind": "sign", "unit": "CA", "text": "Vehicle coming, 40 km/h", "until_t": 20.0,
         "cause": "detection:CB", "vid": None},
    ], encounters=("vid_a,vid_b,t_overlap_start,t_overlap_end,warned_units_a,warned_units_b,dist_a_m,dist_b_m\n"
                   "a,b,10,12,True,False,70,300\nc,d,30,33,True,True,60,90\n"))
    results.mkdir(parents=True)
    pd.DataFrame({"loss": [0.0, 0.1], "seed": [1, 1], "delivered": [3, 2], "placeholder": [True, True]}
                 ).to_csv(results / "offline.csv", index=False)
    pd.DataFrame({"x": [1], "placeholder": [False]}).to_csv(results / "clean.csv", index=False)
    return dirs


# ---------------------------------------------------------------- loaders

def test_missing_folders_give_empty_lists(dirs: tuple[Path, Path]) -> None:
    assert data.list_runs() == []
    assert data.list_results() == []
    assert data.load_result("nope").empty


def test_list_runs_filters_by_scenario_and_skips_incomplete(filled: tuple[Path, Path]) -> None:
    runs, _ = filled
    (runs / "village-9-broken").mkdir()
    assert data.list_runs(scenario="village") == ["village-1-aaaa"]
    assert set(data.list_runs()) == {"village-1-aaaa", "curve-1-aaaa"}


def test_village_per_sign_counts_warned_matched_and_slowed(filled: tuple[Path, Path]) -> None:
    table = data.village_per_sign(data.load_run(data.RUNS_DIR / "village-1-aaaa")).set_index("unit")
    u1 = table.loc["U1"]
    assert (u1.passes, u1.warned, u1.matched_next, u1.unmatched_next, u1.slowed) == (4, 3, 2, 1, 1)
    assert u1.share_slowed == pytest.approx(0.5)
    assert table.loc["U2"].matched_next == 1 and table.loc["U2"].slowed == 0
    assert pd.isna(table.loc["U3"].matched_next)  # last unit has no next unit


def test_village_per_sign_tells_apart_vehicles_measured_at_the_same_moment(dirs: tuple[Path, Path]) -> None:
    runs, _ = dirs
    slowed = {**_pass("U2", 30.0, 38.0, False, "U1", 10.0, "tag"), "matched_speed_kmh": 60.0}
    _write_run(runs, "village-1-pair", VILLAGE_META,
               [_pass("U1", 10.0, 60.0, True), _pass("U1", 10.0, 52.0, True), slowed])
    u1 = data.village_per_sign(data.load_run(data.RUNS_DIR / "village-1-pair")).set_index("unit").loc["U1"]
    assert (u1.warned, u1.matched_next, u1.unmatched_next, u1.slowed) == (2, 1, 1, 1)


def test_curve_encounters_marks_both_warned(filled: tuple[Path, Path]) -> None:
    enc = data.curve_encounters(data.load_run(data.RUNS_DIR / "curve-1-aaaa"))
    assert list(enc["both_warned"]) == [False, True]
    assert enc["warned_units_a"].dtype == bool


def test_curve_encounters_give_each_encounter_the_worse_drivers_outcome(dirs: tuple[Path, Path]) -> None:
    runs, _ = dirs
    _write_run(runs, "curve-1-bbbb", CURVE_META, [], encounters=(
        "vid_a,vid_b,t_overlap_start,t_overlap_end,warned_units_a,warned_units_b,late_units_a,late_units_b,dist_a_m,dist_b_m\n"
        "a,b,1,2,True,True,False,False,50,60\n"     # both in time
        "c,d,3,4,True,False,False,True,50,60\n"     # d warned, but late
        "e,f,5,6,False,False,True,False,50,60\n"))  # e late, f never warned
    enc = data.curve_encounters(data.load_run(runs / "curve-1-bbbb"))
    assert list(enc["outcome"]) == [data.OUTCOME_IN_TIME, data.OUTCOME_LATE, data.OUTCOME_MISSED]


def test_run_placeholder_flag(filled: tuple[Path, Path]) -> None:
    assert data.load_run(data.RUNS_DIR / "village-1-aaaa").placeholder
    assert not data.load_run(data.RUNS_DIR / "curve-1-aaaa").placeholder


def test_is_placeholder_reads_result_rows(filled: tuple[Path, Path]) -> None:
    assert data.is_placeholder(data.load_result("offline"))
    assert not data.is_placeholder(data.load_result("clean"))
    assert not data.is_placeholder(pd.DataFrame({"x": [1]}))


def test_units_table_joins_both_roads(filled: tuple[Path, Path]) -> None:
    runs = [data.load_run(data.RUNS_DIR / r) for r in data.list_runs()]
    units = data.units_table(runs)
    assert set(units["scenario"]) == {"village", "curve"}
    assert len(units) == 5


def test_road_paths_lists_only_roads_with_a_map_position(dirs: tuple[Path, Path]) -> None:
    runs, _ = dirs
    _write_run(runs, "village-1-geo", {**VILLAGE_META, "road": "NH-1", "road_shape": [[31.0, 77.0], [31.1, 77.1]]}, [])
    _write_run(runs, "curve-1-nogeo", CURVE_META, [])
    paths = data.road_paths([data.load_run(data.RUNS_DIR / r) for r in data.list_runs()])
    assert list(paths["road"]) == ["NH-1"]
    assert paths["path"][0] == [[77.0, 31.0], [77.1, 31.1]]


def test_map_page_draws_georeferenced_roads(dirs: tuple[Path, Path]) -> None:
    runs, _ = dirs
    units = [{**u, "lat": 31.0 + i / 1000, "lon": 77.0} for i, u in enumerate(VILLAGE_META["units"])]
    _write_run(runs, "village-1-geo", {**VILLAGE_META, "units": units, "road": "NH-1",
                                       "road_shape": [[31.0, 77.0], [31.1, 77.1]]}, VILLAGE_EVENTS)
    at = _page("Map")
    assert not at.exception
    assert any("NH-1" in m.value for m in at.markdown)


def test_map_page_copes_with_units_that_have_no_position(dirs: tuple[Path, Path]) -> None:
    runs, _ = dirs
    _write_run(runs, "village-1-geo", {**VILLAGE_META, "road": "NH-1",
                                       "road_shape": [[31.0, 77.0], [31.1, 77.1]]}, VILLAGE_EVENTS)
    assert not _page("Map").exception


def test_dashboard_ignores_sweep_runs(filled: tuple[Path, Path]) -> None:
    runs, _ = filled
    _write_run(runs / "sweeps", "village-9-sweep", VILLAGE_META, VILLAGE_EVENTS)
    assert data.list_runs(scenario="village") == ["village-1-aaaa"]


# ---------------------------------------------------------------- pages (Streamlit AppTest)

def _page(name: str):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=30)
    at.run()
    at.sidebar.radio[0].set_value(name).run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_pages_show_a_hint_when_there_is_no_data(dirs: tuple[Path, Path], page: str) -> None:
    at = _page(page)
    assert not at.exception
    assert any(c.value.startswith("python ") for c in at.code)


@pytest.mark.parametrize("page", PAGES)
def test_pages_render_with_data(filled: tuple[Path, Path], page: str) -> None:
    at = _page(page)
    assert not at.exception


def test_placeholder_results_are_labelled(filled: tuple[Path, Path]) -> None:
    _, results = filled
    pd.DataFrame({"sign": ["never", "always"], "driver_response": [0.0, 0.3], "share_over": [0.8, 0.5],
                  "placeholder": [True, True]}).to_csv(results / "crossing.csv", index=False)
    at = _page("Crossing replay")
    assert any("PLACEHOLDER" in m.value for m in at.markdown)
    assert any("radar sign on, 50%" in m.value for m in at.markdown)


# ---------------------------------------------------------------- result pages (FINAL_PLAN S4)

def test_crossing_answer_reads_the_central_driver_response(dirs: tuple[Path, Path]) -> None:
    rows = pd.DataFrame({"sign": ["never", "never", "always", "always", "always"],
                         "driver_response": [0.0, 0.0, 0.3, 0.3, 0.5],
                         "share_over": [0.8, 0.7, 0.5, 0.6, 0.1]})
    assert data.crossing_answer(rows, central=0.3) == (
        "With the radar sign on, 55% of vehicles crossed above the limit, against 75% with the posted limit only.")


def test_recheck_answer_compares_windows(dirs: tuple[Path, Path]) -> None:
    rows = pd.DataFrame({"sign_on": [True, False, True, False], "share_over": [0.5, 0.8, 0.6, 0.7]})
    assert data.recheck_answer(rows) == (
        "At the crossing, 55% of vehicles were above the limit in sign-on windows and 75% in sign-off windows.")


def test_result_pages_render_with_their_csvs(dirs: tuple[Path, Path]) -> None:
    _, results = dirs
    results.mkdir(parents=True)
    modes = ["one channel, first come first served", "priorities", "priorities + 3 channels",
             "position beacons 10 Hz, first come first served", "position beacons 10 Hz + priorities",
             "position beacons 10 Hz + priorities + 3 channels"]
    pd.DataFrame([{"vehicles": n, "mode": m, "seed": 1, "priority": p, "sent": 10, "delivered": 9, "delivery": 0.9,
                   "median_delay_ms": 3.0, "p95_delay_ms": 9.0}
                  for n in (50, 500) for m in modes for p in ("highest", "low")]).to_csv(results / "radio_load.csv", index=False)
    pd.DataFrame({"sf": [7, 8], "bw_khz": [125, 125], "payload_bytes": [16, 16], "airtime_ms": [51.5, 92.7],
                  "duty_cycle": [0.01, 0.01], "alerts_per_hour": [699, 388]}).to_csv(results / "lora_budget.csv", index=False)
    pd.DataFrame({"seed": [1, 1], "sign_on": [True, False], "share_over": [0.5, 0.8], "mean_kmh": [43.0, 47.0],
                  "confident": [10, 12], "ambiguous": [5, 4], "unmatched": [2, 1], "wrong_matches": [3, 1],
                  "placeholder": [True, True]}).to_csv(results / "recheck.csv", index=False)
    pd.DataFrame({"radar_range_m": [70.0, 150.0], "seed": [1, 1], "share_units": [0.6, 0.9],
                  "placeholder": [True, True]}).to_csv(results / "bend.csv", index=False)
    for page in ("Radio load", "Recheck", "Blind bend"):
        at = _page(page)
        assert not at.exception, page


def test_radio_answer_says_under_a_tenth_of_a_percent_instead_of_zero() -> None:
    rows = pd.DataFrame([
        {"vehicles": 500, "priority": "highest", "mode": "priorities", "delivery": 0.8481},
        {"vehicles": 500, "priority": "highest", "mode": "position beacons 10 Hz, first come first served",
         "delivery": 0.0007},
    ])
    answer = data.radio_answer(rows)
    assert "85% of Highest-priority alerts" in answer
    assert "under 0.1% do" in answer


def test_results_pct_keeps_tiny_shares_visible() -> None:
    from dashboard import results_view
    assert results_view.pct(0.00068) == "under 0.1%"
    assert results_view.pct(0.006) == "0.6%"
    assert results_view.pct(0.8481) == "85%"
