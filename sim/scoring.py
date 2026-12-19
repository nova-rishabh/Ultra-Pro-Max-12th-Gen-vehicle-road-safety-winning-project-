"""Score one finished run against its ground truth (TRD sections 4 and 5). Used by sim/experiments.py.

Everything the units claim comes from events.jsonl and authority_inbox.jsonl; everything true
comes from truth.csv and encounters.csv.
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from velink.match import Window, crossing_stats, window_of


def load_run(out_dir: Path) -> dict[str, Any]:
    meta = json.loads((out_dir / "run.json").read_text(encoding="utf-8"))
    events = [json.loads(line) for line in (out_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    inbox = [json.loads(line) for line in
             (out_dir / "authority_inbox.jsonl").read_text(encoding="utf-8").splitlines()]
    with open(out_dir / "truth.csv", encoding="utf-8") as f:
        truth = list(csv.DictReader(f))
    encounters: list[dict] = []
    if (out_dir / "encounters.csv").exists():
        with open(out_dir / "encounters.csv", encoding="utf-8") as f:
            encounters = list(csv.DictReader(f))
    return {"meta": meta, "events": events, "inbox": inbox, "truth": truth, "encounters": encounters}


def _true_speeds(truth: list[dict]) -> dict[tuple[str, str], float]:
    return {(r["unit_id"], r["vehicle_id"]): float(r["true_speed_kmh"]) for r in truth}


def _unit_order(meta: dict) -> list[str]:
    return [u["unit_id"] for u in sorted(meta["units"], key=lambda u: u["position_m"])]


# ---------------------------------------------------------------------- measure (who slowed)

def score_measure(run: dict[str, Any]) -> dict[str, Any]:
    """Measured share who slowed (from unit outputs only) against the true share."""
    meta, events = run["meta"], run["events"]
    limit = meta["limit_kmh"]
    order = _unit_order(meta)
    passes = [e for e in events if e["kind"] == "pass"]
    next_unit = dict(zip(order, order[1:]))
    matched_at_next = {(e["matched_src"], e["matched_t"], e["matched_speed_kmh"]): e
                       for e in passes if e.get("matched_src")}
    warned = [e for e in passes if e["warned"] and e["unit"] in next_unit]
    slowed = matched = 0
    matched_vids: set[tuple[str, str]] = set()  # (unit, vid) of warned vehicles the units matched
    for e in warned:
        nxt = matched_at_next.get((e["unit"], e["t"], e["speed_kmh"]))
        if nxt is not None and nxt["unit"] == next_unit[e["unit"]]:
            matched += 1
            slowed += nxt["speed_kmh"] <= limit
            matched_vids.add((e["unit"], e.get("vid")))
    true_slowed, true_warned = _true_slowed(run, next_unit, limit)
    m_slowed, m_total = _true_slowed(run, next_unit, limit, only=matched_vids)
    measured = slowed / matched if matched else math.nan
    true_share = true_slowed / true_warned if true_warned else math.nan
    true_matched = m_slowed / m_total if m_total else math.nan
    return {"warned": len(warned), "matched": matched, "unmatched": len(warned) - matched,
            "measured_share": measured, "true_share": true_share, "error": measured - true_share,
            "true_share_matched": true_matched, "error_matched": measured - true_matched}


def score_matching(run: dict[str, Any]) -> dict[str, int]:
    """How often a match joined two different vehicles, by how it was made. The units can't know this."""
    passes = [e for e in run["events"] if e["kind"] == "pass"]
    at = {(e["unit"], e["t"], e["speed_kmh"]): e["vid"] for e in passes}
    out = dict.fromkeys(("tag_matches", "tag_wrong", "time_matches", "time_wrong", "ambiguous", "no_match"), 0)
    for e in passes:
        if e["match"] in ("ambiguous", "none"):
            out["ambiguous" if e["match"] == "ambiguous" else "no_match"] += 1
        elif e["match"] in ("tag", "time"):
            out[f"{e['match']}_matches"] += 1
            out[f"{e['match']}_wrong"] += at[(e["matched_src"], e["matched_t"], e["matched_speed_kmh"])] != e["vid"]
    return out


def _true_slowed(run: dict[str, Any], next_unit: dict[str, str], limit: float,
                 only: set[tuple[str, str]] | None = None) -> tuple[int, int]:
    """True count of warned vehicles slower than the limit at the next unit (optionally a subset)."""
    speeds = _true_speeds(run["truth"])
    warned = {(e["unit"], e["vid"]) for e in run["events"]
              if e["kind"] == "sign" and e.get("vid") and e["unit"] in next_unit}
    if only is not None:
        warned &= only
    total = slowed = 0
    for unit, vid in warned:
        nxt = speeds.get((next_unit[unit], vid))
        if nxt is None:
            continue
        total += 1
        slowed += nxt <= limit
    return slowed, total


