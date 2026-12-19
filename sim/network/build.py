"""Build the two SUMO networks from real OpenStreetMap roads (tasks T03 and T11).

python sim/network/build.py                          ->  sim/network/{curve,village}.net.xml
python sim/network/build.py --trim export.osm village  ->  sim/network/village.osm

sim/network/roads.toml says which OSM way each edge follows and where it starts. The edge takes the
way's real shape, cut to the stretch, and keeps its place on the map. Side roads, buildings and
gradients are left out. Commands, sources and how to swap a road: sim/network/README.md.
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROADS = HERE / "roads.toml"
FAST_EDGE_SPEED_MS = 27.78  # edge limit set high so each vehicle's own max speed decides
EARTH_RADIUS_M = 6371008.8
MAX_START_OFFSET_M = 20.0  # a start point further from the road than this is a mistake in roads.toml
LatLon = tuple[float, float]



def netconvert() -> Path:
    """SUMO's netconvert from the pip package. Imported here so the pure helpers load without SUMO."""
    import sumo  # noqa: PLC0415

    return Path(sumo.SUMO_HOME) / "bin" / "netconvert"


def distance_m(a: LatLon, b: LatLon) -> float:
    """Ground distance between two nearby points (equirectangular; exact enough over a few km)."""
    dy = math.radians(b[0] - a[0])
    dx = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return EARTH_RADIUS_M * math.hypot(dx, dy)


def read_way(osm_file: Path, way_id: int) -> list[LatLon]:
    """The way's points as (lat, lon), in the order it is drawn."""
    root = ET.parse(osm_file).getroot()
    way = root.find(f"way[@id='{way_id}']")
    if way is None:
        raise ValueError(f"way {way_id} is not in {osm_file.name}")
    nodes = {n.get("id"): (float(n.get("lat", "nan")), float(n.get("lon", "nan")))
             for n in root.iter("node")}
    return [nodes[nd.get("ref")] for nd in way.iter("nd")]


def _nearest_on_line(points: list[LatLon], target: LatLon) -> tuple[int, LatLon]:
    """Index of the segment passing nearest to `target`, and the nearest point on it."""
    k = math.cos(math.radians(target[0]))
    best = (math.inf, 0, points[0])
    for i, (a, b) in enumerate(zip(points, points[1:])):
        ax, ay, bx, by = a[1] * k, a[0], b[1] * k, b[0]
        length2 = (bx - ax) ** 2 + (by - ay) ** 2
        f = 0.0 if length2 == 0 else ((target[1] * k - ax) * (bx - ax) + (target[0] - ay) * (by - ay)) / length2
        f = min(1.0, max(0.0, f))
        p = (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))
        d = distance_m(p, target)
        if d < best[0]:
            best = (d, i, p)
    return best[1], best[2]


def cut(points: list[LatLon], start: LatLon, length_m: float) -> list[LatLon]:
    """The part of the line that begins nearest `start` and runs `length_m` along it."""
    i, first = _nearest_on_line(points, start)
    if distance_m(first, start) > MAX_START_OFFSET_M:
        raise ValueError(f"the start point is {distance_m(first, start):.0f} m away from the road")
    out, left = [first], length_m
    for b in points[i + 1:]:
        a, d = out[-1], distance_m(out[-1], b)
        if d >= left:
            f = left / d
            return out + [(a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))]
        if d > 0:
            out, left = out + [b], left - d
    raise ValueError(f"the way ends {left:.0f} m before the stretch does")


def edge_shapes(road: dict[str, Any], folder: Path = HERE) -> dict[str, list[LatLon]]:
    """Every edge's shape, read from the road's OSM file."""
    own = {name: cut(read_way(folder / road["osm"], e["way"]), tuple(e["start"]), road["length_m"])
           for name, e in road["edges"].items() if "way" in e}
    reverse = {name: own[e["reverse_of"]][::-1] for name, e in road["edges"].items() if "reverse_of" in e}
    return {**own, **reverse}


