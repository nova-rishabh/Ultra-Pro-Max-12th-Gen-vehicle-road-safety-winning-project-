"""Channel load, message priorities and duty cycle: python sim/radio_load.py [--seeds N] [--jobs J].
Writes results/radio_load.csv, results/lora_budget.csv and results/radio_load.png (FINAL_PLAN M4).

ESP-NOW between retrofit boxes: every vehicle hears every other (no hidden vehicles), all alerts
are the same size, and time runs in slots of one frame. A vehicle with an alert waiting sends it in
a slot with probability 1/cw; a slot with two or more senders on the same channel is lost for all
of them (broadcast, no acknowledgement, no capture), and each sender doubles its window (binary
exponential backoff, reset after a success). Modes add (i) priority queuing with shorter windows for
higher levels, (ii) several channels (vehicles split evenly), or short time slots (each vehicle draws
one slot per frame and sends only in it, with probability tdma_send_p). Simplifications:
docs/ASSUMPTIONS.md.

LoRa between sign units: Semtech time on air (velink.lora.airtime_s) and the duty-cycle limit give
how many alerts per hour one unit may send.
"""

from __future__ import annotations

import argparse
import heapq
import math
import multiprocessing as mp
import sys
from collections import deque
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from velink.config import load_config  # noqa: E402
from velink.lora import airtime_s  # noqa: E402
from velink.messages import Priority  # noqa: E402

RESULTS = ROOT / "results"
BITS_PER_BYTE = 8
S_PER_HOUR = 3600
LEVELS = list(Priority)
NAMES = {p: p.name.lower() for p in LEVELS}

# (label, priority queuing, channels, time slots, position beacons)
MODES = [
    ("one channel, first come first served", False, 1, False, False),
    ("priorities", True, 1, False, False),
    ("3 channels", False, 3, False, False),
    ("priorities + 3 channels", True, 3, False, False),
    ("priorities + time slots", True, 1, True, False),
    ("position beacons 10 Hz, first come first served", False, 1, False, True),
    ("position beacons 10 Hz + priorities", True, 1, False, True),
    ("position beacons 10 Hz + priorities + 3 channels", True, 3, False, True),
]


def espnow_frame_s(payload_bytes: int, cfg: dict[str, Any]) -> float:
    return cfg["preamble_s"] + (payload_bytes + cfg["mac_overhead_bytes"]) * BITS_PER_BYTE / cfg["bitrate_bps"]


def lora_messages_per_hour(payload_bytes: int, duty_cycle: float, sf: int, bw_hz: float = 125e3) -> int:
    return int(duty_cycle * S_PER_HOUR / airtime_s(payload_bytes, sf=sf, bw_hz=bw_hz))


def _arrivals(n: int, cfg: dict[str, Any], beacons: bool, rng: np.random.Generator) -> list[tuple[float, int, int]]:
    """(time, vehicle, priority) for every alert made in the run, in time order."""
    rates = {p: cfg[f"rate_{NAMES[p]}"] for p in LEVELS}
    if beacons:
        rates[Priority.LOW] += cfg["beacon_hz"]
    out: list[tuple[float, int, int]] = []
    for p, rate in rates.items():
        count = rng.poisson(rate * n * cfg["seconds"])
        out += zip(rng.uniform(0, cfg["seconds"], count).tolist(), rng.integers(0, n, count).tolist(),
                   [int(p)] * count)
    return sorted(out)


class _Queues:
    """One send queue per vehicle: by priority then age, or first come first served."""

    def __init__(self, n: int, priority: bool):
        self.priority = priority
        self.q: list[Any] = [[] if priority else deque() for _ in range(n)]

    def push(self, v: int, item: tuple[int, float, float]) -> None:  # (priority, created, expires)
        if self.priority:
            heapq.heappush(self.q[v], item)
        else:
            self.q[v].append(item)

    def head(self, v: int, now: float) -> tuple[int, float, float] | None:
        """The next alert to send. Alerts that expired while waiting are dropped (TxQueue's rule)."""
        q = self.q[v]
        while q and q[0][2] <= now:
            self.pop(v)
        return q[0] if q else None

    def pop(self, v: int) -> None:
        if self.priority:
            heapq.heappop(self.q[v])
        else:
            self.q[v].popleft()


