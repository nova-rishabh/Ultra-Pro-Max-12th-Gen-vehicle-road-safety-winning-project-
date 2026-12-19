"""One simulation run: python sim/run.py --scenario village --seed 1 [--minutes 5] [--set section.key=value].
Writes sim/out/<run_id>/ (TRD section 5). T12, T17, T18.

SUMO vehicles -> sim/sensors.py -> velink.RoadsideUnit x N -> velink.lora links -> other units
and the gateway; lit signs -> sim/drivers.py -> SUMO speed commands. sim/truth.py records what
really happened so sim/experiments.py can score the units.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import sys
import time
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sim.drivers import DriverModel  # noqa: E402
from sim.relay import RelayRun  # noqa: E402
from sim.sensors import Radar, TagReader, VehicleState, fake_epc  # noqa: E402
from sim.traffic import (MIN_SPEED_FRACTION, Arrival, import_libsumo, load_traffic, schedule,  # noqa: E402
                         write_route_file)
from sim.truth import CurveTruth, Labels, Truth, write_encounters  # noqa: E402
from velink.config import load_config  # noqa: E402
from velink.lora import Link  # noqa: E402
from velink.match import Window, sign_windows  # noqa: E402
from velink.messages import AuthorityRecord, Envelope, PassReport, SignState, Violation  # noqa: E402
from velink.unit import RoadsideUnit  # noqa: E402

SCENARIOS = ROOT / "sim" / "scenarios"
NETWORKS = ROOT / "sim" / "network"
OUT_ROOT = ROOT / "sim" / "out"
KMH_PER_MS = 3.6
NO_TAG_CLASSES = {"motorcycle"}  # FASTag is mandatory for four-wheelers and above only
TOP_SPEED_MS = 27.78  # the speed limit of every edge (sim/network/build.py): nothing drives faster
SKIP_SAFETY = 0.99   # look again slightly before a vehicle at its top speed could reach the next zone
CURVE_SIGN_FOR_DIRECTION = {1: "CA", -1: "CB"}  # the sign each direction's drivers see


@dataclass
class UnitSpec:
    unit_id: str
    role: str
    position_m: float
    approach: int
    upstream: str | None = None
    downstream: str | None = None
    partner: str | None = None
    is_gateway: bool = False
    allowed_direction: int | None = None


@dataclass
class RunState:
    """Everything that changes during one run."""
    events: list[dict] = field(default_factory=list)
    inbox: list[dict] = field(default_factory=list)
    radio: list[tuple[float, int, Envelope]] = field(default_factory=list)
    radio_seq: int = 0
    wrong_way: dict[str, list[float]] = field(default_factory=dict)  # vid -> [pos, speed]
    wrong_way_injected: int = 0
    speed_caps: list[tuple[float, str, float]] = field(default_factory=list)  # (when, vid, max m/s)


class ZoneWatch:
    """Which vehicles are close enough to a unit to matter at this step.

    A vehicle never drives faster than the maximum speed it was given, so one that is 300 m before
    the next unit can be left alone until it could have got there. Reading every vehicle at every
    step took most of a village run. Vehicles must all drive in the +1 direction.
    """

    def __init__(self, specs: list[UnitSpec], reach_m: float, step_s: float):
        """`reach_m` is how far from a unit a vehicle matters, with room for two steps of driving."""
        self.zones = sorted((s.position_m - reach_m, s.position_m + reach_m) for s in specs)
        self._left: set[str] = set()
        self.step_s = step_s
        self._due: dict[int, list[str]] = {}

    def add(self, vid: str, step: int) -> None:
        self._due.setdefault(step, []).append(vid)

    def due(self, step: int) -> list[str]:
        """Vehicles to look at now, in SUMO's own order (by id), so random draws stay the same."""
        return sorted(vid for vid in self._due.pop(step, []) if vid not in self._left)

    def left(self, vids: Iterable[str]) -> None:
        """These vehicles have left the road, so SUMO no longer knows them."""
        self._left.update(vids)

    def place(self, vid: str, pos_m: float, top_speed_ms: float, step: int) -> bool:
        """True if the vehicle is in a zone. Also plans when to look at it next, if ever."""
        for start, end in self.zones:
            if pos_m > end:
                continue
            wait = int((start - pos_m) / (top_speed_ms * self.step_s) * SKIP_SAFETY)
            self.add(vid, step + max(1, wait))
            return pos_m >= start
        return False  # past the last unit