# ---------------------------------------------------------------------- fines

def score_fines(run: dict[str, Any]) -> dict[str, Any]:
    meta, events = run["meta"], run["events"]
    if "relay" in meta:
        raise ValueError("a relay run has no roadside violations to score")
    threshold = meta["limit_kmh"] * (1 + meta["tolerance"])
    speeds = _true_speeds(run["truth"])
    # Two vehicles side by side can cross a line in the same step, so the speed is part of the key.
    pass_vid = {(e["unit"], e["t"], e["speed_kmh"]): e.get("vid") for e in events if e["kind"] == "pass"}
    violations = [e for e in events if e["kind"] == "violation"]
    false_fines = 0
    fined: set[str] = set()
    for v in violations:
        vids = {pass_vid.get(key) for key in zip(v["units"], v["times"], v["speeds"])}
        vid = next(iter(vids)) if len(vids) == 1 else None
        true_ok = vid is not None and all(speeds.get((u, vid), 0.0) > threshold for u in v["units"])
        if true_ok:
            fined.add(vid)
        else:
            false_fines += 1
    repeat = _true_repeat_speeders(run, threshold)
    return {"violations": len(violations), "false_fines": false_fines,
            "true_repeat_speeders_tagged": len(repeat),
            "recall": len(fined & repeat) / len(repeat) if repeat else math.nan}


def _true_repeat_speeders(run: dict[str, Any], threshold: float) -> set[str]:
    order = _unit_order(run["meta"])
    by_vid: dict[str, dict[str, float]] = defaultdict(dict)
    tagged: set[str] = set()
    for r in run["truth"]:
        by_vid[r["vehicle_id"]][r["unit_id"]] = float(r["true_speed_kmh"])
        if r["has_tag"] == "True":
            tagged.add(r["vehicle_id"])
    out = set()
    for vid in tagged:
        fast = [by_vid[vid].get(u, 0.0) > threshold for u in order]
        if any(all(fast[i:i + 3]) for i in range(len(order) - 2)):
            out.add(vid)
    return out


# ---------------------------------------------------------------------- wrong way, offline

def score_wrongway(run: dict[str, Any]) -> dict[str, Any]:
    flagged = {e.get("vid") for e in run["events"] if e["kind"] == "wrong_way"}
    detected = {v for v in flagged if v and v.startswith("ww")}
    return {"injected": run["meta"]["wrong_way_injected"], "detected": len(detected),
            "false_alarms": len(flagged - detected)}


def score_offline(run: dict[str, Any]) -> dict[str, Any]:
    records = [e for e in run["events"] if e["kind"] in ("violation", "wrong_way", "relay_incident")]
    delays = [r["t_received"] - r["t_created"] for r in run["inbox"] if r.get("t_created") is not None]
    return {"records": len(records), "delivered": len(run["inbox"]),
            "median_delay_s": float(np.median(delays)) if delays else math.nan,
            "max_delay_s": max(delays) if delays else math.nan}


# ---------------------------------------------------------------------- mix (curve)

def score_mix(run: dict[str, Any], v2v_share: float, v2v_range_m: float) -> dict[str, Any]:
    """Relabel V2V after the run (TRD section 6 speed-up): traffic doesn't depend on V2V.

    Each driver in an encounter is warned in time (a reaction time before the blind zone), late
    (after that but before entering) or missed, by the roadside units, by V2V, and by both
    together (idea presentation pages 3 and 10).
    """
    encounters = run["encounters"]
    vids = sorted({r["vid_a"] for r in encounters} | {r["vid_b"] for r in encounters})
    rng = np.random.default_rng([run["meta"]["seed"], round(v2v_share * 1000)])
    equipped = dict(zip(vids, rng.random(len(vids)) < v2v_share))
    n = {k: 0 for k in ("sides", "units", "v2v", "both", "late_units", "late_v2v", "late_both")}
    for r in encounters:
        pair_v2v = bool(equipped[r["vid_a"]] and equipped[r["vid_b"]])
        for side in ("a", "b"):
            u = r[f"warned_units_{side}"] == "True"
            v = pair_v2v and float(r[f"dist_{side}_m"]) <= v2v_range_m
            lu = r.get(f"late_units_{side}") == "True"
            lv = pair_v2v and not v and float(r.get(f"dist_enter_{side}_m", "inf")) <= v2v_range_m
            n["sides"] += 1
            n["units"] += u
            n["v2v"] += v
            n["both"] += u or v
            n["late_units"] += lu
            n["late_v2v"] += lv
            n["late_both"] += not (u or v) and (lu or lv)
    sides = n["sides"]
    share = (lambda k: k / sides) if sides else (lambda k: math.nan)
    return {"encounters": len(encounters), "warned_units": n["units"], "warned_v2v": n["v2v"], "warned_both": n["both"],
            "late_units": n["late_units"], "late_v2v": n["late_v2v"], "late_both": n["late_both"],
            "missed_both": sides - n["both"] - n["late_both"],
            "share_units": share(n["units"]), "share_v2v": share(n["v2v"]), "share_both": share(n["both"])}


