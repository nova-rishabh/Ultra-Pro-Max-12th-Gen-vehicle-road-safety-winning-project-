"""Numbers for the submission video (animation/submission/): python sim/video_data.py

Reads only results/*.csv (written by sim/experiments.py and sim/radio_load.py) and writes
animation/submission/assets/video_data.js (it also copies the crossing film's replay scene, road.html, and its
data, sim.js from sim/animation_data.py, into the video project). Every number the video draws comes from this file, so a re-run of the
experiments updates the video. Figures from published sources (MoRTH 2024, part prices) are copied from
docs/SOURCES.md with their citation, under SOURCED below.
"""

from __future__ import annotations

import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "animation" / "submission" / "assets" / "video_data.js"
# The video reuses the crossing film's replay scene and its data; copied (not linked) so it renders on Windows too.
SHARED = {ROOT / "animation" / "compositions" / "road.html": ROOT / "animation" / "submission" / "compositions" / "road.html",
          ROOT / "animation" / "assets" / "sim.js": ROOT / "animation" / "submission" / "assets" / "sim.js"}

CENTRAL_RESPONSE = 0.3        # the repository's central driver-response assumption (docs/ASSUMPTIONS.md)
HIST_FROM, HIST_TO, HIST_STEP = 20, 80, 2  # km/h bins for the crossing-speed distribution
VEHICLE_COUNTS = (50, 100, 200, 500)

# From docs/SOURCES.md (not results): quoted with their source on screen.
SOURCED = {
    "deaths_2024": {"value": 177175, "text": "1,77,175",
                    "source": "MoRTH, Road Accidents in India 2024"},
    "overspeed_death_share": {"value": 70.28, "text": "70.28%",
                              "source": "MoRTH, Road Accidents in India 2024, Table 3.1"},
    "rural_death_share": {"value": 70.8, "text": "70.8%",
                          "source": "MoRTH, Road Accidents in India 2024, Table 7.1"},
    # Priced parts, README section 5 and deck/numbers.csv (18 Dec prices, 19 Dec hardware revision)
    "cost_sign_unit_inr": {"value": 5862, "text": "₹5,862", "source": "README section 5, without battery"},
    "cost_recheck_unit_inr": {"value": 3502, "text": "₹3,502", "source": "README section 5, without battery"},
    "cost_crossing_inr": {"value": 9364, "text": "₹9,364", "source": "README section 5, before batteries"},
    "cost_box_inr": {"value": 606, "text": "₹606", "source": "README section 5"},
    "radar_rated_m": {"value": 100, "text": "100 m", "source": "HLK-LD2451 datasheet (docs/SOURCES.md)"},
}


def _rows(name: str) -> list[dict]:
    with open(RESULTS / name, newline="") as f:
        return list(csv.DictReader(f))


def _pct(x: float) -> float:
    return round(100 * x, 1)


def _spread(vals: list[float]) -> dict:
    return {"mean": _pct(mean(vals)), "min": _pct(min(vals)), "max": _pct(max(vals))}


def crossing() -> dict:
    rows = _rows("crossing.csv")
    def pick(sign: str, resp: float) -> list[dict]:
        return [r for r in rows if r["sign"] == sign and abs(float(r["driver_response"]) - resp) < 1e-9]
    off, on = pick("never", 0.0), pick("always", CENTRAL_RESPONSE)
    def summary(rs: list[dict]) -> dict:
        return {"share_over": _spread([float(r["share_over"]) for r in rs]),
                "mean_kmh": round(mean(float(r["mean_kmh"]) for r in rs), 1),
                "p85_kmh": round(mean(float(r["p85_kmh"]) for r in rs), 1),
                "valid": round(mean(float(r["valid"]) for r in rs)),
                "eligible": round(mean(float(r["eligible"]) for r in rs)),
                "valid_share": _pct(mean(float(r["valid_share"]) for r in rs)),
                "seeds": len(rs),
                "generic_share": _pct(mean(float(r["generic_share"]) for r in rs)) if rs[0]["generic_share"] else None}
    return {"off": summary(off), "on": summary(on), "response": CENTRAL_RESPONSE,
            "on_at_20": _spread([float(r["share_over"]) for r in pick("always", 0.2)])["mean"],
            "on_at_50": _spread([float(r["share_over"]) for r in pick("always", 0.5)])["mean"]}


