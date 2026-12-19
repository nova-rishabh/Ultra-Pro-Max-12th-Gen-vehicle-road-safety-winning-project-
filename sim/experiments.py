"""Sweeps: python sim/experiments.py crossing|recheck|rebound|crossing_rain|bend|mix|measure|fines|wrongway|offline|rain|all [--seeds N] [--minutes M] [--jobs J].
Writes results/<name>.csv and .png (TRD section 6). T23.

Every row carries `placeholder`: True while the road network or the traffic is a placeholder.
Rows with placeholder = True must never be quoted in the README, deck or video.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import multiprocessing as mp
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sim import scoring  # noqa: E402
from sim.chart_style import COLOURS, end_label, figure, finish  # noqa: E402
from sim.run import OUT_ROOT, load_scenario, run, warn_placeholders  # noqa: E402
from sim.traffic import load_traffic  # noqa: E402
from velink.config import load_config  # noqa: E402

RESULTS = ROOT / "results"
SWEEP_RUNS = OUT_ROOT / "sweeps"  # apart from single runs, so the dashboard never opens on a sweep run

# Sweep levels (TRD section 6 and docs/ASSUMPTIONS.md ranges).
MIX_SHARES = [0.0, 0.1, 0.25, 0.5, 1.0]
COMPLIANCE_LEVELS = [0.0, 0.25, 0.5, 0.75, 1.0]
FINES_RADAR_SD = [0.5, 1.0, 2.0, 3.0]
FINES_TAG_READ = [0.7, 0.9, 1.0]
FINES_VOLUME = [1.0, 2.0]
WRONGWAY_RATES = [2.0, 5.0, 10.0, 20.0]
OFFLINE_LOSS = [0.0, 0.05, 0.1, 0.2]
RAIN_P_DETECT_WORST = 0.6  # the low end of the range in docs/ASSUMPTIONS.md

RowFn = Callable[[dict[str, Any], int, dict[str, Any]], list[dict[str, Any]]]


def _job(args: tuple[str, int, float, dict[str, Any]]) -> Path:
    scenario, seed, minutes, overrides = args
    return run(scenario, seed, minutes, overrides, out_root=SWEEP_RUNS, quiet=True)


_finished: dict[tuple[str, int, float, str], Path] = {}  # runs already made by this command


def _run_key(task: tuple[str, int, float, dict[str, Any]]) -> tuple[str, int, float, str]:
    """Runs with the same key are the same simulation: settings equal to the default don't count."""
    scenario, seed, minutes, settings = task
    config = load_config()
    changed = {k: v for k, v in settings.items() if config[k.split(".", 1)[0]][k.split(".", 1)[1]] != v}
    return scenario, seed, minutes, json.dumps(changed, sort_keys=True)


def run_grid(scenario: str, grid: list[dict[str, Any]], seeds: list[int], minutes: float,
             jobs: int) -> list[tuple[dict[str, Any], int, Path]]:
    """Run every (settings, seed) pair, in parallel processes (libsumo is one sim per process).

    Several experiments include the default settings; `all` runs those once and reuses them.
    """
    tasks = [(scenario, seed, minutes, settings) for settings in grid for seed in seeds]
    keys = [_run_key(t) for t in tasks]
    new = {k: t for k, t in zip(keys, tasks) if k not in _finished}
    if jobs > 1 and len(new) > 1:
        with mp.get_context("spawn").Pool(min(jobs, len(new))) as pool:
            outs = pool.map(_job, new.values(), chunksize=1)
    else:
        outs = [_job(t) for t in new.values()]
    _finished.update(zip(new, outs))
    return [(t[3], t[1], _finished[k]) for t, k in zip(tasks, keys)]


def is_placeholder(scenario: str) -> bool:
    return load_traffic(scenario)["source"] == "placeholder" or bool(
        load_scenario(scenario).get("placeholder_network"))


def collect(scenario: str, grid: list[dict[str, Any]], opts: argparse.Namespace, row_for: RowFn) -> list[dict]:
    flag = is_placeholder(scenario)
    rows = []
    for settings, seed, out in run_grid(scenario, grid, opts.seeds, opts.minutes, opts.jobs):
        rows += [{**row, "placeholder": flag} for row in row_for(settings, seed, scoring.load_run(out))]
    return rows


