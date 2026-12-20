"""Every number on the pitch deck, computed from results/*.csv or copied from docs/SOURCES.md.

Each entry is (value shown on the slide, source). deck/build.py writes them all to deck/numbers.csv
so any figure on a slide can be traced to its file and row selection.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"


def _rows(name: str) -> list[dict[str, str]]:
    with (RESULTS / name).open(newline="") as f:
        return list(csv.DictReader(f))


def _r(x: float, nd: int = 1) -> str:
    """Round half up (not Python's half to even), as a person would."""
    return str(Decimal(repr(x)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


def _pct(x: float, nd: int = 1) -> str:
    return _r(100 * x, nd) + "%"


def _avg(rows: list[dict[str, str]], col: str) -> float:
    return mean(float(r[col]) for r in rows)


def _inr(x: int) -> str:
    return f"₹{x:,}"


def compute() -> dict[str, tuple[str, str]]:
    f: dict[str, tuple[str, str]] = {}

    # MoRTH 2024 (docs/SOURCES.md, Road deaths)
    morth = "docs/SOURCES.md: MoRTH, Road Accidents in India 2024"
    f["deaths_2024"] = ("1,77,175", morth + ", total deaths")
    f["overspeed_share"] = ("70.28%", morth + ", Table 3.1 (over-speeding share of deaths)")
    f["overspeed_deaths"] = ("1,24,522", morth + ", Table 3.1")
    f["rural_share"] = ("70.8%", morth + ", Table 7.1 (rural share of deaths)")
    f["rural_deaths"] = ("1,25,422", morth + ", Table 7.1")

    # Crossing replay
    cr = _rows("crossing.csv")
    off = [r for r in cr if r["sign"] == "never"]
    on = {p: [r for r in cr if r["sign"] == "always" and float(r["driver_response"]) == p] for p in (0.2, 0.3, 0.5)}
    src = "results/crossing.csv"
    f["off_share"] = (_pct(_avg(off, "share_over")), src + ": sign=never, mean share_over of 10 seeds")
    f["on_share"] = (_pct(_avg(on[0.3], "share_over")), src + ": sign=always, driver_response=0.3, mean share_over")
    f["off_share_lo"] = (_pct(min(float(r["share_over"]) for r in off)), src + ": sign=never, min share_over")
    f["off_share_hi"] = (_pct(max(float(r["share_over"]) for r in off)), src + ": sign=never, max share_over")
    f["on_share_lo"] = (_pct(min(float(r["share_over"]) for r in on[0.3])), src + ": always/0.3, min share_over")
    f["on_share_hi"] = (_pct(max(float(r["share_over"]) for r in on[0.3])), src + ": always/0.3, max share_over")
    f["off_mean"] = (_r(_avg(off, "mean_kmh"), 1), src + ": sign=never, mean of mean_kmh")
    f["on_mean"] = (_r(_avg(on[0.3], "mean_kmh"), 1), src + ": always/0.3, mean of mean_kmh")
    f["off_p85"] = (_r(_avg(off, "p85_kmh"), 1), src + ": sign=never, mean of p85_kmh")
    f["on_p85"] = (_r(_avg(on[0.3], "p85_kmh"), 1), src + ": always/0.3, mean of p85_kmh")
    f["resp20_share"] = (_pct(_avg(on[0.2], "share_over")), src + ": always/0.2, mean share_over")
    f["resp50_share"] = (_pct(_avg(on[0.5], "share_over")), src + ": always/0.5, mean share_over")
    gap = max(round(abs(float(r["share_over"]) - float(r["true_share_over"])), 4) for p in on for r in on[p])
    f["max_gap_pts"] = (_r(100 * gap, 1), src + ": sign=always, max |share_over - true_share_over| over all rows")
    valid = sum(float(r["valid"]) for r in off + on[0.3]) / sum(float(r["eligible"]) for r in off + on[0.3])
    f["valid_share"] = (_r(100 * valid, 0) + "%", src + ": valid / eligible, never + always/0.3")
    f["generic_share"] = (_r(100 * _avg(on[0.3], "generic_share"), 0) + "%", src + ": always/0.3, mean generic_share")
    f["adv_per_hour"] = (_r(_avg(on[0.3], "advisories_per_hour"), 0), src + ": always/0.3, mean advisories_per_hour")
    f["pts_drop"] = (_r(100 * (_avg(off, "share_over") - _avg(on[0.3], "share_over")), 1),
                     src + ": off_share - on_share, percentage points")

    # Recheck by windows
    rc = _rows("recheck.csv")
    ron = [r for r in rc if r["sign_on"] == "True"]
    roff = [r for r in rc if r["sign_on"] == "False"]
    src = "results/recheck.csv"
    f["win_on_share"] = (_pct(_avg(ron, "share_over")), src + ": sign_on=True, mean share_over")
    f["win_off_share"] = (_pct(_avg(roff, "share_over")), src + ": sign_on=False, mean share_over")
    wrong = sum(float(r["wrong_matches"]) for r in ron) / sum(float(r["confident"]) for r in ron)
    f["wrong_match"] = (_pct(wrong), src + ": sign_on=True, sum wrong_matches / sum confident")

    # Rebound
    rb = _rows("rebound.csv")
    src = "results/rebound.csv"
    for s in (20, 23):
        sel = [r for r in rb if r["sign"] == "always" and float(r["release_after_s"]) == s]
        f[f"rebound_{s}"] = (_pct(_avg(sel, "share_over")), src + f": sign=always, release_after_s={s}, mean share_over")

    # Rain
    rn = _rows("crossing_rain.csv")
    src = "results/crossing_rain.csv"
    r80 = [r for r in rn if float(r["p_detect"]) == 0.8 and r["sign"] == "always"]
    r95 = [r for r in rn if float(r["p_detect"]) == 0.95 and r["sign"] == "always"]
    f["rain_valid"] = (_r(100 * _avg(r80, "valid_share"), 0) + "%", src + ": p_detect=0.8, sign=always, mean valid_share")
    f["rain_share"] = (_pct(_avg(r80, "share_over")), src + ": p_detect=0.8, sign=always, mean share_over")
    f["rain_warn"] = (_r(_avg(r80, "warnings"), 0), src + ": p_detect=0.8, sign=always, mean warnings per hour")
    f["clear_warn"] = (_r(_avg(r95, "warnings"), 0), src + ": p_detect=0.95, sign=always, mean warnings per hour")

    # Blind bend, per pair
    bd = _rows("bend.csv")
    src = "results/bend.csv"
    for rng in (70, 100, 150):
        sel = [r for r in bd if float(r["radar_range_m"]) == rng]
        pairs = sum(float(r["pairs"]) for r in sel)
        f[f"bend_both_{rng}"] = (_pct(sum(float(r["pairs_both"]) for r in sel) / pairs),
                                 src + f": radar_range_m={rng}, sum pairs_both / sum pairs")
    sel = [r for r in bd if float(r["radar_range_m"]) == 70]
    f["bend_neither_70"] = (_pct(sum(float(r["pairs_neither"]) for r in sel) / sum(float(r["pairs"]) for r in sel)),
                            src + ": radar_range_m=70, sum pairs_neither / sum pairs")

    # Radio load: Highest priority, 500 vehicles, mean of 5 seeds
    rl = _rows("radio_load.csv")
    src = "results/radio_load.csv"
    by_mode: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rl:
        if r["priority"] == "highest" and r["vehicles"] == "500":
            by_mode[r["mode"]].append(r)
    modes = {
        "fcfs": "one channel, first come first served", "prio": "priorities",
        "prio3": "priorities + 3 channels", "slots": "priorities + time slots",
        "beacon": "position beacons 10 Hz, first come first served",
        "beacon3": "position beacons 10 Hz + priorities + 3 channels",
    }
    for key, mode in modes.items():
        d = _avg(by_mode[mode], "delivery")
        f[f"radio_{key}"] = ("under 0.1%" if d < 0.001 else _pct(d),
                             src + f": vehicles=500, priority=highest, mode='{mode}', mean delivery of 5 seeds")
        f[f"radio_{key}_raw"] = (f"{100 * d:.4f}", src + f": same row, unrounded percent (bar length)")
    for key in ("fcfs", "prio"):
        f[f"radio_{key}_p95"] = (_r(_avg(by_mode[modes[key]], "p95_delay_ms"), 0) + " ms",
                                 src + f": vehicles=500, highest, mode='{modes[key]}', mean p95_delay_ms")

    lb = {r["sf"]: r for r in _rows("lora_budget.csv")}
    src = "results/lora_budget.csv"
    f["lora_sf7_ms"] = (_r(float(lb["7"]["airtime_ms"]), 0) + " ms", src + ": sf=7, airtime_ms")
    f["lora_sf7_h"] = (lb["7"]["alerts_per_hour"], src + ": sf=7, alerts_per_hour at 1% duty cycle")
    f["lora_sf12_s"] = (_r(float(lb["12"]["airtime_ms"]) / 1000, 2) + " s", src + ": sf=12, airtime_ms")
    f["lora_sf12_h"] = (lb["12"]["alerts_per_hour"], src + ": sf=12, alerts_per_hour at 1% duty cycle")

    bench = _rows("VehiLink_Three_Run_Results.csv")
    src = "results/VehiLink_Three_Run_Results.csv"
    for col in ("attempts", "unique_received", "duplicates"):
        f["bench_" + col] = (str(sum(int(r[col]) for r in bench)), src + ": sum of " + col)
    for row in bench:
        f["bench_" + row["mode"].lower()] = (row["unique_received"], src + ": unique_received, " + row["mode"])

    # Parts (docs/SOURCES.md part prices and hardware revision; README section 5)
    src = "docs/SOURCES.md part prices (18 Dec) and hardware revision (19 Dec); README section 5"
    sign = 412 + 876 + 775 + 4 * 590 + 1439
    recheck = 412 + 876 + 775 + 1439
    f["cost_sign"] = (_inr(sign), src + ": ESP32 412 + radar 876 + LoRa 775 + 4 x P10 590 + 20 W panel 1,439")
    f["cost_recheck"] = (_inr(recheck), src + ": ESP32 412 + radar 876 + LoRa 775 + 20 W panel 1,439")
    f["cost_site"] = (_inr(sign + recheck), src + ": sign + recheck, before battery")
    battery = 2049
    f["battery"] = (_inr(battery), src + ": team battery allowance per unit")
    f["with_batteries"] = (_inr(sign + recheck + 2 * battery), src + ": site + two battery allowances")
    f["cost_box"] = (_inr(412 + 167 + 27), src + ": ESP32 412 + OLED 167 + buzzer 27")

    f["v2v_rule"] = ("3 Aug 2026 draft; new vehicles from 1 Oct 2028; 5.875 to 5.925 GHz",
                     "docs/SOURCES.md: 2028 V2V (draft rule, not a final notification)")
    f["box_size"] = ("88 × 55 × 25.5 mm", "docs/SOURCES.md: VehiLink Box Guide rev. 01, CAD model")
    return f