def histogram() -> dict:
    """Share of crossing readings per 2 km/h bin, all seeds pooled (results/crossing_speeds.csv)."""
    edges = list(range(HIST_FROM, HIST_TO + HIST_STEP, HIST_STEP))
    out = {}
    for sign, key in (("never", "off"), ("always", "on")):
        speeds = [float(r["speed_kmh"]) for r in _rows("crossing_speeds.csv") if r["sign"] == sign]
        counts = [0] * (len(edges) - 1)
        for s in speeds:
            i = int((min(max(s, HIST_FROM), HIST_TO - 1e-9) - HIST_FROM) // HIST_STEP)
            counts[i] += 1
        out[key] = {"n": len(speeds), "share": [round(c / len(speeds), 5) for c in counts],
                    "over": _pct(sum(s > 40 for s in speeds) / len(speeds))}
    return {"edges": edges, **out}


def recheck() -> dict:
    rows = _rows("recheck.csv")
    out = {}
    for flag, key in (("True", "on"), ("False", "off")):
        rs = [r for r in rows if r["sign_on"] == flag]
        conf = mean(float(r["confident"]) for r in rs)
        wrong = mean(float(r["wrong_matches"]) for r in rs)  # pooled share = mean / mean (equal seed counts)
        out[key] = {"share_over": _spread([float(r["share_over"]) for r in rs]),
                    "mean_kmh": round(mean(float(r["mean_kmh"]) for r in rs), 1),
                    "confident": round(conf), "ambiguous": round(mean(float(r["ambiguous"]) for r in rs)),
                    "unmatched": round(mean(float(r["unmatched"]) for r in rs)),
                    "wrong": round(wrong), "wrong_share": round(100 * wrong / conf, 1)}
    return out


def radio() -> dict:
    acc = defaultdict(lambda: {"delivery": [], "p95": []})
    for r in _rows("radio_load.csv"):
        a = acc[(int(r["vehicles"]), r["mode"], r["priority"])]
        a["delivery"].append(float(r["delivery"]))
        if r["p95_delay_ms"]:  # empty when nothing was delivered in that seed
            a["p95"].append(float(r["p95_delay_ms"]))
    def cell(n: int, mode: str, prio: str) -> dict:
        a = acc[(n, mode, prio)]
        return {"delivery": round(100 * mean(a["delivery"]), 2),
                "p95_ms": round(mean(a["p95"]), 2) if a["p95"] else None}
    modes = {"fcfs": "one channel, first come first served", "prio": "priorities",
             "prio3": "priorities + 3 channels", "slots": "priorities + time slots",
             "beacon_fcfs": "position beacons 10 Hz, first come first served",
             "beacon_prio": "position beacons 10 Hz + priorities",
             "beacon_prio3": "position beacons 10 Hz + priorities + 3 channels"}
    highest = {k: [cell(n, m, "highest") for n in VEHICLE_COUNTS] for k, m in modes.items()}
    highest["ch3"] = [cell(n, "3 channels", "highest") for n in VEHICLE_COUNTS]
    lora = {int(r["sf"]): {"airtime_ms": float(r["airtime_ms"]), "alerts_per_hour": int(r["alerts_per_hour"]),
                           "payload_bytes": int(r["payload_bytes"])} for r in _rows("lora_budget.csv")}
    return {"vehicles": list(VEHICLE_COUNTS), "highest": highest,
            "beacon_prio3_low_500": cell(500, modes["beacon_prio3"], "low"), "lora": {"sf7": lora[7], "sf12": lora[12]}}


def rain() -> dict:
    rows = _rows("crossing_rain.csv")
    out = {}
    for p in sorted({r["p_detect"] for r in rows}):
        on = [r for r in rows if r["p_detect"] == p and r["sign"] == "always"]
        out[p] = {"valid_share": _pct(mean(float(r["valid_share"]) for r in on)),
                  "warnings_per_hour": round(mean(float(r["warnings"]) for r in on)),
                  "share_over_on": _pct(mean(float(r["share_over"]) for r in on))}
    return out


def bend() -> dict:
    pairs, both, per_driver = defaultdict(int), defaultdict(int), defaultdict(list)
    for r in _rows("bend.csv"):
        k = int(float(r["radar_range_m"]))
        pairs[k] += int(r["pairs"])
        both[k] += int(r["pairs_both"])
        per_driver[k].append(float(r["share_units"]))
    return {str(k): {"pairs": pairs[k], "both_warned": _pct(both[k] / pairs[k]),
                     "per_driver": round(100 * mean(per_driver[k]))} for k in sorted(pairs)}


def rebound() -> dict:
    """Share above the limit with the sign on when the old speed comes back after N s (results/rebound.csv)."""
    by = defaultdict(list)
    for r in _rows("rebound.csv"):
        if r["sign"] == "always":
            by[int(float(r["release_after_s"]))].append(float(r["share_over"]))
    return {str(k): _pct(mean(v)) for k, v in sorted(by.items())}


def main() -> None:
    data = {"crossing": crossing(), "histogram": histogram(), "recheck": recheck(), "radio": radio(),
            "rain": rain(), "bend": bend(), "rebound": rebound(), "sourced": SOURCED}
    OUT.write_text("// Written by sim/video_data.py from results/*.csv. Do not edit by hand.\n"
                   f"window.VIDEO = {json.dumps(data, ensure_ascii=False, indent=1)};\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    for src, dst in SHARED.items():
        shutil.copyfile(src, dst)
        print(f"copied {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