# ---------------------------------------------------------------------- experiments

def mix_rows(opts: argparse.Namespace, extra: dict[str, Any] | None = None) -> list[dict]:
    v2v_range = load_config()["v2v"]["range_m"]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"v2v_share": share, "seed": seed, **scoring.score_mix(r, share, v2v_range)}
                for share in MIX_SHARES]
    return collect("curve", [dict(extra or {})], opts, rows)


def exp_mix(opts: argparse.Namespace) -> list[dict]:
    out = mix_rows(opts)
    write_csv(RESULTS / "mix.csv", out)
    chart("mix", out, "v2v_share", ["share_units", "share_v2v", "share_both"],
          "Share of V2V-equipped vehicles", "Share of drivers in encounters warned in time")
    return out


def exp_measure(opts: argparse.Namespace) -> list[dict]:
    grid = [{"drivers.true_compliance": c} for c in COMPLIANCE_LEVELS]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"true_compliance": settings["drivers.true_compliance"], "seed": seed, **scoring.score_measure(r),
                 **scoring.score_matching(r)}]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "measure.csv", out)
    chart("measure", out, "true_compliance", ["measured_share", "true_share"],
          "Share of warned drivers who comply (input)", "Share who slowed at the next unit")
    return out


def fines_rows(opts: argparse.Namespace, grid: list[dict[str, Any]]) -> list[dict]:
    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"radar_speed_sd_kmh": settings["radar.speed_sd_kmh"], "tag_read_p": settings["fastag.read_p"],
                 "volume_factor": settings["sim.volume_factor"], "seed": seed, **scoring.score_fines(r)}]
    return collect("village", grid, opts, rows)


def exp_fines(opts: argparse.Namespace) -> list[dict]:
    grid = [{"radar.speed_sd_kmh": sd, "fastag.read_p": p, "sim.volume_factor": vol}
            for sd, p, vol in itertools.product(FINES_RADAR_SD, FINES_TAG_READ, FINES_VOLUME)]
    out = fines_rows(opts, grid)
    write_csv(RESULTS / "fines.csv", out)
    chart("fines", out, "radar_speed_sd_kmh", ["false_fines", "violations"],
          "Radar speed noise, standard deviation (km/h)", "Records per run (all read rates and volumes)")
    return out


def exp_wrongway(opts: argparse.Namespace) -> list[dict]:
    grid = [{"sim.wrong_way_per_hour": rate} for rate in WRONGWAY_RATES]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"rate": settings["sim.wrong_way_per_hour"], "seed": seed, **scoring.score_wrongway(r)}]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "wrongway.csv", out)
    chart("wrongway", out, "rate", ["injected", "detected", "false_alarms"],
          "Wrong-way vehicles injected per hour", "Vehicles per run")
    return out


def exp_offline(opts: argparse.Namespace) -> list[dict]:
    grid = [{"lora.loss": loss} for loss in OFFLINE_LOSS]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"loss": settings["lora.loss"], "seed": seed, **scoring.score_offline(r)}]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "offline.csv", out)
    chart("offline", out, "loss", ["median_delay_s", "max_delay_s"],
          "LoRa packet loss per attempt", "Record delay to the gateway (s)")
    return out


def exp_rain(opts: argparse.Namespace) -> list[dict]:
    """Experiments 1 and 3 with lower radar detection; fines at the default noise, read rate and volume."""
    cfg = load_config()
    base = {"radar.speed_sd_kmh": cfg["radar"]["speed_sd_kmh"], "fastag.read_p": cfg["fastag"]["read_p"],
            "sim.volume_factor": 1.0}
    out: list[dict] = []
    for p in (RAIN_P_DETECT_WORST, cfg["radar"]["p_detect_rain"], cfg["radar"]["p_detect"]):
        out += [{"p_detect": p, "experiment": "mix", **r} for r in mix_rows(opts, {"radar.p_detect": p})]
        out += [{"p_detect": p, "experiment": "fines", **r}
                for r in fines_rows(opts, [{**base, "radar.p_detect": p}])]
    write_csv(RESULTS / "rain.csv", out)
    chart("rain", [r for r in out if r["experiment"] == "mix" and r["v2v_share"] == 0.0], "p_detect",
          ["share_units"], "Radar detection rate", "Drivers in encounters warned in time (no V2V)")
    return out


