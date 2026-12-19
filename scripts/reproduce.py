"""Run the checks, rebuild the simulation results and report whether they match Git.

    python scripts/reproduce.py              # tests, all experiments, data files, results site
    python scripts/reproduce.py --quick      # tests and the results site only (about 30 s)
    python scripts/reproduce.py --firmware   # also compile both ESP32 firmware projects (needs PlatformIO)

Works on Linux, macOS and Windows; run it with the Python of your virtual environment. Without
SUMO installed, the SUMO experiments are skipped and the committed CSVs in results/ are used.
Except in quick mode, a mismatch or an unavailable Git comparison fails the run (exit 1).
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
SUMO_EXPERIMENTS = ("crossing", "recheck", "rebound", "crossing_rain", "bend")
NO_SUMO = "SUMO not installed: committed results/ files kept"


def have_sumo() -> bool:
    if importlib.util.find_spec("libsumo") is None:
        return False
    try:
        import libsumo  # noqa: F401, PLC0415
    except ImportError as exc:  # installed but broken (for example a mismatched sumo-data)
        print(f"WARNING: libsumo is installed but does not load: {exc}")
        return False
    return True


def step(name: str, cmd: list[str], rows: list[tuple[str, str, float]], cwd: Path = ROOT) -> bool:
    print(f"\n=== {name}: {' '.join(cmd)}", flush=True)
    start = time.perf_counter()
    ok = subprocess.run(cmd, cwd=cwd).returncode == 0
    rows.append((name, "PASS" if ok else "FAIL", time.perf_counter() - start))
    return ok


def skip(name: str, why: str, rows: list[tuple[str, str, float]]) -> None:
    print(f"\n=== {name}: skipped ({why})")
    rows.append((name, f"SKIP ({why})", 0.0))


def results_error() -> str | None:
    """Return a diagnostic unless Git confirms the result files are unchanged."""
    if not (ROOT / ".git").exists():
        return "No Git checkout. Clone the repository to verify results or use --quick for tests and site only."
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all", "--",
             "results/*.csv", "simulator/data.js", "animation/assets/sim.js"],
            cwd=ROOT, capture_output=True, text=True, errors="replace",
        )
    except OSError as exc:
        return f"Could not run Git: {exc}"
    if result.returncode:
        return f"git status failed (exit {result.returncode}): {result.stderr.strip()}"
    if result.stdout:
        return "Changed files: " + ", ".join(line[3:] for line in result.stdout.splitlines())
    return None


def compare_results(rows: list[tuple[str, str, float]]) -> None:
    name = "results match the repository"
    error = results_error()
    status = "FAIL" if error else "PASS (identical)"
    print(f"\n=== {name}: {status}")
    if error:
        print(error)
    rows.append((name, status, 0.0))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quick", action="store_true", help="tests and the results site only")
    p.add_argument("--firmware", action="store_true", help="also run pio run on both firmware projects")
    args = p.parse_args()

    rows: list[tuple[str, str, float]] = []
    total = time.perf_counter()
    print(f"Python {sys.version.split()[0]} at {PY}")
    if sys.version_info < (3, 11):
        print("FAIL: Python 3.11 or newer is needed (tomllib).")
        return 1

    step("pytest", [PY, "-m", "pytest", "-q"], rows)
    if shutil.which("node"):
        step("phone checks (node)", ["node", "--test", "phone/rules.test.mjs"], rows)
    else:
        skip("phone checks (node)", "Node.js not installed", rows)

    if not args.quick:
        sumo = have_sumo()
        for exp in SUMO_EXPERIMENTS:
            if sumo:
                step(f"experiment {exp}", [PY, "sim/experiments.py", exp], rows)
            else:
                skip(f"experiment {exp}", NO_SUMO, rows)
        step("radio load and LoRa budget", [PY, "sim/radio_load.py"], rows)
        for script in ("sim/simulator_data.py", "sim/animation_data.py"):
            if sumo:
                step(script, [PY, script], rows)
            else:
                skip(script, NO_SUMO, rows)
        compare_results(rows)

    step("results site", [PY, "dashboard/static_site.py", "--out", str(ROOT / "site")], rows)

    if args.firmware:
        pio = shutil.which("pio") or shutil.which("platformio")
        for unit in ("retrofit", "sign"):
            if pio:
                step(f"firmware {unit}", [pio, "run", "-d", f"firmware/{unit}"], rows)
            else:
                skip(f"firmware {unit}", "PlatformIO not installed", rows)

    print("\n" + "=" * 72 + "\nSUMMARY")
    for name, status, secs in rows:
        print(f"  {name:<34} {status:<26} {secs:6.1f} s" if secs else f"  {name:<34} {status}")
    failed = [name for name, status, _ in rows if status == "FAIL"]
    print(f"\nTotal {time.perf_counter() - total:.0f} s. Site: {ROOT / 'site' / 'index.html'}")
    print("RESULT: FAIL (" + ", ".join(failed) + ")" if failed else "RESULT: PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
