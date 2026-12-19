"""Turn two retrofit boxes' serial logs into results/bench.csv (FINAL_PLAN S2).

    python hardware/bench_log.py sender.log receiver.log [--offset-ms N] [--case name]

Log lines are written by firmware/retrofit/src/main.cpp (TX, RX, BOOT, ERR). The two boards share
no clock: record both on one laptop and pass the receiver-minus-sender clock offset, or read
latency as an upper bound. The recorded two-board test used separate sketches. See results/README.md
for its logs and scorer. This script is for the full retrofit firmware.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _rows(lines: list[str], kind: str) -> list[list[str]]:
    return [line.strip().split(",") for line in lines if line.startswith(kind + ",")]


def summarise(sender: list[str], receiver: list[str], clock_offset_ms: float) -> dict[str, float]:
    sent = {(r[2], int(r[3])): float(r[1]) for r in _rows(sender, "TX") if r[5] == "ok"}
    rx = _rows(receiver, "RX")
    first = {}
    for r in rx:
        if r[5] == "accepted":
            first.setdefault((r[2], int(r[3])), float(r[1]) - clock_offset_ms)
    latency = [first[k] - sent[k] for k in sent if k in first]
    return {"sent": len(sent), "received": len(latency), "missed": len(sent) - len(latency),
            "duplicates": sum(r[5] == "duplicate" for r in rx), "expired": sum(r[5] == "expired" for r in rx),
            "median_latency_ms": statistics.median(latency) if latency else float("nan"),
            "max_latency_ms": max(latency) if latency else float("nan")}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("sender")
    p.add_argument("receiver")
    p.add_argument("--offset-ms", type=float, default=0.0)
    p.add_argument("--case", default="direct, one hop")
    a = p.parse_args(argv)
    s = summarise(Path(a.sender).read_text().splitlines(), Path(a.receiver).read_text().splitlines(), a.offset_ms)
    out = ROOT / "results" / "bench.csv"
    new = not out.exists()
    with open(out, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["case", *s])
        if new:
            w.writeheader()
        w.writerow({"case": a.case, **s})
    print(f"{out}: {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
