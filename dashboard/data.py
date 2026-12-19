"""Load finished simulation runs and experiment results for the dashboard (docs/TRD.md section 8).

No Streamlit here, so the loaders can be tested on their own. Every function copes with a missing
or empty folder by returning empty tables instead of raising.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "sim" / "out"
RESULTS_DIR = ROOT / "results"
RUN_FILES = ("run.json", "events.jsonl")

RUN_HINT = (
    "python sim/run.py --scenario village --seed 1 --minutes 10\n"
    "python sim/run.py --scenario curve --seed 1 --minutes 10"
)
RESULTS_HINT = "python sim/experiments.py all"


@dataclass(frozen=True)
class Run:
    """One finished run in sim/out/<run_id>/ (TRD section 5)."""
    run_id: str
    meta: dict
    events: pd.DataFrame
    truth: pd.DataFrame
    encounters: pd.DataFrame
    inbox: pd.DataFrame
    units: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def scenario(self) -> str:
        return str(self.meta.get("scenario", ""))

    @property
    def limit_kmh(self) -> float | None:
        return self.meta.get("limit_kmh")

    @property
    def placeholder(self) -> bool:
        return bool(self.meta.get("placeholder_traffic") or self.meta.get("placeholder_network"))

    def of_kind(self, kind: str) -> pd.DataFrame:
        if self.events.empty or "kind" not in self.events:
            return pd.DataFrame()
        return self.events[self.events["kind"] == kind].dropna(axis=1, how="all").reset_index(drop=True)


def list_runs(runs_dir: Path | None = None, scenario: str | None = None) -> list[str]:
    """Run ids that have the files the dashboard needs, newest first."""
    runs_dir = runs_dir or RUNS_DIR
    if not runs_dir.is_dir():
        return []
    runs = [d for d in runs_dir.iterdir() if d.is_dir() and all((d / f).exists() for f in RUN_FILES)]
    if scenario is not None:
        runs = [d for d in runs if d.name.startswith(f"{scenario}-")]
    return [d.name for d in sorted(runs, key=lambda d: d.stat().st_mtime, reverse=True)]


def _read_jsonl(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return pd.DataFrame(rows)


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(path)


def load_run(run_dir: Path) -> Run:
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    return Run(
        run_id=meta.get("run_id", run_dir.name),
        meta=meta,
        events=_read_jsonl(run_dir / "events.jsonl"),
        truth=_read_csv(run_dir / "truth.csv"),
        encounters=_read_csv(run_dir / "encounters.csv"),
        inbox=_read_jsonl(run_dir / "authority_inbox.jsonl"),
        units=pd.DataFrame(meta.get("units", [])),
    )


def units_table(runs: list[Run]) -> pd.DataFrame:
    """Every unit of every given run, one row each, for the map page."""
    frames = [r.units.assign(scenario=r.scenario, run_id=r.run_id) for r in runs if not r.units.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def placed_units(units: pd.DataFrame, scenario: str) -> pd.DataFrame:
    """The scenario's units that have a map position."""
    if not {"lat", "lon"} <= set(units.columns):
        return pd.DataFrame()
    return units[units["scenario"] == scenario].dropna(subset=["lat", "lon"])


def road_paths(runs: list[Run]) -> pd.DataFrame:
    """One row per road with a real map position: its name and its shape as [lon, lat] points."""
    rows = [{"scenario": r.scenario, "road": r.meta.get("road"),
             "path": [[lon, lat] for lat, lon in r.meta["road_shape"]]}
            for r in runs if r.meta.get("road_shape")]
    return pd.DataFrame(rows)


def village_per_sign(run: Run) -> pd.DataFrame:
    """Per unit: passes, warned, warned and matched at the next unit, and the share of those who slowed.

    Same rule as TRD section 4 ("Compliance"): a warned vehicle slowed if its speed at the next unit
    was at or under the limit. Unmatched warned vehicles are counted, never guessed.
    """
    passes = run.of_kind("pass")
    if passes.empty or run.units.empty:
        return pd.DataFrame()
    order = list(run.units.sort_values("position_m")["unit_id"])
    next_unit = dict(zip(order, order[1:]))
    later = passes[passes["matched_src"].notna()] if "matched_src" in passes else passes.iloc[0:0]
    # Two vehicles side by side are measured at the same moment, so the speed is part of the key.
    by_source = {(r.matched_src, r.matched_t, r.matched_speed_kmh): r for r in later.itertuples()}
    rows = []
    for uid in order:
        here = passes[passes["unit"] == uid]
        warned = here[here["warned"].astype(bool)]
        has_next = uid in next_unit
        matched = slowed = 0
        for w in warned.itertuples():
            nxt = by_source.get((uid, w.t, w.speed_kmh))
            if has_next and nxt is not None and nxt.unit == next_unit[uid]:
                matched += 1
                slowed += bool(nxt.speed_kmh <= run.limit_kmh)
        rows.append({
            "unit": uid,
            "passes": len(here),
            "warned": len(warned),
            "matched_next": matched if has_next else None,
            "unmatched_next": len(warned) - matched if has_next else None,
            "slowed": slowed if has_next else None,
            "share_slowed": slowed / matched if matched else None,
        })
    return pd.DataFrame(rows)