# ---------------------------------------------------------------------- crossing and recheck (FINAL_PLAN M2, M3)

CROSSING_MODES = ["never", "always"]  # posted limit only, then the radar sign on; zero in-car receivers


def crossing_base() -> dict[str, Any]:
    """The crossing runs: a sign unit and a recheck unit, no FASTag anywhere (FINAL_PLAN section 1)."""
    return {"crossing.enabled": True, "stretch.units": 2, "fastag.read_p": 0.0,
            "drivers.true_compliance": load_config()["crossing"]["compliance"]}


def driver_label() -> str:
    cfg = load_config()
    d = cfg["drivers"]
    return (f"Driver response is a simulation assumption: {cfg['crossing']['compliance']:.0%} of warned drivers "
            f"slow to {d['slow_target_low']:.0%} to {d['slow_target_high']:.0%} of the limit, set from NHTSA "
            "DOT HS 813 170-A (docs/ASSUMPTIONS.md)")


def exp_crossing(opts: argparse.Namespace) -> list[dict]:
    """The same traffic twice per seed: posted limit only, then the radar sign on. The sign-on run is
    repeated at the ends of the driver-response range; the chart shows the central assumption."""
    cfg = load_config()["crossing"]
    central = cfg["compliance"]
    grid = [{**crossing_base(), "crossing.sign": "never"}]
    grid += [{**crossing_base(), "crossing.sign": "always", "drivers.true_compliance": c}
             for c in sorted({central, *cfg["compliance_range"]})]
    speeds: list[dict] = []

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        mode = settings["crossing.sign"]
        response = settings["drivers.true_compliance"] if mode == "always" else 0.0
        if response in (0.0, central):
            speeds.extend({"sign": mode, "seed": seed, "speed_kmh": e["speed_kmh"]}
                          for e in scoring._recheck_passes(r))
        return [{"sign": mode, "driver_response": response, "seed": seed, **scoring.score_crossing(r)}]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "crossing.csv", out)
    write_csv(RESULTS / "crossing_speeds.csv", speeds)
    crossing_chart([r for r in out if r["driver_response"] in (0.0, central)], speeds)
    return out


def exp_recheck(opts: argparse.Namespace) -> list[dict]:
    """One run per seed with alternating sign-on and sign-off windows, scored by window."""
    grid = [{**crossing_base(), "crossing.sign": "windows"}]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"seed": seed, **row} for row in scoring.score_recheck(r)]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "recheck.csv", out)
    recheck_chart(out)
    return out


REBOUND_RELEASE_S = [8.0, 16.0, 20.0, 23.0]  # around the 22.5 s a responder needs for 250 m at 40 km/h


def exp_rebound(opts: argparse.Namespace) -> list[dict]:
    """Drivers who speed up again: the sign on at the central response, with each responder's old
    maximum restored this long after the warning. Release 0 is the central case (cap kept)."""
    grid = [{**crossing_base(), "crossing.sign": "never"}, {**crossing_base(), "crossing.sign": "always"}]
    grid += [{**crossing_base(), "crossing.sign": "always", "drivers.release_after_s": r} for r in REBOUND_RELEASE_S]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"sign": settings["crossing.sign"], "release_after_s": settings.get("drivers.release_after_s", 0.0),
                 "seed": seed, **scoring.score_crossing(r)}]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "rebound.csv", out)
    return out


RAIN_P_DETECT = [0.6, 0.8, 0.95]  # worst case, heavy rain, clear (docs/ASSUMPTIONS.md)
BEND_RADAR_RANGE = [70.0, 100.0, 150.0]  # FINAL_PLAN S5