def simulate(n: int, cfg: dict[str, Any], priority: bool, channels: int, slots: bool,
             rng: np.random.Generator, beacons: bool = False) -> dict[Priority, dict[str, float]]:
    """Delivery and delay by priority for `n` vehicles in range. Only alerts whose lifetime ends
    inside the run are scored; delivered = sent alone in its slot and channel before it expired."""
    frame = espnow_frame_s(cfg["alert_bytes"], cfg)
    life = {int(p): cfg[f"life_{NAMES[p]}"] for p in LEVELS}
    send_p = {int(p): 1.0 / (cfg[f"cw_{NAMES[p]}"] if priority else cfg["cw_fifo"]) for p in LEVELS}
    tdma = int(cfg["tdma_slots"]) if slots else 0
    queues, waiting = _Queues(n, priority), set()
    arrivals = _arrivals(n, cfg, beacons, rng)
    my_slot = rng.integers(0, max(tdma, 1), n).tolist()
    stage = [0] * n  # backoff stage of each vehicle's current head alert
    stage_for: list[tuple[int, float, float] | None] = [None] * n  # the alert that stage belongs to
    delivered: list[tuple[int, float, float]] = []  # (priority, created, delay)
    nxt = 0
    for step in range(int(cfg["seconds"] / frame)):
        now = step * frame
        while nxt < len(arrivals) and arrivals[nxt][0] <= now:
            t, v, p = arrivals[nxt]
            queues.push(v, (p, t, t + life[p]))
            waiting.add(v)
            nxt += 1
        senders: dict[int, list[int]] = {}
        for v in sorted(waiting):  # sorted: the same seed gives the same run
            head = queues.head(v, now)
            if head is None:
                waiting.discard(v)
            else:
                if stage_for[v] != head:  # a new head alert starts with a fresh window
                    stage_for[v], stage[v] = head, 0
                if not _sends(v, step, head[0], tdma, my_slot, stage, send_p, cfg, rng):
                    continue
                senders.setdefault(v % channels, []).append(v)
        for group in senders.values():
            if len(group) == 1:
                v = group[0]
                p, created, _ = queues.q[v][0]
                queues.pop(v)
                stage[v] = 0
                delivered.append((p, created, now + frame - created))
            else:
                for v in group:
                    stage[v] = min(stage[v] + 1, cfg["backoff_max_stage"])
    return _summary(arrivals, delivered, life, cfg["seconds"])


def _sends(v: int, step: int, level: int, tdma: int, my_slot: list[int], stage: list[int],
           send_p: dict[int, float], cfg: dict[str, Any], rng: np.random.Generator) -> bool:
    if tdma:
        return my_slot[v] == step % tdma and rng.random() < cfg["tdma_send_p"]
    return rng.random() < send_p[level] / 2 ** stage[v]


def _summary(arrivals: list[tuple[float, int, int]], delivered: list[tuple[int, float, float]],
             life: dict[int, float], seconds: float) -> dict[Priority, dict[str, float]]:
    out = {}
    for p in LEVELS:
        cutoff = seconds - life[int(p)]
        sent = sum(1 for t, _, q in arrivals if q == p and t < cutoff)
        delays = [d for q, c, d in delivered if q == p and c < cutoff]
        out[p] = {"sent": sent, "delivered": len(delays),
                  "delivery": len(delays) / sent if sent else math.nan,
                  "median_delay_ms": 1000 * float(np.median(delays)) if delays else math.nan,
                  "p95_delay_ms": 1000 * float(np.percentile(delays, 95)) if delays else math.nan}
    return out


def _job(args: tuple[int, int, int]) -> list[dict[str, Any]]:
    n, mode_index, seed = args
    cfg = load_config()["radio_load"]
    label, priority, channels, slots, beacons = MODES[mode_index]
    res = simulate(n, cfg, priority, channels, slots, np.random.default_rng(seed), beacons)
    return [{"vehicles": n, "mode": label, "seed": seed, "priority": NAMES[p], **r} for p, r in res.items()]


