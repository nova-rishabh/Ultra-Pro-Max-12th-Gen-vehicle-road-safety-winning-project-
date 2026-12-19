"""Channel load, message priorities and duty cycle: python sim/radio_load.py [--seeds N] [--jobs J].
Writes results/radio_load.csv, results/lora_budget.csv and results/radio_load.png (FINAL_PLAN M4).

ESP-NOW between retrofit boxes: every vehicle hears every other (no hidden vehicles), all alerts
are the same size, and time runs in slots of one frame. A vehicle with an alert waiting sends it in
a slot with probability 1/cw; a slot with two or more senders on the same channel is lost for all
of them (broadcast, no acknowledgement, no capture). A sender never learns of a collision, so it
cannot retry one: it sends up to `repeats` copies blindly, and the alert counts as delivered if
a copy finishes alone before expiry. Only its first successful copy contributes a delay.
Modes add (i) priority queuing with shorter windows for
higher levels, (ii) several channels (vehicles split evenly), or short time slots (each vehicle draws
one fixed slot per cycle and sends only in it, with probability tdma_send_p). Simplifications:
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
from dataclasses import dataclass, field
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


@dataclass(order=True, slots=True)
class _Pending:
    """An alert keeps its own transmission history across priority interruptions."""

    priority: int
    created: float
    serial: int  # stable FIFO tie-break even for two arrivals in the same instant
    expires: float = field(compare=False)
    attempts: int = field(default=0, compare=False)
    counted: bool = field(default=False, compare=False)


class _Queues:
    """One send queue per vehicle: by priority then age, or first come first served."""

    def __init__(self, n: int, priority: bool):
        self.priority = priority
        self.q: list[Any] = [[] if priority else deque() for _ in range(n)]

    def push(self, v: int, item: _Pending) -> None:
        if self.priority:
            heapq.heappush(self.q[v], item)
        else:
            self.q[v].append(item)

    def head(self, v: int, now: float) -> _Pending | None:
        """The next alert to send. Alerts that expired while waiting are dropped (TxQueue's rule)."""
        q = self.q[v]
        while q and q[0].expires <= now:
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
    delivered: list[tuple[int, float, float]] = []  # (priority, created, delay)
    nxt = 0
    for step in range(int(cfg["seconds"] / frame)):
        now = step * frame
        while nxt < len(arrivals) and arrivals[nxt][0] <= now:
            t, v, p = arrivals[nxt]
            queues.push(v, _Pending(p, t, nxt, t + life[p]))
            waiting.add(v)
            nxt += 1
        senders: dict[int, list[tuple[int, _Pending]]] = {}
        for v in sorted(waiting):  # sorted: the same seed gives the same run
            head = queues.head(v, now)
            if head is None:
                waiting.discard(v)
            elif _sends(v, step, head.priority, tdma, my_slot, send_p, cfg, rng):
                senders.setdefault(v % channels, []).append((v, head))
        finished = (step + 1) * frame
        for group in senders.values():
            for v, alert in group:
                # An in-flight copy still occupies its slot, even if it arrives too late.
                if len(group) == 1 and not alert.counted and finished < alert.expires:
                    alert.counted = True
                    delivered.append((alert.priority, alert.created, finished - alert.created))
                # Broadcast is blind. Always charge a copy, even after a collision or success.
                alert.attempts += 1
                if alert.attempts >= cfg["repeats"]:
                    queues.pop(v)
    return _summary(arrivals, delivered, life, cfg["seconds"])


def _sends(v: int, step: int, level: int, tdma: int, my_slot: list[int],
           send_p: dict[int, float], cfg: dict[str, Any], rng: np.random.Generator) -> bool:
    if tdma:
        return my_slot[v] == step % tdma and rng.random() < cfg["tdma_send_p"]
    return rng.random() < send_p[level]


def _summary(arrivals: list[tuple[float, int, int]], delivered: list[tuple[int, float, float]],
             life: dict[int, float], seconds: float) -> dict[Priority, dict[str, float]]:
    out = {}
    for p in LEVELS:
        cutoff = seconds - life[int(p)]
        sent = sum(1 for t, _, q in arrivals if q == p and t < cutoff)
        delays = [d for q, c, d in delivered if q == p and c < cutoff]
        if len(delays) > sent:
            raise ValueError(f"{p.name}: {len(delays)} deliveries for {sent} eligible alerts")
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


def _mean_of(rows: list[dict[str, Any]], mode: str, level: str, key: str, n: int) -> float:
    vals = [r[key] for r in rows if r["mode"] == mode and r["priority"] == level and r["vehicles"] == n
            and not (isinstance(r[key], float) and math.isnan(r[key]))]
    return float(np.mean(vals)) if vals else math.nan


def chart(rows: list[dict[str, Any]], lora: list[dict[str, Any]]) -> None:
    from matplotlib.ticker import NullLocator  # noqa: PLC0415

    from sim.chart_style import COLOURS, figure, finish  # noqa: PLC0415

    fig, (a, b, c) = figure(cols=3, width=13.5, height=5.8, ratios=[1, 1, 0.85])
    xs = sorted({r["vehicles"] for r in rows})
    trio = ((COLOURS["off"], "No priorities"), (COLOURS["blue"], "Priorities"), (COLOURS["green"], "+ 3 channels"))
    panels = ((a, ("one channel, first come first served", "priorities", "priorities + 3 channels"),
               "p95_delay_ms", 1, "Short alerts, mean p95 delay (ms)"),
              (b, ("position beacons 10 Hz, first come first served", "position beacons 10 Hz + priorities",
                   "position beacons 10 Hz + priorities + 3 channels"),
               "delivery", 100, "10 Hz beacons, success rate"))
    for ax, modes, key, scale, title in panels:
        for mode, (colour, label) in zip(modes, trio):
            ys = [scale * _mean_of(rows, mode, "highest", key, x) for x in xs]
            ax.plot(xs, ys, marker="o", color=colour, markersize=6, label=label)
        ax.legend(loc="center right" if ax is a else "upper right", fontsize=8, framealpha=1, edgecolor="none")
        ax.set_title(title)
        ax.set_xlabel("Vehicles in radio range")
        ax.set_xticks(xs)
    a.set_yscale("log")
    a.set_yticks([4, 5, 10, 20, 30, 40])
    a.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
    a.yaxis.set_minor_locator(NullLocator())
    b.set_ylim(0, 105)
    b.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    sfs = [str(r["sf"]) for r in lora]
    per_hour = [r["alerts_per_hour"] for r in lora]
    bars = c.bar(sfs, per_hour, color=[COLOURS["blue"]] + [COLOURS["grid"]] * (len(lora) - 1), width=0.62)
    c.bar_label(bars, padding=3, fontsize=8.5, color=COLOURS["secondary"])
    c.set_title(f"LoRa: alerts per hour at {lora[0]['duty_cycle']:.0%} airtime")
    c.set_xlabel("Spreading factor (longer range to the right)")
    c.set_yticks([])
    c.spines["bottom"].set_visible(True)
    finish(fig, RESULTS / "radio_load.png",
           "Frequent position updates crowd out urgent alerts in the model",
           "Highest-priority alerts on ESP-NOW, and the LoRa budget of one sign unit at a chosen 1% airtime limit.",
           "Simulation (radio model): everyone in range, no hidden vehicles, no capture; alert rates assumed; "
           f"{len({r['seed'] for r in rows})} runs per setting. Delay includes successful alerts only. "
           "Up to two copies per alert. Each vehicle hears only "
           "its own channel. Modelled transmissions, not receipts. Time-slot results are in the CSV.",
           right=0.95, wspace=0.5)


def main(argv: list[str] | None = None) -> int:
    from sim.experiments import write_csv  # noqa: PLC0415

    cfg = load_config()["radio_load"]
    p = argparse.ArgumentParser(description="ESP-NOW load and LoRa duty cycle (FINAL_PLAN M4).")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--data-only", action="store_true", help="write the CSVs without rendering a chart")
    p.add_argument("--jobs", type=int, default=max(1, (mp.cpu_count() or 2) - 1))
    opts = p.parse_args(argv)
    tasks = [(n, m, s) for n in cfg["vehicles"] for m in range(len(MODES)) for s in range(1, opts.seeds + 1)]
    with mp.get_context("spawn").Pool(opts.jobs) as pool:
        rows = [r for part in pool.map(_job, tasks, chunksize=1) for r in part]
    lora = lora_rows(cfg)
    write_csv(RESULTS / "radio_load.csv", rows)
    write_csv(RESULTS / "lora_budget.csv", lora)
    if not opts.data_only:
        chart(rows, lora)
    print(f"results/radio_load.csv: {len(rows)} rows; results/lora_budget.csv: {len(lora)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
