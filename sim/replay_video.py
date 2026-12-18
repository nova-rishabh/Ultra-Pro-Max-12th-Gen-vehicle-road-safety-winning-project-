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

    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415
    from matplotlib.animation import FFMpegWriter  # noqa: PLC0415

    limit = load_config()["rules"]["limit_kmh"]
    data = {mode: readings(a.seed, a.minutes, mode) for mode in ("never", "always")}
    end_s = a.minutes * 60
    frames = int(a.seconds * FPS)
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 7.2), dpi=150, sharey=True)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.83, bottom=0.14, wspace=0.08)
    fig.suptitle("Crossing replay: the same traffic, posted limit only (left) and radar sign on (right)",
                 fontsize=14, fontweight="bold")
    fig.text(0.07, 0.02, f"Simulation, NH-503 village road, placeholder traffic, seed {a.seed}.\n{driver_label()}.",
             fontsize=8, color="#444444")
    scatters, labels = {}, {}
    for ax, mode in zip(axes, data):
        ax.axhline(limit, color="#b00020", linestyle="--", linewidth=1.2)
        ax.text(0.3, limit + 1, f"limit {limit:.0f} km/h", color="#b00020", fontsize=10)
        ax.set_xlim(0, a.minutes)
        ax.set_ylim(10, 90)
        ax.set_xlabel("Minutes")
        ax.set_title(SIGN_NAMES[mode], fontsize=12, color=SIGN_COLOURS[mode], fontweight="bold")
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
        scatters[mode] = ax.scatter([], [], s=14, color=SIGN_COLOURS[mode], alpha=0.75)
        labels[mode] = ax.text(0.02, 0.97, "", transform=ax.transAxes, va="top", fontsize=13, fontweight="bold")
    axes[0].set_ylabel("Speed at the crossing, recheck sensor (km/h)")

    writer = FFMpegWriter(fps=FPS, bitrate=4000)
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / "crossing_replay.mp4"
    with writer.saving(fig, str(out), dpi=150):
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
