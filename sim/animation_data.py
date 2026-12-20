"""Data for the crossing animation (animation/): python sim/animation_data.py [--seed 1].

Runs the crossing twice with the same traffic (posted limit only, then the radar sign on, as
`sim/experiments.py crossing`), asks SUMO for every vehicle's position each step (FCD output), and writes
animation/assets/sim.js: per run, vehicle samples in the shown window, sign events at the sign unit and
readings at the recheck unit. The animation draws only this file.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sim import scoring  # noqa: E402
from sim.experiments import crossing_base  # noqa: E402
from sim.run import OUT_ROOT, Simulation, load_scenario, run_id_for  # noqa: E402
from velink.config import load_config  # noqa: E402

OUT = ROOT / "animation" / "assets" / "sim.js"
T_FROM, T_TO = 60.0, 180.0         # shown window of simulated time (s): the road has filled by 60 s
ROAD_FROM, ROAD_TO = 170.0, 560.0  # shown stretch (m along the road): measure line, sign, recheck
SAMPLE_S = 0.2                     # every second simulation step
MARGIN_M, MARGIN_S = 30.0, 5.0     # keep vehicles just outside the window so they enter smoothly
KMH_PER_MS = 3.6
CLASSES = {"mo": "motorcycle", "pa": "car", "au": "auto", "tr": "truck", "bu": "bus"}


def _samples(fcd: Path) -> tuple[list[list], dict[str, int]]:
    ids: dict[str, int] = {}
    samples = []
    for _, step in ET.iterparse(fcd, events=("end",)):
        if step.tag != "timestep":
            continue
        t = float(step.get("time"))
        if T_FROM - MARGIN_S <= t <= T_TO + MARGIN_S:
            for v in step:
                pos = float(v.get("pos"))
                if ROAD_FROM - MARGIN_M <= pos <= ROAD_TO + MARGIN_M:
                    n = ids.setdefault(v.get("id"), len(ids))
                    samples.append([round(t, 1), n, round(pos, 2), int(v.get("lane").rsplit("_", 1)[1]),
                                    round(float(v.get("speed")) * KMH_PER_MS, 1)])
        step.clear()
    return samples, ids


def one_run(seed: int, minutes: float, mode: str) -> dict:
    overrides = {**crossing_base(), "crossing.sign": mode}
    out_dir = OUT_ROOT / "animation" / run_id_for("village", seed, minutes, overrides)
    out_dir.mkdir(parents=True, exist_ok=True)
    fcd = out_dir / "fcd.xml"
    sim = Simulation("village", seed, minutes, overrides)
    sim.extra_sumo_args = ["--fcd-output", str(fcd), "--fcd-output.attributes", "speed,pos,lane",
                           "--device.fcd.period", str(SAMPLE_S)]
    sim.run(out_dir)
    samples, ids = _samples(fcd)
    fcd.unlink()
    r = scoring.load_run(out_dir)
    cross = r["meta"]["crossing"]
    signs = [[round(e["t"], 1), round(e["until_t"], 1), e["text"]] for e in r["events"]
             if e["kind"] == "sign" and e["unit"] == cross["sign_unit"] and T_FROM - MARGIN_S <= e["t"] <= T_TO]
    readings = [[round(e["t"], 1), round(e["speed_kmh"], 1), ids.get(e.get("vid"), -1)] for e in r["events"]
                if e["kind"] == "pass" and e["unit"] == cross["recheck_unit"] and T_FROM <= e["t"] <= T_TO]
    by_id = {n: CLASSES.get(vid[:2], "car") for vid, n in ids.items()}
    return {"samples": samples, "signs": signs, "readings": readings, "vclass": [by_id[i] for i in range(len(ids))]}


def summary(central: float) -> dict:
    """The 10-seed result from results/crossing.csv, for the result card."""
    with open(ROOT / "results" / "crossing.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    def share(sign: str) -> list[float]:
        return [float(r["share_over"]) for r in rows if r["sign"] == sign
                and (sign == "never" or float(r["driver_response"]) == central)]
    off, on = share("never"), share("always")
    sensitivity = {}
    for r in rows:
        if r["sign"] == "always":
            sensitivity.setdefault(float(r["driver_response"]), []).append(float(r["share_over"]))
    return {"seeds": len(off), "off": round(sum(off) / len(off), 5), "on": round(sum(on) / len(on), 5),
            "off_range": [min(off), max(off)], "on_range": [min(on), max(on)],
            "sensitivity": [[k, round(sum(v) / len(v), 5)] for k, v in sorted(sensitivity.items())]}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args(argv)
    cfg = load_config()
    sign_m = load_scenario("village")["first_unit_m"]
    data = {"seed": a.seed, "limit_kmh": cfg["rules"]["limit_kmh"], "t_from": T_FROM, "t_to": T_TO,
            "road_from": ROAD_FROM, "road_to": ROAD_TO, "sample_s": SAMPLE_S, "sign_m": sign_m,
            "recheck_m": sign_m + cfg["stretch"]["gap_m"], "measure_offset_m": cfg["stretch"]["measure_offset_m"],
            "driver_response": cfg["crossing"]["compliance"], "summary": summary(cfg["crossing"]["compliance"]),
            "runs": {mode: one_run(a.seed, (T_TO + MARGIN_S * 6) / 60, mode) for mode in ("never", "always")}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("window.SIM = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8")
    sizes = {m: len(r["samples"]) for m, r in data["runs"].items()}
    print(f"{OUT} ({OUT.stat().st_size // 1024} KB): samples {sizes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