def exp_crossing_rain(opts: argparse.Namespace) -> list[dict]:
    """Where the crossing fails: lower radar detection in rain means fewer warnings and fewer readings."""
    grid = [{**crossing_base(), "crossing.sign": mode, "radar.p_detect": p}
            for p in RAIN_P_DETECT for mode in CROSSING_MODES]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        warned = sum(1 for e in r["events"] if e["kind"] == "sign")
        return [{"p_detect": settings["radar.p_detect"], "sign": settings["crossing.sign"], "seed": seed,
                 "warnings": warned, **scoring.score_crossing(r)}]
    out = collect("village", grid, opts, rows)
    write_csv(RESULTS / "crossing_rain.csv", out)
    rain_chart(out)
    return out


def exp_bend(opts: argparse.Namespace) -> list[dict]:
    """Blind bend, a separate case: drivers warned in time by the roadside units against radar range."""
    grid = [{"radar.range_m": rng} for rng in BEND_RADAR_RANGE]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"radar_range_m": settings["radar.range_m"], "seed": seed, **scoring.score_mix(r, 0.0, 0.0),
                 **scoring.score_bend_pairs(r)}]
    out = collect("curve", grid, opts, rows)
    write_csv(RESULTS / "bend.csv", out)
    bend_chart(out)
    return out


EXPERIMENTS: dict[str, Callable[[argparse.Namespace], list[dict]]] = {
    "crossing": exp_crossing, "recheck": exp_recheck, "rebound": exp_rebound, "crossing_rain": exp_crossing_rain, "bend": exp_bend,
    "fines": exp_fines, "measure": exp_measure, "mix": exp_mix,
    "offline": exp_offline, "rain": exp_rain, "wrongway": exp_wrongway,
}


# ---------------------------------------------------------------------- output

def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns: list[str] = []
    for r in rows:
        columns += [k for k in r if k not in columns]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({k: _fmt(v) for k, v in r.items()})


def _fmt(v: Any) -> Any:
    if isinstance(v, float):
        return "" if math.isnan(v) else round(v, 4)
    return v


def _series(rows: list[dict], x: str, y: str) -> tuple[list[float], list[float], list[float], list[float]]:
    groups: dict[float, list[float]] = {}
    for r in rows:
        val = r.get(y)
        if isinstance(val, (int, float)) and not (isinstance(val, float) and math.isnan(val)):
            groups.setdefault(r[x], []).append(float(val))
    xs = sorted(groups)
    mean = [sum(groups[k]) / len(groups[k]) for k in xs]
    low = [m - min(groups[k]) for m, k in zip(mean, xs)]
    high = [max(groups[k]) - m for m, k in zip(mean, xs)]
    return xs, mean, low, high


def chart(name: str, rows: list[dict], x: str, ys: list[str], xlabel: str, ylabel: str) -> None:
    """Mean over seeds, with the min-to-max range as a band (TRD section 5). Earlier experiments use it."""
    fig, ax = figure(width=9.0, height=5.4)
    palette = [COLOURS[c] for c in ("blue", "orange", "green", "purple", "red")]
    for y, colour in zip(ys, palette):
        xs, mean, low, high = _series(rows, x, y)
        if xs:
            ax.fill_between(xs, [m - lo for m, lo in zip(mean, low)], [m + h for m, h in zip(mean, high)],
                            color=colour, alpha=0.12, linewidth=0)
            ax.plot(xs, mean, marker="o", color=colour)
            end_label(ax, xs[-1], mean[-1], y.replace("_", " "), colour)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    flag = "PLACEHOLDER traffic. " if rows and rows[0].get("placeholder") else ""
    finish(fig, RESULTS / f"{name}.png", name.replace("_", " ").capitalize(), ylabel,
           f"{flag}Simulation; mean of seeds, band = lowest to highest seed.", right=0.82)


SIGN_COLOURS = {"never": COLOURS["off"], "always": COLOURS["blue"], False: COLOURS["off"], True: COLOURS["blue"]}
SIGN_NAMES = {"never": "Posted limit only", "always": "Radar sign on", False: "Sign-off windows",
              True: "Sign-on windows"}


def _note(rows: list[dict]) -> str:
    traffic = "placeholder traffic (not measured)" if rows and rows[0].get("placeholder") else "measured traffic"
    return f"Simulation, NH-503 village road, {traffic}. {driver_label()}."


