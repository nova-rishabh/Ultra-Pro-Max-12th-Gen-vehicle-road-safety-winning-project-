"""The idea presentation's simulation runs (pages 5 to 8), replayed on a straight road.

No SUMO: a few scripted cars, 0.1 s steps, and the same velink rules and sim.relay.RelayRun as
the village run. The positions are chosen so each run shows the times the presentation gives;
tests/test_deck.py holds the code to them. Run `python sim/deck.py all` to write
sim/out/deck/<name>.json for the dashboard and the notebook.
"""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import closing
from dataclasses import dataclass
from math import inf
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sim.relay import RelayRun  # noqa: E402
from sim.sensors import VehicleState  # noqa: E402
from velink.config import load_config  # noqa: E402
from velink.roadside import RoadsideZone  # noqa: E402

STEP_S = 0.1
OUT_DIR = ROOT / "sim" / "out" / "deck"
CAR_A = ((0.0, 58.0), (10.0, 56.0), (20.0, 54.0))  # deck pages 5 to 7: 58, then 56, then 54 km/h


@dataclass(frozen=True)
class Car:
    """`speeds` is ((from time s, km/h), ...). `radio` is builtin, addon or none. The car joins the
    road at `enter_s` (from a side road) and leaves it at `exit_m`."""
    vid: str
    x0: float
    speeds: tuple[tuple[float, float], ...]
    radio: str = "builtin"
    enter_s: float = 0.0
    exit_m: float = inf

    def speed(self, t: float) -> float:
        return [kmh for t0, kmh in self.speeds if t0 <= t + 1e-9][-1]

    def pos(self, t: float) -> float:
        x = self.x0
        times = [t0 for t0, _ in self.speeds[1:]] + [inf]
        for (t0, kmh), t1 in zip(self.speeds, times):
            start, end = max(t0, self.enter_s), min(t, t1)
            if end > start:
                x += kmh / 3.6 * (end - start)
        return x


@dataclass(frozen=True)
class DeckRun:
    name: str
    page: int
    title: str
    cars: tuple[Car, ...]
    seconds: float
    toll_m: float = inf
    roadside: tuple[RoadsideZone, ...] = ()
    overrides: tuple[tuple[str, object], ...] = ()


# Main relay run (page 6): B takes the first copy at 00:23 and reaches the reader at 00:50.
# D, E and F join from side roads; F leaves before the toll and A turns off before it.
_RELAY_CARS = (
    Car("A", 0.0, CAR_A, exit_m=900.0),
    Car("B", 402.9, ((0.0, 40.0),)),
    Car("D", 500.0, ((0.0, 36.0),), enter_s=28.0),
    Car("E", 560.0, ((0.0, 30.0),), enter_s=35.0),
    Car("F", 650.0, ((0.0, 36.0),), enter_s=40.0, exit_m=800.0),
)
# Two-hop run (page 6): only C can reach the reader. B passes A-001 to C at 00:37; C arrives at 00:45.
_TWO_HOP_CARS = (
    Car("A", 0.0, CAR_A, exit_m=900.0),
    Car("B", 402.9, ((0.0, 40.0),), exit_m=1000.0),
    Car("C", 803.33, ((0.0, 30.0),)),
)
_TWO_HOP_TOLL = 1178.3
_R1_R2 = (RoadsideZone("R1", -100.0, 450.0), RoadsideZone("R2", 450.0, 1000.0))


def _with(cars: tuple[Car, ...], vid: str, **changes) -> tuple[Car, ...]:
    return tuple(Car(**{**c.__dict__, **changes}) if c.vid == vid else c for c in cars)


