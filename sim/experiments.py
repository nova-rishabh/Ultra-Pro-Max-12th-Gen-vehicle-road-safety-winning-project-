"""Sweeps: python sim/experiments.py crossing|recheck|crossing_rain|bend|mix|measure|fines|wrongway|offline|rain|all [--seeds N] [--minutes M] [--jobs J].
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
    chart("crossing_rain", [r for r in out if r["sign"] == "always"], "p_detect", ["share_over", "valid_share"],
          "Radar detection rate (rain lowers it)", "Share, radar sign on (mean, min to max)")
    return out


def exp_bend(opts: argparse.Namespace) -> list[dict]:
    """Blind bend, a separate case: drivers warned in time by the roadside units against radar range."""
    grid = [{"radar.range_m": rng} for rng in BEND_RADAR_RANGE]

    def rows(settings: dict, seed: int, r: dict) -> list[dict]:
        return [{"radar_range_m": settings["radar.range_m"], "seed": seed, **scoring.score_mix(r, 0.0, 0.0)}]
    out = collect("curve", grid, opts, rows)
    write_csv(RESULTS / "bend.csv", out)
    chart("bend", out, "radar_range_m", ["share_units"], "Radar range (m)",
          "Drivers in encounters warned in time (no in-car receivers)")
    return out


EXPERIMENTS: dict[str, Callable[[argparse.Namespace], list[dict]]] = {
    "crossing": exp_crossing, "recheck": exp_recheck, "crossing_rain": exp_crossing_rain, "bend": exp_bend,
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
    """Mean over seeds, with the min-to-max range as error bars (TRD section 5)."""
    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for y in ys:
        xs, mean, low, high = _series(rows, x, y)
        if xs:
            ax.errorbar(xs, mean, yerr=[low, high], marker="o", capsize=3, label=y)
    if rows and rows[0].get("placeholder"):
        ax.set_title("PLACEHOLDER road or traffic: not for the README", color="#b00020")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(RESULTS / f"{name}.png", dpi=150)
    plt.close(fig)


SIGN_COLOURS = {"never": "#7a7a7a", "always": "#d97706", False: "#7a7a7a", True: "#d97706"}  # grey off, amber on
SIGN_NAMES = {"never": "Posted limit only", "always": "Radar sign on", False: "Sign-off windows",
              True: "Sign-on windows"}


def _footer(fig: Any, rows: list[dict]) -> None:
    traffic = "PLACEHOLDER traffic (not measured)" if rows and rows[0].get("placeholder") else "measured traffic"
    fig.text(0.01, 0.01, f"Simulation, NH-503 village road, {traffic}. {driver_label()}.",
             fontsize=6.5, color="#444444", wrap=True)


def crossing_chart(rows: list[dict], speeds: list[dict]) -> None:
    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    limit = load_config()["rules"]["limit_kmh"]
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 4.4), gridspec_kw={"width_ratios": [3, 2]})
    bins = list(range(10, 95, 5))
    for mode in CROSSING_MODES:
        vals = [s["speed_kmh"] for s in speeds if s["sign"] == mode]
        left.hist(vals, bins=bins, histtype="step", linewidth=2, color=SIGN_COLOURS[mode],
                  label=f"{SIGN_NAMES[mode]} ({len(vals)} readings)")
    left.axvline(limit, color="#b00020", linestyle="--", linewidth=1)
    left.text(limit + 1, left.get_ylim()[1] * 0.92, f"limit {limit:.0f}", color="#b00020", fontsize=8)
    left.set_xlabel("Speed at the crossing, recheck sensor (km/h)")
    left.set_ylabel("Vehicles, all seeds")
    left.legend(fontsize=8, frameon=False)
    for i, mode in enumerate(CROSSING_MODES):
        vals = [100 * r["share_over"] for r in rows if r["sign"] == mode and not math.isnan(r["share_over"])]
        right.scatter([i] * len(vals), vals, color=SIGN_COLOURS[mode], alpha=0.6, s=18)
        if vals:
            right.hlines(sum(vals) / len(vals), i - 0.25, i + 0.25, color=SIGN_COLOURS[mode], linewidth=3)
    right.set_xticks(range(len(CROSSING_MODES)), [SIGN_NAMES[m] for m in CROSSING_MODES], fontsize=8)
    right.set_xlim(-0.6, len(CROSSING_MODES) - 0.4)
    right.set_ylim(bottom=0)
    right.set_ylabel("Share above the limit at the crossing (%)\none dot per seed, bar = mean")
    for ax in (left, right):
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Same traffic, sign off then on: crossing speeds with the radar sign and zero in-car receivers",
                 fontsize=10)
    _footer(fig, rows)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(RESULTS / "crossing.png", dpi=150)
    plt.close(fig)


def recheck_chart(rows: list[dict]) -> None:
    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    fig, (left, right) = plt.subplots(1, 2, figsize=(9.6, 4.2))
    for ax, key, label in ((left, "share_over", "Share above the limit (%)"),
                           (right, "mean_kmh", "Mean crossing speed (km/h)")):
        for i, state in enumerate((False, True)):
            scale = 100 if key == "share_over" else 1
            vals = [scale * r[key] for r in rows if r["sign_on"] is state and not math.isnan(r[key])]
            ax.scatter([i] * len(vals), vals, color=SIGN_COLOURS[state], alpha=0.6, s=18)
            if vals:
                ax.hlines(sum(vals) / len(vals), i - 0.25, i + 0.25, color=SIGN_COLOURS[state], linewidth=3)
        ax.set_xticks([0, 1], [SIGN_NAMES[False], SIGN_NAMES[True]], fontsize=8)
        ax.set_xlim(-0.6, 1.6)
        ax.set_ylabel(f"{label}\none dot per seed, bar = mean")
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Recheck at the crossing, all vehicles: sign-on windows against sign-off windows", fontsize=10)
    _footer(fig, rows)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(RESULTS / "recheck.png", dpi=150)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    cfg = load_config()
    p = argparse.ArgumentParser(description="VE Link experiments (TRD section 6).")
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