def load_scenario(name: str) -> dict[str, Any]:
    with open(SCENARIOS / f"{name}.toml", "rb") as f:
        return tomllib.load(f)


def unit_specs(name: str, scen: dict[str, Any], config: dict[str, Any]) -> list[UnitSpec]:
    if name == "curve":
        return [UnitSpec("CA", "curve", scen["blind_start_m"], +1, partner="CB", allowed_direction=+1),
                UnitSpec("CB", "curve", scen["blind_end_m"], -1, partner="CA", allowed_direction=-1)]
    n, gap = config["stretch"]["units"], config["stretch"]["gap_m"]
    ids = [f"U{i + 1}" for i in range(n)]
    return [UnitSpec(uid, "stretch", scen["first_unit_m"] + i * gap, scen["allowed_direction"],
                     upstream=ids[i - 1] if i else None,
                     downstream=ids[i + 1] if i < n - 1 else None,
                     is_gateway=i == n - 1, allowed_direction=scen["allowed_direction"])
            for i, uid in enumerate(ids)]


def run_id_for(scenario: str, seed: int, minutes: float, overrides: dict[str, Any]) -> str:
    blob = json.dumps({"minutes": minutes, **overrides}, sort_keys=True, default=str)
    return f"{scenario}-{seed}-{hashlib.sha1(blob.encode()).hexdigest()[:8]}"