RUNS: dict[str, DeckRun] = {r.name: r for r in (
    DeckRun("speed_demo", 5, "Car A gets a second warning", (Car("A", 0.0, CAR_A[:2]),), 10.0),
    DeckRun("relay", 6, "Three deliveries, one review", _RELAY_CARS, 90.0, toll_m=958.4),
    DeckRun("relay_two_hop", 6, "Two hops: B passes A-001 to C", _TWO_HOP_CARS, 60.0, toll_m=_TWO_HOP_TOLL),
    DeckRun("relay_no_forwarding", 6, "Forwarding off: no report reaches the reader", _TWO_HOP_CARS, 60.0,
            toll_m=_TWO_HOP_TOLL, overrides=(("relay.forwarding", False),)),
    DeckRun("relay_short_contact", 6, "A 0.5 s contact is too short to pass a copy",
            _with(_TWO_HOP_CARS, "B", exit_m=811.2), 60.0, toll_m=_TWO_HOP_TOLL),
    DeckRun("relay_expired", 6, "The copy expires before the reader", _TWO_HOP_CARS, 215.0, toll_m=2553.3),
    DeckRun("relay_reader_offline", 6, "The reader is offline", _TWO_HOP_CARS, 60.0, toll_m=_TWO_HOP_TOLL,
            overrides=(("relay.reader_online", False),)),
    DeckRun("roadside", 7, "The roadside unit keeps the case private",
            (Car("A", 0.0, CAR_A), Car("B", 40.0, ((0.0, 36.0),), radio="addon"),
             Car("U", 120.0, ((0.0, 38.0),), radio="none")), 30.0, roadside=_R1_R2),
    DeckRun("slows_down", 8, "At 39 km/h, the warnings stop",
            (Car("A", 0.0, ((0.0, 58.0), (10.0, 56.0), (20.0, 39.0))),), 30.0, roadside=_R1_R2),
    DeckRun("cooldown", 8, "Separate simulation with both zones",
            (Car("A", 0.0, CAR_A + ((30.0, 38.0), (40.0, 50.0), (50.0, 52.0), (60.0, 55.0), (70.0, 39.0),
                                    (230.0, 38.0), (240.0, 46.0), (250.0, 48.0), (260.0, 50.0))),),
            270.0, roadside=(RoadsideZone("R1", -100.0, 450.0),)),
)}


def replay(run: DeckRun) -> dict:
    """Step the cars through RelayRun and return everything the run produced."""
    config = load_config(overrides=dict(run.overrides))
    relay = RelayRun(f"deck-{run.name}", config, run.toll_m, run.roadside)
    frames, gone = [], set()
    with closing(relay.ledger):
        for k in range(round(run.seconds / STEP_S) + 1):
            t = round(k * STEP_S, 1)
            equipped, unequipped, left = [], [], []
            for car in run.cars:
                if t < car.enter_s - 1e-9 or car.vid in gone:
                    continue
                x = car.pos(t)
                if x >= car.exit_m:
                    gone.add(car.vid)
                    left.append(car.vid)
                    continue
                state = VehicleState(car.vid, x, car.speed(t), 1)
                (unequipped if car.radio == "none" else equipped).append(state)
            relay.step(t, equipped, left=left, unequipped=unequipped)
            frames.append({"t": t, "cars": {s.vid: [round(s.pos_m, 2), s.speed_kmh] for s in (*equipped, *unequipped)}})
        labels = {e["record_id"]: e["label"] for e in relay.events if "label" in e}
        return {"name": run.name, "page": run.page, "title": run.title, "toll_m": run.toll_m,
                "roadside": [z.__dict__ for z in run.roadside],
                "cars": {c.vid: {"radio": c.radio} for c in run.cars},
                "limit_kmh": config["rules"]["limit_kmh"], "labels": labels,
                "events": relay.events, "messages": relay.messages, "cases": relay.cases,
                "inbox": relay.inbox, "summary": relay.summary(), "frames": frames}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("name", choices=[*RUNS, "all"])
    opts = p.parse_args(argv)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in (list(RUNS) if opts.name == "all" else [opts.name]):
        result = replay(RUNS[name])
        path = OUT_DIR / f"{name}.json"
        path.write_text(json.dumps(result, default=lambda o: None if o == inf else str(o)))
        print(f"{name}: {json.dumps(result['summary'], sort_keys=True)} -> {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
