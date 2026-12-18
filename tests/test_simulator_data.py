"""The simulator replays SUMO data (simulator/data.js, from sim/simulator_data.py); hold it to the results."""

import csv
import json
import statistics
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "simulator" / "data.js"


@pytest.fixture(scope="module")
def data():
    text = DATA.read_text(encoding="utf-8")
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def test_every_arm_replays_the_same_vehicles_in_time_order(data):
    arms = list(data["arms"].values())
    vids = [v["vid"] for v in arms[0]]
    assert all([v["vid"] for v in arm] == vids for arm in arms)
    assert all(v["at"] < v["arrived"] for arm in arms for v in arm)


def test_a_warning_needs_a_read_over_the_limit_and_never_happens_without_the_sign(data):
    limit = data["limit_kmh"]
    assert not any(v["warned"] for v in data["arms"]["never"])
    assert all(v["aRead"] and v["a"] > limit for arm in data["arms"].values() for v in arm if v["warned"])


def test_summary_matches_the_crossing_results(data):
    with open(ROOT / "results" / "crossing.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    off = statistics.fmean(float(r["share_over"]) for r in rows if r["sign"] == "never")
    assert data["summary"]["crossing"]["off"] == pytest.approx(off, abs=1e-4)
    central = str(data["central_response"])
    on = statistics.fmean(float(r["share_over"]) for r in rows
                          if r["sign"] == "always" and float(r["driver_response"]) == float(central))
    assert data["summary"]["crossing"]["on"][central] == pytest.approx(on, abs=1e-4)