def plain_xml(road: dict[str, Any], shapes: dict[str, list[LatLon]]) -> tuple[str, str]:
    """SUMO node and edge files with lon,lat coordinates. Edges sharing an end point share a node."""
    ids: dict[LatLon, str] = {}
    for pts in shapes.values():
        for p in (pts[0], pts[-1]):
            ids.setdefault(p, f"N{len(ids)}")
    nodes = "".join(f'  <node id="{i}" x="{lon:.7f}" y="{lat:.7f}"/>\n' for (lat, lon), i in ids.items())
    # An OSM line is the middle of its own carriageway, or of the whole road where both ways share it.
    spread = "right" if any("reverse_of" in e for e in road["edges"].values()) else "center"
    edges = "".join(
        f'  <edge id="{name}" from="{ids[pts[0]]}" to="{ids[pts[-1]]}" '
        f'numLanes="{road["edges"][name]["lanes"]}" speed="{FAST_EDGE_SPEED_MS}" spreadType="{spread}" '
        f'shape="{" ".join(f"{lon:.7f},{lat:.7f}" for lat, lon in pts)}"/>\n'
        for name, pts in shapes.items())
    return f"<nodes>\n{nodes}</nodes>\n", f"<edges>\n{edges}</edges>\n"


def build(name: str, road: dict[str, Any], out_dir: Path = HERE) -> Path:
    nodes, edges = plain_xml(road, edge_shapes(road))
    out = out_dir / f"{name}.net.xml"
    with tempfile.TemporaryDirectory() as tmp:
        nod, edg = Path(tmp) / "n.nod.xml", Path(tmp) / "e.edg.xml"
        nod.write_text(nodes, encoding="utf-8")
        edg.write_text(edges, encoding="utf-8")
        subprocess.run([str(netconvert()), "--node-files", str(nod), "--edge-files", str(edg),
                        "--proj.utm", "true", "--lefthand", "true", "--no-turnarounds", "true",
                        "--output-file", str(out)], check=True)
    text = out.read_text(encoding="utf-8")  # netconvert's header has a timestamp and this machine's paths
    out.write_text(re.sub(r"<!-- generated on .*?-->\n*", "", text, count=1, flags=re.S),
                   encoding="utf-8", newline="\n")
    return out


def trim(export: Path, road: dict[str, Any], out: Path) -> Path:
    """Keep only the ways roads.toml uses, without the mappers' user names."""
    root = ET.parse(export).getroot()
    wanted = {str(e["way"]) for e in road["edges"].values() if "way" in e}
    ways = [w for w in root.iter("way") if w.get("id") in wanted]
    missing = wanted - {w.get("id") for w in ways}
    if missing:
        raise ValueError(f"ways {sorted(missing)} are not in {export}")
    refs = {nd.get("ref") for w in ways for nd in w.iter("nd")}
    kept = ET.Element("osm", {"version": "0.6", "copyright": "OpenStreetMap contributors",
                              "license": "http://opendatacommons.org/licenses/odbl/1-0/"})
    for el in [n for n in root.iter("node") if n.get("id") in refs] + ways:
        attrs = {k: v for k, v in el.attrib.items() if k not in ("user", "uid", "changeset", "visible")}
        copy = ET.SubElement(kept, el.tag, attrs)
        copy.extend(list(el) if el.tag == "way" else [])
    ET.indent(kept)
    ET.ElementTree(kept).write(out, encoding="utf-8", xml_declaration=True)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build the SUMO networks from the roads in roads.toml.")
    p.add_argument("--trim", nargs=2, metavar=("EXPORT_OSM", "SCENARIO"),
                   help="first cut an openstreetmap.org export down to the ways roads.toml uses")
    args = p.parse_args(argv)
    roads = tomllib.loads(ROADS.read_text(encoding="utf-8"))
    if args.trim:
        export, name = args.trim
        print("wrote", trim(Path(export), roads[name], HERE / roads[name]["osm"]))
        return 0
    for name, road in roads.items():
        print("wrote", build(name, road), "-", road["road"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