class Simulation:
    def __init__(self, scenario: str, seed: int, minutes: float, overrides: dict[str, Any]):
        self.scenario, self.seed, self.minutes, self.overrides = scenario, seed, minutes, overrides
        self.extra_sumo_args: list[str] = []  # e.g. FCD output for sim/animation_data.py; never changes the run
        self.config = load_config(overrides=overrides)
        if self.config["relay"]["enabled"] and scenario != "village":
            raise ValueError("Offline toll relay requires the village scenario")
        self.scen = load_scenario(scenario)
        if scenario == "curve":
            self.config["curve"]["blind_zone_m"] = self.scen["blind_end_m"] - self.scen["blind_start_m"]
        self.step_s: float = self.config["sim"]["step_s"]
        streams = np.random.SeedSequence(seed).spawn(5)
        self.rng_traffic, self.rng_labels, self.rng_sensors, self.rng_radio, self.rng_drivers = (
            np.random.default_rng(s) for s in streams)
        self.specs = unit_specs(scenario, self.scen, self.config)
        self.units = {s.unit_id: RoadsideUnit(s.unit_id, s.role, s.position_m, self.config, s.upstream,
                                              s.downstream, s.partner, s.is_gateway, s.allowed_direction)
                      for s in self.specs}
        self.radars = {s.unit_id: self._radar(s) for s in self.specs}
        fastag = self.config["fastag"]
        self.readers = {s.unit_id: TagReader(s.unit_id, fastag["read_p"], fastag["salt"], self.rng_sensors)
                        for s in self.specs}
        self.links: dict[tuple[str, str], Link] = {}
        drv = self.config["drivers"]
        self.drivers = DriverModel(self.config["rules"]["limit_kmh"], drv["slow_down_s"], self.rng_drivers,
                                   drv["slow_target_low"], drv["slow_target_high"])
        self.truth = Truth()
        self.curve_truth = (CurveTruth(self.scen["blind_start_m"], self.scen["blind_end_m"], self.step_s)
                            if scenario == "curve" else None)
        self.traffic = load_traffic(scenario)
        self.state = RunState()
        if any(len(r["edges"]) != 1 for r in self.scen["routes"]):
            raise ValueError("Each route must be one edge: positions are metres along it (sim/network/README.md)")
        if scenario == "village" and self.specs[-1].position_m > self.scen["road_length_m"]:
            raise ValueError(f"Unit {self.specs[-1].unit_id} would stand at {self.specs[-1].position_m:.0f} m, past the end "
                             f"of the road ({self.scen['road_length_m']:.0f} m). Use fewer units or a smaller gap_m.")
        self.edge_for_direction = {r["direction"]: r["edges"][0] for r in self.scen["routes"]}
        reach = max(self.config["radar"]["range_m"], self.config["stretch"]["measure_offset_m"])
        self.sense_reach_m = reach + 2 * TOP_SPEED_MS * self.step_s
        self.watch = ZoneWatch(self.specs, self.sense_reach_m, self.step_s) if scenario == "village" else None
        self.top_speed_ms: dict[str, float] = {}
        self.relay = None
        if self.config["relay"]["enabled"]:
            toll = self.specs[-1].position_m
            if not 0 < toll < self.scen["road_length_m"]:
                raise ValueError("The toll must lie on the village road")
            self.relay = RelayRun(run_id_for(scenario, seed, minutes, overrides), self.config, toll)
            self.state.events = self.relay.events
            self.state.inbox = self.relay.inbox
            self.watch = None  # the relay looks at every vehicle, not only those near a unit
        self.sign_plan = self._sign_plan()
        self.edge_length: dict[str, float] = {}
        self.unit_latlon: dict[str, tuple[float, float]] = {}
        self.road_shape: list[tuple[float, float]] = []  # (lat, lon) along the reference direction

    def _sign_plan(self) -> list[Window] | None:
        """Crossing runs: only the sign unit has a sign, lit always, never, or in alternating windows.
        The first window's state comes from the seed, as a pilot would randomise it."""
        cross = self.config["crossing"]
        if not cross["enabled"]:
            return None
        if self.scenario != "village" or self.relay is not None:
            raise ValueError("A crossing run needs the village scenario without the relay")
        for uid in (cross["sign_unit"], cross["recheck_unit"]):
            if uid not in self.units:
                raise ValueError(f"crossing unit {uid} is not on the road (stretch.units = {len(self.units)})")
        for uid, unit in self.units.items():
            unit.sign_enabled = uid == cross["sign_unit"] and cross["sign"] != "never"
        if cross["sign"] != "windows":
            return None
        first_on = bool(np.random.default_rng(self.seed).random() < 0.5)
        return sign_windows(self.minutes * 60, cross["window_s"], first_on)

    def _switch_sign(self, t: float) -> None:
        if self.sign_plan is None:
            return
        on = next((w.sign_on for w in self.sign_plan if w.start <= t < w.end), False)
        self.units[self.config["crossing"]["sign_unit"]].sign_enabled = on

    def _radar(self, s: UnitSpec) -> Radar:
        radar = self.config["radar"]
        period_steps = max(1, round(radar["period_s"] / self.step_s))
        return Radar(s.unit_id, s.position_m, s.approach, radar["range_m"], radar["p_detect"],
                     radar["speed_sd_kmh"], period_steps, self.rng_sensors)

    def _link(self, src: str, dst: str) -> Link:
        if (src, dst) not in self.links:
            lora = self.config["lora"]
            self.links[(src, dst)] = Link(lora["loss"], lora["retries"], lora["backoff_s"], self.rng_radio,
                                          lora["sf"], lora["bw_hz"], lora["cr"], lora["preamble"])
        return self.links[(src, dst)]

    # ------------------------------------------------------------------ SUMO

    def _start_sumo(self, route_file: Path) -> Any:
        sumo = import_libsumo()
        net = NETWORKS / self.scen["network"]
        sumo.start(["sumo", "-n", str(net), "-r", str(route_file), "--step-length", str(self.step_s),
                    "--seed", str(self.seed), "--no-step-log", "true", "--no-warnings", "true",
                    "--collision.action", "none", "--time-to-teleport", "-1", *self.extra_sumo_args])
        for route in self.scen["routes"]:
            for edge in route["edges"]:
                self.edge_length[edge] = sumo.lane.getLength(f"{edge}_0")
        if not self.scen.get("placeholder_network"):
            self._georeference(sumo)
        return sumo

    def _georeference(self, sumo: Any) -> None:
        """Where the road and its units are on the map, for the dashboard. Scoring doesn't use it."""
        edge = self.scen["routes"][0]["edges"][0]  # unit positions are metres along this edge

        def latlon(x: float, y: float) -> tuple[float, float]:
            lon, lat = sumo.simulation.convertGeo(x, y)
            return round(lat, 6), round(lon, 6)
        self.road_shape = [latlon(x, y) for x, y in sumo.lane.getShape(f"{edge}_0")]
        self.unit_latlon = {s.unit_id: latlon(*sumo.simulation.convert2D(edge, s.position_m)) for s in self.specs}

    def _road_pos(self, edge: str, lane_pos: float) -> float:
        """Metres along the road's reference direction (the curve's west edge runs backwards)."""
        if self.scenario == "curve" and edge == "west":
            east, west = self.edge_length["east"], self.edge_length["west"]
            return east - lane_pos * east / west
        return lane_pos

    def _vehicle_states(self, sumo: Any) -> list[VehicleState]:
        lane_pos, speed, labels = sumo.vehicle.getLanePosition, sumo.vehicle.getSpeed, self.truth.labels
        states = []
        for vid in sumo.vehicle.getIDList():
            direction = labels[vid].direction
            pos = self._road_pos(self.edge_for_direction[direction], lane_pos(vid))
            states.append(VehicleState(vid, pos, speed(vid) * KMH_PER_MS, direction))
        return states

    def _states_near_units(self, sumo: Any, step: int) -> list[VehicleState]:
        """Village only: the vehicles near a unit. Nothing in a village run depends on the others."""
        watch = self.watch
        assert watch is not None
        watch.left(sumo.simulation.getArrivedIDList())
        for vid in sumo.simulation.getDepartedIDList():
            watch.add(vid, step)
        states = []
        for vid in watch.due(step):
            pos = sumo.vehicle.getLanePosition(vid)
            if watch.place(vid, pos, self.top_speed_ms[vid], step):
                states.append(VehicleState(vid, pos, sumo.vehicle.getSpeed(vid) * KMH_PER_MS,
                                           self.truth.labels[vid].direction))
        return states

    def _insert(self, sumo: Any, arrival: Arrival, n: int) -> None:
        vid = f"{arrival.vclass[:2]}{n}"
        drivers = self.config["drivers"]
        labels = Labels(arrival.vclass, arrival.vclass not in NO_TAG_CLASSES,
                        bool(self.rng_labels.random() < self.config["v2v"]["share"]),
                        bool(self.rng_labels.random() < drivers["true_compliance"]), arrival.direction)
        self.truth.add_vehicle(vid, labels)
        sumo.vehicle.add(vid, arrival.route, typeID=arrival.vclass, depart="now",
                         departLane="best", departSpeed="desired")
        self.top_speed_ms[vid] = arrival.speed_kmh / KMH_PER_MS
        sumo.vehicle.setMaxSpeed(vid, self.top_speed_ms[vid])

    # ------------------------------------------------------------------ main loop

    def run(self, out_dir: Path) -> dict[str, Any]:
        arrivals = schedule(self.traffic, self.scen["routes"], self.minutes, self.rng_traffic,
                            self.config["sim"]["volume_factor"])
        out_dir.mkdir(parents=True, exist_ok=True)
        route_file = write_route_file(out_dir / "routes.rou.xml", self.scen["routes"])
        sumo = self._start_sumo(route_file)
        wall = time.time()
        try:
            nxt = 0
            for step in range(round(self.minutes * 60 / self.step_s)):
                t = round(step * self.step_s, 3)
                while nxt < len(arrivals) and arrivals[nxt].t <= t:
                    self._insert(sumo, arrivals[nxt], nxt)
                    nxt += 1
                sumo.simulationStep()
                self._step(sumo, step, t)
        finally:
            sumo.close()
            if self.relay is not None:
                self.relay.ledger.close()
        route_file.unlink(missing_ok=True)
        return self._write(out_dir, time.time() - wall)

    def _step(self, sumo: Any, step: int, t: float) -> None:
        self._apply_speed_caps(sumo, t)
        self._switch_sign(t)
        vehicles = self._vehicle_states(sumo) if self.watch is None else self._states_near_units(sumo, step)
        if self.relay is not None:
            equipped = [v for v in vehicles if self.truth.labels[v.vid].v2v]
            for vid in self.relay.step(t, equipped, left=sumo.simulation.getArrivedIDList()):
                self._respond(sumo, vid, t)
            for v in vehicles:
                if self.truth.crossed(v, self.relay.toll_m):
                    self.truth.record_crossing(v.vid, "toll", t, v.speed_kmh)
            self.truth.end_step(vehicles)
            return
        if self.curve_truth is not None:
            self.curve_truth.observe(step, t, vehicles)
        radar_view = vehicles + self._wrong_way_tracks()
        for spec in self.specs:
            low, high = spec.position_m - self.sense_reach_m, spec.position_m + self.sense_reach_m
            near = [v for v in radar_view if low <= v.pos_m <= high]
            if near:
                self._sense(sumo, spec, step, t, near)
        self._deliver_radio(sumo, t)
        for uid, unit in self.units.items():
            self._handle(sumo, uid, unit.tick(t), t)
            if self.curve_truth is not None and unit.sign(t) is not None:
                self.curve_truth.sign_lit(uid, step)
        self.truth.end_step(vehicles)

    def _sense(self, sumo: Any, spec: UnitSpec, step: int, t: float, near: list[VehicleState]) -> None:
        """One unit's sensors. Wrong-way tracks are in `near` too; having no earlier position in
        the truth, they never count as crossing the line."""
        unit = self.units[spec.unit_id]
        if spec.role == "stretch":
            line = spec.position_m - self.config["stretch"]["measure_offset_m"] * spec.approach
            for v in near:
                if not self.truth.crossed(v, line):
                    continue
                self.truth.record_crossing(v.vid, spec.unit_id, t, v.speed_kmh)
                has_tag = self.truth.labels[v.vid].has_tag
                tag = self.readers[spec.unit_id].read(t, fake_epc(v.vid) if has_tag else None)
                if tag is not None:
                    unit.on_tag(tag)
        for reading in self.radars[spec.unit_id].readings(step, t, near):
            self._handle(sumo, spec.unit_id, unit.on_radar(reading), t)

    def _wrong_way_tracks(self) -> list[VehicleState]:
        """Synthetic wrong-way vehicles on the watched carriageway (SUMO can't drive them)."""
        rate = self.config["sim"]["wrong_way_per_hour"]
        if self.scenario != "village" or rate <= 0:
            return []
        if self.rng_traffic.random() < rate / 3600.0 * self.step_s:
            speed_cfg = self.traffic["speed_kmh"]["passenger"]
            speed = float(self.rng_traffic.normal(speed_cfg["mean"], speed_cfg["sd"]))
            vid = f"ww{self.state.wrong_way_injected}"
            self.state.wrong_way_injected += 1
            self.state.wrong_way[vid] = [self.scen["road_length_m"], max(speed, MIN_SPEED_FRACTION * speed_cfg["mean"])]
        tracks = []
        for vid, (pos, speed) in list(self.state.wrong_way.items()):
            pos -= speed / KMH_PER_MS * self.step_s
            if pos < 0:
                del self.state.wrong_way[vid]
                continue
            self.state.wrong_way[vid][0] = pos
            tracks.append(VehicleState(vid, pos, speed, -1))
        return tracks

    # ------------------------------------------------------------------ outputs from units

    def _handle(self, sumo: Any, uid: str, outs: list, t: float) -> None:
        for o in outs:
            if isinstance(o, Envelope):
                self._send(o, t)
            elif isinstance(o, SignState):
                self._on_sign(sumo, uid, o)
            elif isinstance(o, AuthorityRecord):
                self._to_authority(o)

    def _send(self, env: Envelope, t: float) -> None:
        cross = self.config["crossing"]
        if cross["enabled"] and not cross["reports_over_radio"] and isinstance(env.payload, PassReport):
            # Logged at both units and compared offline: no airtime, no loss (FINAL_PLAN M3, 19 Dec review).
            self.state.events.append({"t": t, "kind": "log", "unit": env.src, "msg_id": env.msg_id,
                                      "src": env.src, "dst": env.dst, "payload": "PassReport"})
            self.state.radio_seq += 1
            heapq.heappush(self.state.radio, (t, self.state.radio_seq, env))
            return
        delivered = self._link(env.src, env.dst).send(env, t)
        self.state.events.append({"t": t, "kind": "radio", "unit": env.src, "msg_id": env.msg_id,
                                  "src": env.src, "dst": env.dst, "payload": type(env.payload).__name__,
                                  "sent_t": t, "delivered_t": delivered})
        if delivered is not None:
            self.state.radio_seq += 1
            heapq.heappush(self.state.radio, (delivered, self.state.radio_seq, env))

    def _deliver_radio(self, sumo: Any, t: float) -> None:
        while self.state.radio and self.state.radio[0][0] <= t:
            _, _, env = heapq.heappop(self.state.radio)
            self._handle(sumo, env.dst, self.units[env.dst].on_message(env, t), t)

    def _on_sign(self, sumo: Any, uid: str, sign: SignState) -> None:
        vid = None
        if sign.cause.startswith("speed:"):
            vid = self.radars[uid].track_to_vid.get(int(sign.cause.split(":")[1]))
        self.state.events.append({"t": sign.t, "kind": "sign", "unit": uid, "text": sign.text,
                                  "until_t": sign.until_t, "cause": sign.cause, "vid": vid})
        if vid is None or vid not in self.truth.labels:
            return
        self.truth.warned[(uid, vid)] = sign.t
        self._respond(sumo, vid, sign.t)

    def _respond(self, sumo: Any, vid: str, t: float) -> None:
        cmd = self.drivers.on_warned(vid, self.truth.labels[vid].complier)
        if cmd is None:
            return
        target_ms = min(cmd.target_kmh / KMH_PER_MS, sumo.vehicle.getSpeed(vid))  # never speeds anyone up
        sumo.vehicle.slowDown(vid, target_ms, cmd.duration_s)
        # Cap the max speed only once the ramp is over, so the 4 s slow-down isn't cut short.
        self.state.speed_caps.append((t + cmd.duration_s, vid, target_ms))
        release = self.config["drivers"]["release_after_s"]
        if release > 0:  # rebound: the driver's old maximum comes back after `release` seconds
            self.state.speed_caps.append((t + max(release, cmd.duration_s), vid, sumo.vehicle.getMaxSpeed(vid)))

    def _apply_speed_caps(self, sumo: Any, t: float) -> None:
        due = [c for c in self.state.speed_caps if c[0] <= t]
        if not due:
            return
        self.state.speed_caps = [c for c in self.state.speed_caps if c[0] > t]
        live = set(sumo.vehicle.getIDList())
        for _, vid, target_ms in due:
            if vid in live:
                sumo.vehicle.setMaxSpeed(vid, target_ms)

    def _to_authority(self, rec: AuthorityRecord) -> None:
        r = rec.record
        entry: dict[str, Any] = {"kind": rec.kind, "record_id": r.record_id, "t_received": rec.t_received}
        if isinstance(r, Violation):
            entry.update(units=list(r.units), speeds=list(r.speeds), times=list(r.times), tag_hash=r.tag_hash)
        else:
            entry.update(units=[r.unit_id], speeds=[r.speed_kmh], times=[r.t], tag_hash=r.tag_hash)
        self.state.inbox.append(entry)

    # ------------------------------------------------------------------ files

    def _unit_events(self) -> list[dict]:
        rows = []
        for uid, unit in self.units.items():
            track_to_vid = self.radars[uid].track_to_vid
            for e in unit.log:
                row = {"unit": uid, **e}
                if "track_id" in e:
                    row["vid"] = track_to_vid.get(e["track_id"])
                rows.append(row)
        return rows

    def _write(self, out_dir: Path, wall_s: float) -> dict[str, Any]:
        unit_events = self._unit_events()
        created = {e["record_id"]: e["t"] for e in unit_events if e["kind"] in ("violation", "wrong_way")}
        for entry in self.state.inbox:
            entry.setdefault("t_created", created.get(entry["record_id"]))
        events = sorted(unit_events + self.state.events, key=lambda e: e["t"])
        _write_jsonl(out_dir / "events.jsonl", events)
        _write_jsonl(out_dir / "authority_inbox.jsonl", self.state.inbox)
        if self.curve_truth is not None:
            self._finish_curve(out_dir, unit_events)
        self.truth.write_csv(out_dir / "truth.csv")
        meta = self._run_meta(wall_s)
        if self.relay is not None:
            meta["relay"] = self.relay.summary()
            meta["units"] = [{"unit_id": "toll", "role": "toll", "position_m": self.relay.toll_m,
                              "is_gateway": True, **self._unit_place(self.specs[-1].unit_id)}]
        (out_dir / "run.json").write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
        return meta

    def _finish_curve(self, out_dir: Path, unit_events: list[dict]) -> None:
        ct = self.curve_truth
        assert ct is not None
        for e in unit_events:
            if e["kind"] == "detection" and e.get("vid"):
                ct.detected_at.setdefault(e["vid"], e["t"])
        for vid, (enter, leave, speed) in ct.inside.items():
            self.truth.record_crossing(vid, "blind_zone", enter, speed, leave)
        rows = ct.encounters(self.truth.labels, CURVE_SIGN_FOR_DIRECTION, self.config["drivers"]["reaction_s"])
        write_encounters(out_dir / "encounters.csv", rows)

    def _unit_place(self, unit_id: str) -> dict[str, float]:
        if unit_id not in self.unit_latlon:
            return {}
        lat, lon = self.unit_latlon[unit_id]
        return {"lat": lat, "lon": lon}

    def _run_meta(self, wall_s: float) -> dict[str, Any]:
        return {"run_id": run_id_for(self.scenario, self.seed, self.minutes, self.overrides),
                "scenario": self.scenario, "seed": self.seed, "minutes": self.minutes,
                "settings": self.overrides, "sumo_version": import_libsumo().getVersion()[1],
                "placeholder_traffic": self.traffic["source"] == "placeholder",
                "placeholder_network": bool(self.scen.get("placeholder_network")),
                "road": self.scen.get("road"), "road_shape": self.road_shape,
                "units": [{"unit_id": s.unit_id, "role": s.role, "position_m": s.position_m,
                           "is_gateway": s.is_gateway, **self._unit_place(s.unit_id)} for s in self.specs],
                "blind_zone": ([self.scen["blind_start_m"], self.scen["blind_end_m"]]
                               if self.scenario == "curve" else None),
                "limit_kmh": self.config["rules"]["limit_kmh"],
                "tolerance": self.config["rules"]["tolerance"],
                "vehicles": len(self.truth.labels),
                "wrong_way_injected": self.state.wrong_way_injected,
                "crossing": ({**self.config["crossing"],
                              "windows": [[w.start, w.end, w.sign_on] for w in self.sign_plan or []]}
                             if self.config["crossing"]["enabled"] else None),
                "wall_s": round(wall_s, 1)}


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, default=_json_default) + "\n")


