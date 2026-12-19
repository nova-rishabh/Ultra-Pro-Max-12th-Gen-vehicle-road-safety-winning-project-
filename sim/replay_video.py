"""Crossing replay as a video: python sim/replay_video.py [--seed 1] [--minutes 20] [--seconds 40].
Writes results/crossing_replay.mp4 (not committed: *.mp4 is in .gitignore). Needs ffmpeg.

Runs the same traffic twice (posted limit only, then the radar sign on, as sim/experiments.py crossing)
and plays back every reading of the recheck sensor at the crossing as it happens, side by side, with
the running share above the limit. A screen recording for the demo video; every frame comes from the
two runs.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sim import scoring  # noqa: E402
from sim.experiments import RESULTS, SIGN_COLOURS, SIGN_NAMES, crossing_base, driver_label  # noqa: E402
from sim.run import run  # noqa: E402
from velink.config import load_config  # noqa: E402

FPS = 30
REPLAY_OUT = ROOT / "sim" / "out" / "replay"


def readings(seed: int, minutes: float, mode: str) -> list[tuple[float, float]]:
    out = run("village", seed, minutes, {**crossing_base(), "crossing.sign": mode}, out_root=REPLAY_OUT, quiet=True)
    return sorted((e["t"], e["speed_kmh"]) for e in scoring._recheck_passes(scoring.load_run(out)))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--minutes", type=float, default=20.0)
    p.add_argument("--seconds", type=float, default=40.0, help="length of the video")
    a = p.parse_args(argv)

    from matplotlib.animation import FFMpegWriter  # noqa: PLC0415

    from sim.chart_style import COLOURS, figure, tidy  # noqa: PLC0415
    import matplotlib.pyplot as plt  # noqa: PLC0415

    limit = load_config()["rules"]["limit_kmh"]
    data = {mode: readings(a.seed, a.minutes, mode) for mode in ("never", "always")}
    end_s = a.minutes * 60
    frames = int(a.seconds * FPS)
    fig, axes = figure(cols=2, width=12.8, height=7.2)
    axes[1].sharey(axes[0])
    fig.subplots_adjust(left=0.07, right=0.97, top=0.78, bottom=0.15, wspace=0.08)
    fig.text(0.05, 0.94, "Crossing replay", fontsize=24, fontweight="bold", color=COLOURS["ink"])
    fig.text(0.05, 0.885, "The same traffic twice: posted limit only, then the radar sign on. Each dot is one vehicle "
             "at the crossing.", fontsize=12, color=COLOURS["secondary"])
    fig.text(0.05, 0.025, f"Simulation, NH-503 village road, placeholder traffic, seed {a.seed}.\n{driver_label()}.",
             fontsize=8.5, color=COLOURS["secondary"])
    scatters, labels = {}, {}
    for ax, mode in zip(axes, data):
        tidy(ax)
        ax.axhline(limit, color=COLOURS["red"], linestyle=(0, (4, 3)), linewidth=1.4)
        ax.text(0.3, limit + 1, f"Limit {limit:.0f} km/h", color=COLOURS["red"], fontsize=10, fontweight="bold")
        ax.set_xlim(0, a.minutes)
        ax.set_ylim(10, 90)
        ax.set_xlabel("Minutes")
        ax.set_title(SIGN_NAMES[mode], fontsize=13, color=COLOURS["secondary"] if mode == "never" else COLOURS["blue"])
        scatters[mode] = ax.scatter([], [], s=22, color=SIGN_COLOURS[mode], alpha=0.7, linewidths=0)
        labels[mode] = ax.text(0.02, 0.97, "", transform=ax.transAxes, va="top", fontsize=15, fontweight="bold",
                               color=COLOURS["ink"])
    axes[0].set_ylabel("Speed at the crossing, recheck sensor (km/h)")

    writer = FFMpegWriter(fps=FPS, bitrate=5000)
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / "crossing_replay.mp4"
    with writer.saving(fig, str(out), dpi=150):  # 1920 x 1080
        for f in range(frames + FPS * 2):  # hold the last frame for 2 s
            now = min(f / frames, 1.0) * end_s
            for mode, rows in data.items():
                seen = [(t / 60, v) for t, v in rows if t <= now]
                scatters[mode].set_offsets(seen if seen else [[float("nan"), float("nan")]])
                over = sum(v > limit for _, v in seen)
                share = f"{over / len(seen):.0%}" if seen else "–"
                labels[mode].set_text(f"{len(seen)} vehicles, {share} above the limit")
            writer.grab_frame()
    plt.close(fig)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