def score_bend_pairs(run: dict[str, Any]) -> dict[str, Any]:
    """Per encounter (pair of opposing vehicles), not per side: both drivers warned in time by the
    roadside units, only one, or neither. A pair is the unit of risk at the bend (19 Dec review)."""
    counts = {"pairs": 0, "pairs_both": 0, "pairs_one": 0, "pairs_neither": 0}
    for r in run["encounters"]:
        warned = (r["warned_units_a"] == "True") + (r["warned_units_b"] == "True")
        counts["pairs"] += 1
        counts[("pairs_neither", "pairs_one", "pairs_both")[warned]] += 1
    n = counts["pairs"]
    return {**counts, **{f"share_{k}": (counts[k] / n if n else math.nan)
                         for k in ("pairs_both", "pairs_one", "pairs_neither")}}


# ---------------------------------------------------------------------- crossing and recheck (FINAL_PLAN M2, M3)

def _recheck_passes(run: dict[str, Any]) -> list[dict]:
    unit = run["meta"]["crossing"]["recheck_unit"]
    return [e for e in run["events"] if e["kind"] == "pass" and e["unit"] == unit]


def _recheck_truth(run: dict[str, Any]) -> list[dict]:
    unit = run["meta"]["crossing"]["recheck_unit"]
    return [r for r in run["truth"] if r["unit_id"] == unit]


def score_crossing(run: dict[str, Any]) -> dict[str, Any]:
    """What the recheck unit measured at the crossing, over the whole run. Eligible vehicles are all
    that truly crossed its line; the true share over the limit is for comparison only."""
    limit = run["meta"]["limit_kmh"]
    truth = _recheck_truth(run)
    measured = crossing_stats([e["speed_kmh"] for e in _recheck_passes(run)], limit, len(truth))
    true_over = sum(float(r["true_speed_kmh"]) > limit for r in truth)
    signs = [e for e in run["events"] if e["kind"] == "sign" and e["unit"] == run["meta"]["crossing"]["sign_unit"]]
    warnings = len(signs)
    hours = run["meta"].get("minutes", 60.0) / 60.0
    return {**measured, "true_share_over": true_over / len(truth) if truth else math.nan,
            "advisories_per_hour": warnings / hours if hours else math.nan,
            "generic_share": sum(e["text"] == "Slow down" for e in signs) / warnings if warnings else math.nan}


def score_recheck(run: dict[str, Any]) -> list[dict[str, Any]]:
    """Primary: crossing-speed statistics for all vehicles, sign-on windows against sign-off windows.
    Secondary: slowdown between the two units for confident (time) matches only; ambiguous and
    unmatched vehicles counted apart. `wrong_matches` uses the truth, which the units can't see."""
    meta = run["meta"]
    cross, limit = meta["crossing"], meta["limit_kmh"]
    windows = [Window(*w) for w in cross["windows"]]
    # keyed by time and speed: two sign readings can share a timestamp (two lanes, one step)
    vid_at_sign = {(e["t"], e["speed_kmh"]): e.get("vid") for e in run["events"]
                   if e["kind"] == "pass" and e["unit"] == cross["sign_unit"]}
    rows = []
    def state_at(t: float) -> bool | None:
        w = window_of(t, windows, cross["guard_s"])
        return None if w is None else w.sign_on

    for state in (True, False):
        passes = [e for e in _recheck_passes(run) if state_at(e["t"]) is state]
        eligible = sum(state_at(float(r["t_cross"])) is state for r in _recheck_truth(run))
        confident = [e for e in passes if e["match"] == "time"]
        drops = [e["matched_speed_kmh"] - e["speed_kmh"] for e in confident]
        rows.append({"sign_on": state, **crossing_stats([e["speed_kmh"] for e in passes], limit, eligible),
                     "confident": len(confident),
                     "ambiguous": sum(e["match"] == "ambiguous" for e in passes),
                     "unmatched": sum(e["match"] == "none" for e in passes),
                     "mean_slowdown_kmh": float(np.mean(drops)) if drops else math.nan,
                     "wrong_matches": sum(vid_at_sign.get((e["matched_t"], e["matched_speed_kmh"])) != e.get("vid")
                                             for e in confident)})
    return rows