def _mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else math.nan


def _strip(ax: Any, groups: list[tuple[str, list[float], str]], fmt: str, ylim: tuple[float, float]) -> None:
    """One dot per seed, a short bar at the mean, and the mean written large above each group."""
    import numpy as np  # noqa: PLC0415
    rng = np.random.default_rng(0)
    for i, (label, vals, colour) in enumerate(groups):
        if not vals:
            continue
        ax.scatter(i + rng.uniform(-0.12, 0.12, len(vals)), vals, s=30, color=colour, alpha=0.55, linewidths=0)
        m = _mean(vals)
        ax.hlines(m, i - 0.26, i + 0.26, color=colour, linewidth=3, capstyle="round")
        ax.text(i, max(vals) + (ylim[1] - ylim[0]) * 0.05, fmt.format(m), ha="center", va="bottom",
                fontsize=22, fontweight="bold", color=colour if colour != COLOURS["off"] else COLOURS["secondary"])
    ax.set_xticks(range(len(groups)), [g[0] for g in groups])
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.set_ylim(*ylim)


def crossing_chart(rows: list[dict], speeds: list[dict]) -> None:
    limit = load_config()["rules"]["limit_kmh"]
    fig, (left, right) = figure(cols=2, width=11.5, height=5.8, ratios=[1.75, 1])
    bins = list(range(10, 94, 4))
    for mode in CROSSING_MODES:
        vals = [s["speed_kmh"] for s in speeds if s["sign"] == mode]
        colour = SIGN_COLOURS[mode]
        left.hist(vals, bins=bins, histtype="stepfilled", color=colour, alpha=0.18)
        left.hist(vals, bins=bins, histtype="step", color=colour, linewidth=2)
    top = left.get_ylim()[1]
    left.axvline(limit, color=COLOURS["red"], linestyle=(0, (4, 3)), linewidth=1.4)
    left.text(limit + 1.2, top * 0.97, f"Limit {limit:.0f} km/h", color=COLOURS["red"], fontsize=9,
              fontweight="bold", va="top")
    left.text(0.98, 0.93, "Radar sign on", transform=left.transAxes, ha="right", color=COLOURS["blue"],
              fontsize=10, fontweight="bold")
    left.text(0.98, 0.85, "Posted limit only", transform=left.transAxes, ha="right", color=COLOURS["secondary"],
              fontsize=10, fontweight="bold")
    left.set_title("Speed at the crossing")
    left.set_xlabel("km/h, measured by the recheck sensor")
    left.set_ylabel("Vehicles, all seeds")
    shares = {m: [100 * r["share_over"] for r in rows if r["sign"] == m and not math.isnan(r["share_over"])]
              for m in CROSSING_MODES}
    _strip(right, [(SIGN_NAMES[m], shares[m], SIGN_COLOURS[m]) for m in CROSSING_MODES], "{:.0f}%", (0, 100))
    right.set_title("Above the limit, per seed")
    right.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    off, on = _mean(shares["never"]), _mean(shares["always"])
    finish(fig, RESULTS / "crossing.png", f"With the radar sign, vehicles above the limit fall from {off:.0f}% to {on:.0f}%",
           "The same traffic, replayed twice per seed: posted limit only, then the radar sign on. No equipment in any car.",
           _note(rows))


def recheck_chart(rows: list[dict]) -> None:
    fig, (left, right) = figure(cols=2, width=11.0, height=5.6)
    groups = lambda key, scale: [(SIGN_NAMES[s], [scale * r[key] for r in rows  # noqa: E731
                                                  if r["sign_on"] is s and not math.isnan(r[key])], SIGN_COLOURS[s])
                                 for s in (False, True)]
    share = groups("share_over", 100)
    _strip(left, share, "{:.0f}%", (0, 100))
    left.set_title("Above the limit")
    left.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    speed = groups("mean_kmh", 1)
    lo = min(min(g[1]) for g in speed if g[1]) - 2
    _strip(right, speed, "{:.1f}", (lo, lo + 9))
    right.set_title("Mean crossing speed, km/h")
    finish(fig, RESULTS / "recheck.png",
           f"Recheck: {_mean(share[1][1]):.0f}% above the limit with the sign on, {_mean(share[0][1]):.0f}% with it off",
           "One run per seed; the sign switches on and off every 10 minutes. All vehicles at the crossing are counted.",
           _note(rows))