def lora_rows(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"sf": sf, "bw_khz": 125, "payload_bytes": cfg["lora_alert_bytes"],
             "airtime_ms": round(1000 * airtime_s(cfg["lora_alert_bytes"], sf=sf), 3),
             "duty_cycle": cfg["duty_cycle"],
             "alerts_per_hour": lora_messages_per_hour(cfg["lora_alert_bytes"], cfg["duty_cycle"], sf)}
            for sf in cfg["lora_sfs"]]


def chart(rows: list[dict[str, Any]], lora: list[dict[str, Any]]) -> None:
    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415

    colours = ["#7a7a7a", "#d97706", "#2563eb", "#059669", "#7c3aed", "#b00020", "#e11d48", "#0f766e"]
    styles = ["-"] * 5 + ["--"] * 3  # dashed = with continuous position beacons
    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.8), gridspec_kw={"width_ratios": [1, 1, 0.8]})
    xs = sorted({r["vehicles"] for r in rows})
    panels = ((axes[0], "highest", "p95_delay_ms", 1, "Highest priority: 95th-percentile delay (ms)"),
              (axes[1], "low", "delivery", 100, "Low priority: delivered before expiry (%)"))
    for ax, level, key, scale, title in panels:
        for (label, *_), colour, style in zip(MODES, colours, styles):
            ys = [scale * np.nanmean([r[key] for r in rows
                                      if r["mode"] == label and r["priority"] == level and r["vehicles"] == x])
                  for x in xs]
            ax.plot(xs, ys, marker="o", color=colour, linestyle=style, label=label)
        ax.set_title(title, fontsize=9)
        ax.set_xlabel("Vehicles in radio range")
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_yscale("log")
    axes[1].set_ylim(0, 102)
    fig.legend(*axes[0].get_legend_handles_labels(), fontsize=7, frameon=False, loc="lower center", ncol=4,
               bbox_to_anchor=(0.4, 0.04))
    ax = axes[2]
    bars = ax.bar([str(r["sf"]) for r in lora], [r["alerts_per_hour"] for r in lora], color="#d97706")
    ax.bar_label(bars, fontsize=7)
    ax.set_xlabel("LoRa spreading factor (125 kHz)")
    ax.set_ylabel(f"Alerts per hour per sign unit\nat {lora[0]['duty_cycle']:.0%} duty cycle")
    ax.set_title(f"{lora[0]['payload_bytes']}-byte alert between sign units", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Short event alerts fit 500 vehicles on one ESP-NOW channel; 10 Hz position beacons swamp it "
                 "(simulation model)", fontsize=10)
    fig.text(0.01, 0.01, "Simulation: shared-channel model, everyone in range, equal-size broadcast alerts, "
             "no capture, no hidden vehicles. Alert rates are assumptions (docs/ASSUMPTIONS.md).",
             fontsize=6.5, color="#444444")
    fig.tight_layout(rect=(0, 0.16, 1, 1))
    fig.savefig(RESULTS / "radio_load.png", dpi=150)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    from sim.experiments import write_csv  # noqa: PLC0415

    cfg = load_config()["radio_load"]
    p = argparse.ArgumentParser(description="ESP-NOW load and LoRa duty cycle (FINAL_PLAN M4).")
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--jobs", type=int, default=max(1, (mp.cpu_count() or 2) - 1))
    opts = p.parse_args(argv)
    tasks = [(n, m, s) for n in cfg["vehicles"] for m in range(len(MODES)) for s in range(1, opts.seeds + 1)]
    with mp.get_context("spawn").Pool(opts.jobs) as pool:
        rows = [r for part in pool.map(_job, tasks, chunksize=1) for r in part]
    lora = lora_rows(cfg)
    write_csv(RESULTS / "radio_load.csv", rows)
    write_csv(RESULTS / "lora_budget.csv", lora)
    chart(rows, lora)
    print(f"results/radio_load.csv: {len(rows)} rows; results/lora_budget.csv: {len(lora)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