def _as_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().eq("true")


OUTCOME_IN_TIME, OUTCOME_LATE, OUTCOME_MISSED = "Both warned in time", "A driver warned late", "A driver not warned"


def curve_encounters(run: Run) -> pd.DataFrame:
    """Encounters with boolean "warned" and "late" columns, whether both drivers were warned in time,
    and one outcome per encounter: the worse of the two drivers (not warned, then late, then in time)."""
    enc = run.encounters
    if enc.empty:
        return enc
    flags = [c for c in ("warned_units_a", "warned_units_b", "late_units_a", "late_units_b") if c in enc]
    out = enc.assign(**{c: _as_bool(enc[c]) for c in flags})
    sides = [c for c in ("warned_units_a", "warned_units_b") if c in out]
    out = out.assign(both_warned=out[sides].all(axis=1) if sides else False)

    def outcome(row: pd.Series) -> str:
        drivers = [(bool(row.get(f"warned_units_{s}", False)), bool(row.get(f"late_units_{s}", False))) for s in "ab"]
        if any(not warned and not late for warned, late in drivers):
            return OUTCOME_MISSED
        return OUTCOME_LATE if any(late and not warned for warned, late in drivers) else OUTCOME_IN_TIME

    return out.assign(outcome=out.apply(outcome, axis=1))


def list_results(results_dir: Path | None = None) -> list[str]:
    results_dir = results_dir or RESULTS_DIR
    if not results_dir.is_dir():
        return []
    return sorted(p.stem for p in results_dir.glob("*.csv"))


def load_result(name: str, results_dir: Path | None = None) -> pd.DataFrame:
    return _read_csv((results_dir or RESULTS_DIR) / f"{name}.csv")


def is_placeholder(df: pd.DataFrame) -> bool:
    """True if any row says it was made on a placeholder road or with placeholder traffic."""
    if df.empty or "placeholder" not in df:
        return False
    return bool(_as_bool(df["placeholder"]).any())


# ---------------------------------------------------------------- one-sentence answers (FINAL_PLAN S4)

def crossing_answer(rows: pd.DataFrame, central: float) -> str:
    on = rows[(rows["sign"] == "always") & (rows["driver_response"] == central)]["share_over"].mean()
    off = rows[rows["sign"] == "never"]["share_over"].mean()
    return (f"With the radar sign on, {on:.0%} of vehicles crossed above the limit, "
            f"against {off:.0%} with the posted limit only.")


def recheck_answer(rows: pd.DataFrame) -> str:
    on_mask = _as_bool(rows["sign_on"])
    on, off = rows[on_mask]["share_over"].mean(), rows[~on_mask]["share_over"].mean()
    return (f"At the crossing, {on:.0%} of vehicles were above the limit in sign-on windows "
            f"and {off:.0%} in sign-off windows.")


def radio_answer(rows: pd.DataFrame) -> str:
    most = rows["vehicles"].max()
    at = rows[(rows["vehicles"] == most) & (rows["priority"] == "highest")]
    def delivery(mode: str) -> float:
        return at[at["mode"] == mode]["delivery"].mean()
    return (f"With {most} vehicles in range, {delivery('priorities'):.0%} of Highest-priority alerts transmit cleanly before expiry "
            f"with priorities. With 10 Hz position beacons and no priorities, "
            f"{_share(delivery('position beacons 10 Hz, first come first served'))} do.")


def _share(x: float) -> str:
    """A share as a whole percent, except a tiny non-zero one, which would otherwise read as 0%."""
    return "under 0.1%" if 0 < x < 0.001 else f"{x:.0%}"
