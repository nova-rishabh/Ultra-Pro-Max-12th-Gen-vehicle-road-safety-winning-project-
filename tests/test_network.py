"""Real road networks (T03, T11): cutting an OSM way, and what TRD section 5 asks of each road."""

from __future__ import annotations

import json
import math
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from sim.network.build import HERE, ROADS, build, cut, distance_m, edge_shapes, plain_xml, trim
from sim.run import load_scenario, run

LINE = [(31.0, 77.0), (31.0, 77.01), (31.01, 77.01)]  # about 953 m east, then 1112 m north

SHARP_TURN_DEG = 12.0  # change of direction at one point of the line that counts as part of the bend
APPROACH_M = 25.0      # the blind zone reaches at least this far beyond the bend on both sides


@pytest.fixture(scope="module")
def roads() -> dict:
    return tomllib.loads(ROADS.read_text(encoding="utf-8"))


def length(points: list) -> float:
    return sum(distance_m(a, b) for a, b in zip(points, points[1:]))


def heading(a: tuple, b: tuple) -> float:
    return math.atan2((b[1] - a[1]) * math.cos(math.radians(a[0])), b[0] - a[0])


def largest_turn_deg(points: list, within_m: float) -> float:
    """Largest net change of direction between two segments that start within `within_m` of each other."""
    best, along = 0.0, [0.0]
    for a, b in zip(points, points[1:]):
        along.append(along[-1] + distance_m(a, b))
    heads = [heading(a, b) for a, b in zip(points, points[1:])]
    for i in range(len(heads)):
        for j in range(i + 1, len(heads)):
            if along[j] - along[i] <= within_m:
                turn = abs((heads[j] - heads[i] + math.pi) % (2 * math.pi) - math.pi)
                best = max(best, math.degrees(turn))
    return best


def test_cut_starts_at_the_nearest_point_and_has_the_asked_length():
    piece = cut(LINE, (31.0001, 77.005), 1000.0)
    assert piece[0] == pytest.approx((31.0, 77.005), abs=1e-6)
    assert length(piece) == pytest.approx(1000.0, abs=0.1)
    assert (31.0, 77.01) in piece  # keeps the corner


def test_cut_refuses_a_way_that_is_too_short():
    with pytest.raises(ValueError, match="the way ends"):
        cut(LINE, (31.0, 77.005), 5000.0)


def test_cut_refuses_a_start_point_away_from_the_road():
    with pytest.raises(ValueError, match="away from the road"):
        cut(LINE, (77.005, 31.0), 1000.0)  # lat and lon swapped


def net_lanes(net: Path) -> dict[str, tuple[float, list[tuple[float, float]]]]:
    """Lane id -> (length, points in metres) from a SUMO network file."""
    return {lane.get("id"): (float(lane.get("length")),
                             [tuple(map(float, p.split(","))) for p in lane.get("shape").split()])
            for lane in ET.parse(net).getroot().iter("lane")}


@pytest.mark.parametrize("name", ["village", "curve"])
def test_committed_network_matches_roads_toml(roads, tmp_path, name):
    """Fails when roads.toml or build.py changed and the network wasn't rebuilt."""
    fresh, committed = (net_lanes(p) for p in (build(name, roads[name], tmp_path), HERE / f"{name}.net.xml"))
    assert fresh.keys() == committed.keys()
    for lane, (size, points) in fresh.items():
        assert committed[lane][0] == pytest.approx(size, abs=0.1)
        assert committed[lane][1] == [pytest.approx(p, abs=0.1) for p in points]


def side(line: list, point: tuple) -> float:
    """Positive when `point` (x, y) is to the right of the line's overall direction."""
    (ax, ay), (bx, by) = line[0], line[-1]
    return (by - ay) * (point[0] - ax) - (bx - ax) * (point[1] - ay)


def test_traffic_keeps_left():
    village, curve = (net_lanes(HERE / f"{n}.net.xml") for n in ("village", "curve"))
    main, opp = village["main_0"][1], village["opp_0"][1]
    assert side(main, opp[len(opp) // 2]) > side(main, main[len(main) // 2])  # opposite carriageway on the right
    assert main[-1][0] > main[0][0] and main[-1][1] < main[0][1]  # the watched side runs south-east
    east, west = curve["east_0"][1], curve["west_0"][1]
    assert side(east[:2], west[-1]) > 0


def test_edges_of_one_undivided_road_share_their_end_nodes(roads):
    shapes = edge_shapes(roads["curve"])
    assert shapes["west"] == shapes["east"][::-1]
    nodes, _ = plain_xml(roads["curve"], shapes)
    assert nodes.count("<node ") == 2


def test_curve_turns_60_degrees_within_150_m_inside_the_blind_zone(roads):
    east, scen = edge_shapes(roads["curve"])["east"], load_scenario("curve")
    assert largest_turn_deg(east, 150.0) >= 60
    at = [0.0]
    for a, b in zip(east, east[1:]):
        at.append(at[-1] + distance_m(a, b))
    heads = [math.degrees(heading(a, b)) for a, b in zip(east, east[1:])]
    sharp = [at[i + 1] for i in range(len(heads) - 1)
             if abs((heads[i + 1] - heads[i] + 180) % 360 - 180) > SHARP_TURN_DEG]
    assert scen["blind_start_m"] + APPROACH_M <= min(sharp) and max(sharp) <= scen["blind_end_m"] - APPROACH_M


def test_village_is_a_divided_road_of_1_to_1_5_km(roads):
    main, opp = (edge_shapes(roads["village"])[e] for e in ("main", "opp"))
    assert 1000 <= length(main) <= 1500
    assert abs(heading(main[0], main[-1]) - heading(opp[-1], opp[0])) < 0.1  # opposite ways, same line
    assert 5 < min(distance_m(main[-1], p) for p in opp) < 60


def test_trim_keeps_only_the_used_ways_and_no_user_names(roads, tmp_path):
    export = tmp_path / "export.osm"
    export.write_text(
        '<osm><node id="1" lat="31" lon="77" user="someone" uid="5"/><node id="2" lat="31.1" lon="77"/>'
        '<node id="9" lat="1" lon="1"/><way id="42095347" user="someone"><nd ref="1"/><nd ref="2"/>'
        '<tag k="highway" v="trunk"/></way><way id="7"><nd ref="9"/></way></osm>', encoding="utf-8")
    out = trim(export, roads["curve"], tmp_path / "out.osm")
    root = ET.parse(out).getroot()
    assert [w.get("id") for w in root.iter("way")] == ["42095347"]
    assert [n.get("id") for n in root.iter("node")] == ["1", "2"]
    assert "someone" not in out.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["village", "curve"])
def test_committed_files_hold_no_user_names_or_local_paths(name):
    assert "user=" not in (HERE / f"{name}.osm").read_text(encoding="utf-8")
    net = (HERE / f"{name}.net.xml").read_text(encoding="utf-8")
    assert "generated on" not in net and "node-files" not in net


def test_run_records_where_the_units_are_on_the_map(roads, tmp_path: Path):
    meta = json.loads((run("village", 1, 0.5, {}, out_root=tmp_path, quiet=True) / "run.json").read_text())
    assert meta["placeholder_network"] is False and meta["road"] == roads["village"]["road"]
    units = [(u["lat"], u["lon"]) for u in meta["units"]]
    assert distance_m(units[0], units[1]) == pytest.approx(250.0, abs=5.0)
    main = edge_shapes(roads["village"])["main"]
    assert all(min(distance_m(u, p) for p in main) < 150 for u in units)