def _json_default(o: Any) -> Any:
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return str(o)


def run(scenario: str, seed: int, minutes: float | None = None, overrides: dict[str, Any] | None = None,
        out_root: Path = OUT_ROOT, quiet: bool = False) -> Path:
    """Run one simulation and return its output directory."""
    overrides = dict(overrides or {})
    minutes = float(minutes if minutes is not None else load_config()["sim"]["minutes"])
    if overrides.get("relay.enabled"):
        overrides.setdefault("v2v.share", load_config()["relay"]["demo_share"])
    minutes = minutes if minutes is not None else load_config()["sim"]["minutes"]
    sim = Simulation(scenario, seed, minutes, overrides)
    if not quiet:
        warn_placeholders(sim.traffic, sim.scen)
    out_dir = out_root / run_id_for(scenario, seed, minutes, overrides)
    sim.run(out_dir)
    return out_dir


def warn_placeholders(traffic: dict[str, Any], scen: dict[str, Any]) -> None:
    if traffic["source"] == "placeholder":
        print("WARNING: placeholder traffic in sim/scenarios/traffic.toml. Label any result from this run as placeholder traffic.",
              file=sys.stderr)
    if scen.get("placeholder_network"):
        print("WARNING: placeholder road network (task T03 not done). Label any result from this run as a placeholder road.",
              file=sys.stderr)


def parse_set(items: list[str]) -> dict[str, Any]:
    """`section.key=value` pairs; values parsed as TOML (numbers, booleans), else kept as text."""
    out: dict[str, Any] = {}
    for item in items:
        key, _, raw = item.partition("=")
        try:
            out[key] = tomllib.loads(f"v = {raw}")["v"]
        except tomllib.TOMLDecodeError:
            out[key] = raw
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="One VehiLink simulation run (TRD section 5).")
    p.add_argument("--scenario", choices=["village", "curve"], required=True)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--minutes", type=float, default=None)
    p.add_argument("--relay", action="store_true",
                   help="Run offline vehicle-to-toll relay instead of roadside units (village only)")
    p.add_argument("--set", action="append", default=[], metavar="section.key=value")
    args = p.parse_args(argv)
    overrides = parse_set(args.set)
    if args.relay:
        if args.scenario != "village":
            p.error("--relay requires --scenario village")
        overrides["relay.enabled"] = True
    out = run(args.scenario, args.seed, args.minutes, overrides)
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    print(f"{out}  vehicles={meta['vehicles']}  wall={meta['wall_s']} s")
    if "relay" in meta:
        print("Offline relay (mock reviews only)", json.dumps(meta["relay"], sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
