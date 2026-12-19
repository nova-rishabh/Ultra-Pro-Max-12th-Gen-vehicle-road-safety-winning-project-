"""Data for the interactive simulator (simulator/): python sim/simulator_data.py [--seed 1] [--vehicles 16].

The simulator replays real SUMO vehicles instead of hand-typed ones. For one seed it runs the crossing with
the posted limit only and with the radar sign at each driver-response level in config (same traffic), and
keeps, per vehicle, what the sign unit and the recheck unit measured (or missed). It also copies the
experiment summaries the simulator shows: 10-seed crossing and recheck results, radio load, LoRa budget,
rain and blind-bend results. Writes simulator/data.js.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sim import scoring  # noqa: E402
from sim.experiments import crossing_base  # noqa: E402
from sim.run import OUT_ROOT, run  # noqa: E402
from velink.config import load_config  # noqa: E402

OUT = ROOT / "simulator" / "data.js"
RESULTS = ROOT / "results"
WARMUP_S = 60.0   # the road has filled with traffic by then
LEAD_S = 2.4      # replay starts this long before the first vehicle reaches the sign
CLASSES = {"mo": "motorcycle", "pa": "car", "au": "auto", "tr": "truck", "bu": "bus"}


def _arm(seed: int, minutes: float, settings: dict) -> dict[str, dict]:
    out = run("village", seed, minutes, {**crossing_base(), **settings}, out_root=OUT_ROOT / "simulator", quiet=True)
    r = scoring.load_run(out)
    cross = r["meta"]["crossing"]
    passes = {(e["unit"], e.get("vid")): e for e in r["events"] if e["kind"] == "pass"}
    truth = {(t["unit_id"], t["vehicle_id"]): t for t in r["truth"]}
    by_vid: dict[str, dict] = {}
    for (unit, vid), row in truth.items():
        tb = truth.get((cross["recheck_unit"], vid))
        if unit != cross["sign_unit"] or tb is None:
            continue  # only vehicles that passed the sign and reached the crossing inside the run
        a, b = passes.get((unit, vid)), passes.get((cross["recheck_unit"], vid))
        by_vid[vid] = {"vid": vid, "cls": CLASSES.get(vid[:2], "car"), "tA": float(row["t_cross"]),
                       "tB": float(tb["t_cross"]),
                       "a": round(a["speed_kmh"] if a else float(row["true_speed_kmh"]), 1),
                       "b": round(b["speed_kmh"] if b else float(tb["true_speed_kmh"]), 1),
                       "aRead": a is not None, "bRead": b is not None, "warned": bool(a and a["warned"])}
    return by_vid


def _rows(name: str) -> list[dict]:
    with open(RESULTS / f"{name}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _mean(rows: list[dict], key: str) -> float:
    return round(statistics.fmean(float(r[key]) for r in rows if r[key] != ""), 4)


def summaries() -> dict:
    cross, recheck, rain, bend = _rows("crossing"), _rows("recheck"), _rows("crossing_rain"), _rows("bend")
    responses = sorted({float(r["driver_response"]) for r in cross if r["sign"] == "always"})
    on = [r for r in recheck if r["sign_on"] == "True"]
    off = [r for r in recheck if r["sign_on"] == "False"]
    radio: dict[str, dict[str, list[dict]]] = {}
    for r in _rows("radio_load"):
        if r["priority"] == "highest":
            radio.setdefault(r["mode"], {}).setdefault(r["vehicles"], []).append(r)
    rain_on = [x for x in rain if x["sign"] == "always"]
    return {
        "crossing": {"seeds": len({r["seed"] for r in cross}),
                     "off": _mean([r for r in cross if r["sign"] == "never"], "share_over"),
                     "on": {str(x): _mean([r for r in cross if r["sign"] == "always"
                                           and float(r["driver_response"]) == x], "share_over") for x in responses}},
        "recheck": {"on": _mean(on, "share_over"), "off": _mean(off, "share_over"),
                    "confident": _mean(on, "confident"), "ambiguous": _mean(on, "ambiguous"),
                    "unmatched": _mean(on, "unmatched"),
                    "wrong": round(sum(float(r["wrong_matches"]) for r in on) / sum(float(r["confident"]) for r in on), 4)},
        "radio": {mode: {n: {"delivery": statistics.fmean(float(r["delivery"]) for r in rs),
                                 "p95_ms": _mean(rs, "p95_delay_ms")}
                         for n, rs in by_n.items()} for mode, by_n in radio.items()},
        "lora": [{"sf": int(r["sf"]), "airtime_ms": float(r["airtime_ms"]), "per_hour": int(r["alerts_per_hour"]),
                  "duty_cycle": float(r["duty_cycle"])} for r in _rows("lora_budget")],
        "rain": {p: {"valid": _mean([x for x in rain_on if x["p_detect"] == p], "valid_share"),
                     "over": _mean([x for x in rain_on if x["p_detect"] == p], "share_over")}
                 for p in sorted({x["p_detect"] for x in rain_on})},
        "bend": {m: _mean([x for x in bend if x["radar_range_m"] == m], "share_units")
                 for m in sorted({x["radar_range_m"] for x in bend}, key=float)},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--vehicles", type=int, default=16, help="vehicles replayed per arm")
    a = p.parse_args(argv)
    cfg = load_config()
    responses = sorted({cfg["crossing"]["compliance"], *cfg["crossing"]["compliance_range"]})
    arms = {"never": _arm(a.seed, 5.0, {"crossing.sign": "never"})}
    for x in responses:
        arms[str(x)] = _arm(a.seed, 5.0, {"crossing.sign": "always", "drivers.true_compliance": x})
    # The same vehicles in every arm: the first to reach the sign after warm-up that reach the crossing in every run.
    order = sorted((v["tA"], vid) for vid, v in arms["never"].items() if v["tA"] >= WARMUP_S)
    keep = [vid for _, vid in order if all(vid in arm for arm in arms.values())][: a.vehicles]
    t0 = arms["never"][keep[0]]["tA"] - LEAD_S
    data = {"seed": a.seed, "limit_kmh": cfg["rules"]["limit_kmh"], "gap_m": cfg["stretch"]["gap_m"], "sign_hold_s": cfg["stretch"]["sign_hold_s"],
            "measure_offset_m": cfg["stretch"]["measure_offset_m"],
            "central_response": cfg["crossing"]["compliance"], "responses": responses,
            "arms": {k: [{**{f: arm[vid][f] for f in ("vid", "cls", "a", "b", "aRead", "bRead", "warned")},
                          "at": round(arm[vid]["tA"] - t0, 2), "arrived": round(arm[vid]["tB"] - t0, 2)}
                         for vid in keep] for k, arm in arms.items()},
            "summary": summaries()}
    OUT.write_text("window.VDATA = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"{OUT} ({OUT.stat().st_size // 1024} KB): {len(keep)} vehicles x {len(arms)} arms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