def rain_chart(rows: list[dict]) -> None:
    fig, ax = figure(width=9.5, height=5.6)
    levels = sorted({r["p_detect"] for r in rows})
    xs = list(range(len(levels)))
    on = [r for r in rows if r["sign"] == "always"]
    lines = (("share_over", "Above the limit, sign on", COLOURS["blue"]),
             ("valid_share", "Vehicles with a reading", COLOURS["secondary"]))
    for (key, label, colour), dy in zip(lines, (11, -18)):  # labels above one line, below the other
        ys = [100 * _mean([r[key] for r in on if r["p_detect"] == p]) for p in levels]
        ax.plot(xs, ys, marker="o", color=colour, markersize=7)
        for x, y in zip(xs, ys):
            ax.annotate(f"{y:.0f}%", (x, y), xytext=(0, dy), textcoords="offset points", ha="center",
                        va="center", fontsize=9, color=colour, fontweight="bold")
        end_label(ax, xs[-1] + 0.05, ys[-1], label, colour)
    ax.set_xticks(xs, [f"{100 * p:.0f}%" for p in levels])
    ax.set_xlabel("Radar detection rate (heavy rain about 80%, worst case 60%)")
    ax.set_ylim(0, 105)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    finish(fig, RESULTS / "crossing_rain.png", "Rain: fewer readings, and more vehicles over the limit",
           "Crossing with the radar sign on, as the radar misses more vehicles.", _note(rows), right=0.78)


def bend_chart(rows: list[dict]) -> None:
    fig, ax = figure(width=9.5, height=5.6)
    xs, mean, low, high = _series(rows, "radar_range_m", "share_units")
    pct = [100 * m for m in mean]
    ax.fill_between(xs, [100 * (m - lo) for m, lo in zip(mean, low)], [100 * (m + h) for m, h in zip(mean, high)],
                    color=COLOURS["blue"], alpha=0.12, linewidth=0)
    ax.plot(xs, pct, marker="o", color=COLOURS["blue"], markersize=7)
    for x, y in zip(xs, pct):
        ax.annotate(f"{y:.0f}%", (x, y), xytext=(0, 10), textcoords="offset points", ha="center", fontsize=11,
                    color=COLOURS["blue"], fontweight="bold")
    ax.set_xticks(xs, [f"{x:.0f} m" for x in xs])
    ax.set_xlabel("Radar range")
    ax.set_ylabel("Drivers in an encounter warned in time")
    ax.set_ylim(0, 105)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    flag = "placeholder traffic (not measured)" if rows and rows[0].get("placeholder") else "measured traffic"
    finish(fig, RESULTS / "bend.png", "Blind bend: a longer radar range warns more drivers in time",
           "NH-5 at Kharaban. Roadside units only, no in-car receivers. Band = lowest to highest seed.",
           f"Simulation, {flag}. 70 m is users' reported range for the HLK-LD2451, not our measurement.")


def main(argv: list[str] | None = None) -> int:
    cfg = load_config()
    p = argparse.ArgumentParser(description="VehiLink experiments (TRD section 6).")
    p.add_argument("name", choices=[*EXPERIMENTS, "all"])
    p.add_argument("--seeds", type=int, default=len(cfg["sim"]["seeds"]), help="how many seeds, from 1")
    p.add_argument("--minutes", type=float, default=cfg["sim"]["minutes"])
    p.add_argument("--jobs", type=int, default=max(1, (mp.cpu_count() or 2) - 1))
    opts = p.parse_args(argv)
    opts.seeds = list(range(1, opts.seeds + 1))
    for scenario in ("village", "curve"):
        warn_placeholders(load_traffic(scenario), load_scenario(scenario))
    for name in (list(EXPERIMENTS) if opts.name == "all" else [opts.name]):
        rows = EXPERIMENTS[name](opts)
        print(f"results/{name}.csv: {len(rows)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
