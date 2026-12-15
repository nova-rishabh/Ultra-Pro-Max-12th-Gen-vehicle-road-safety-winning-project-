"""Traffic for a run: arrivals per class from sim/scenarios/traffic.toml and the SUMO route file.

Arrivals are a Poisson process per class and route; each vehicle's own maximum speed is drawn
from its class's speed distribution (TRD section 5, Traffic).
"""

from __future__ import annotations

import tomllib
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from numpy.random import Generator

TRAFFIC_FILE = Path(__file__).resolve().parent / "scenarios" / "traffic.toml"
MIN_SPEED_FRACTION = 0.5  # a drawn speed is never below half its class mean (cuts the normal tail)

# SUMO vehicle types. Auto-rickshaws run as passenger cars with their own speeds (we don't
# claim SUMO models autos well). Lengths are SUMO's defaults for each class.
VTYPES = {
    "motorcycle": 'vClass="motorcycle" length="2.2" width="0.9" minGap="1.5"',
    "passenger": 'vClass="passenger" length="5.0"',
    "auto": 'vClass="passenger" length="3.2" width="1.4"',
    "truck": 'vClass="truck" length="7.1"',
    "bus": 'vClass="bus" length="12.0"',
}


@dataclass(frozen=True)
class Arrival:
    t: float
    route: str
    direction: int
    vclass: str
    speed_kmh: float


def load_traffic(scenario: str, path: Path = TRAFFIC_FILE) -> dict[str, Any]:
    with open(path, "rb") as f:
        data = tomllib.load(f)
    if scenario not in data:
        raise KeyError(f"No traffic for scenario {scenario!r} in {path}")
    return {"source": data.get("source", "placeholder"), **data[scenario]}


def schedule(traffic: dict[str, Any], routes: list[dict[str, Any]], minutes: float,
             rng: Generator, volume_factor: float = 1.0) -> list[Arrival]:
    horizon = minutes * 60.0
    arrivals = []
    for route in routes:
        for vclass, base_per_hour in traffic["volume_per_hour"].items():
            per_hour = base_per_hour * volume_factor
            if per_hour <= 0:
                continue
            speed = traffic["speed_kmh"][vclass]
            t = float(rng.exponential(3600.0 / per_hour))
            while t < horizon:
                v = max(float(rng.normal(speed["mean"], speed["sd"])), MIN_SPEED_FRACTION * speed["mean"])
                arrivals.append(Arrival(round(t, 1), route["id"], route["direction"], vclass, v))
                t += float(rng.exponential(3600.0 / per_hour))
    arrivals.sort(key=lambda a: (a.t, a.route, a.vclass))
    return arrivals


def write_route_file(path: Path, routes: list[dict[str, Any]]) -> Path:
    lines = ["<routes>"]
    lines += [f'  <vType id="{vid}" {attrs} speedFactor="1" sigma="0.5"/>' for vid, attrs in VTYPES.items()]
    lines += [f'  <route id="{r["id"]}" edges="{" ".join(r["edges"])}"/>' for r in routes]
    lines.append("</routes>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def import_libsumo() -> Any:
    """libsumo prints a harmless pyarrow version warning on import (docs/TRD.md section 11)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import libsumo  # noqa: PLC0415
    return libsumo
