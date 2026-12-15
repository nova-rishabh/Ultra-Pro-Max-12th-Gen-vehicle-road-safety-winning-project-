"""Build the two SUMO networks used until the real roads are chosen (task T03).

python sim/network/build.py  ->  sim/network/{curve,village}.net.xml

These are PLACEHOLDER geometries with the shape TRD section 5 asks for (a two-lane road with a
90-degree blind curve; a 1.25 km divided road through a village). When T03 picks the real roads,
replace them with OSM builds (commands in sim/network/README.md) and update
sim/scenarios/curve.toml and village.toml. sim/run.py prints a warning while a placeholder
network is in use.
"""

from __future__ import annotations

import math
import subprocess
import sys
import tempfile
from pathlib import Path

import sumo

HERE = Path(__file__).resolve().parent
NETCONVERT = Path(sumo.SUMO_HOME) / "bin" / "netconvert"
FAST_EDGE_SPEED_MS = 27.78  # edge limit set high so each vehicle's own max speed decides
ARC_POINTS = 12


def _arc(cx: float, cy: float, r: float, a0: float, a1: float) -> list[tuple[float, float]]:
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / ARC_POINTS),
             cy + r * math.sin(a0 + (a1 - a0) * i / ARC_POINTS)) for i in range(ARC_POINTS + 1)]


def _shape(points: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)


def curve_files() -> tuple[str, str]:
    """Two-lane undivided road: 300 m straight, 90-degree bend of radius 60 m, 300 m straight."""
    pts = [(0.0, 0.0)] + _arc(300.0, 60.0, 60.0, -math.pi / 2, 0.0) + [(360.0, 360.0)]
    nodes = ('<nodes>\n  <node id="W" x="0" y="0"/>\n  <node id="E" x="360" y="360"/>\n</nodes>\n')
    edges = ('<edges>\n'
             f'  <edge id="east" from="W" to="E" numLanes="1" speed="{FAST_EDGE_SPEED_MS}" '
             f'spreadType="right" shape="{_shape(pts)}"/>\n'
             f'  <edge id="west" from="E" to="W" numLanes="1" speed="{FAST_EDGE_SPEED_MS}" '
             f'spreadType="right" shape="{_shape(pts[::-1])}"/>\n'
             '</edges>\n')
    return nodes, edges


def village_files() -> tuple[str, str]:
    """Divided four-lane road, 1250 m: two lanes each way on separate one-way edges."""
    nodes = ('<nodes>\n  <node id="A" x="0" y="0"/>\n  <node id="B" x="1250" y="0"/>\n</nodes>\n')
    edges = ('<edges>\n'
             f'  <edge id="main" from="A" to="B" numLanes="2" speed="{FAST_EDGE_SPEED_MS}"/>\n'
             f'  <edge id="opp" from="B" to="A" numLanes="2" speed="{FAST_EDGE_SPEED_MS}"/>\n'
             '</edges>\n')
    return nodes, edges


def build(name: str, nodes: str, edges: str) -> Path:
    out = HERE / f"{name}.net.xml"
    with tempfile.TemporaryDirectory() as tmp:
        nod, edg = Path(tmp) / "n.nod.xml", Path(tmp) / "e.edg.xml"
        nod.write_text(nodes, encoding="utf-8")
        edg.write_text(edges, encoding="utf-8")
        subprocess.run([str(NETCONVERT), "--node-files", str(nod), "--edge-files", str(edg),
                        "--no-turnarounds", "true", "--output-file", str(out)], check=True)
    return out


def main() -> int:
    for name, files in (("curve", curve_files()), ("village", village_files())):
        print("wrote", build(name, *files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
