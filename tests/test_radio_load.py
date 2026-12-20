"""Channel load, priorities and duty cycle (FINAL_PLAN M4). sim/radio_load.py."""

import numpy as np
import pytest

from sim import radio_load
from sim.radio_load import espnow_frame_s, lora_messages_per_hour, simulate
from velink.config import load_config
from velink.messages import Priority


@pytest.fixture
def cfg():
    return {**load_config()["radio_load"], "seconds": 15.0}  # shorter than a real run, to keep tests quick


def test_espnow_frame_airtime_at_1_mbps(cfg):
    # 192 us long preamble + (46 alert bytes + overhead) x 8 bits at 1 Mbit/s
    t = espnow_frame_s(46, cfg)
    assert t == pytest.approx(192e-6 + (46 + cfg["mac_overhead_bytes"]) * 8 / 1e6)


def test_lora_budget_is_duty_cycle_over_airtime():
    # 16 bytes at SF7, 125 kHz, CR 4/5: 12.25 preamble + 38 payload symbols of 1.024 ms = 51.456 ms (AN1200.13, by hand)
    assert lora_messages_per_hour(16, duty_cycle=0.01, sf=7) == int(0.01 * 3600 / 0.051456)
    assert lora_messages_per_hour(16, duty_cycle=0.01, sf=12) < lora_messages_per_hour(16, 0.01, sf=7) / 20


def test_one_vehicle_never_collides(cfg):
    out = simulate(1, cfg, priority=False, channels=1, slots=False, rng=np.random.default_rng(1))
    assert all(r["delivered"] == r["sent"] for r in out.values() if r["sent"])


def test_priorities_cut_the_delay_of_the_highest_level(cfg):
    fifo = simulate(500, cfg, priority=False, channels=1, slots=False, rng=np.random.default_rng(2))
    prio = simulate(500, cfg, priority=True, channels=1, slots=False, rng=np.random.default_rng(2))
    assert prio[Priority.HIGHEST]["median_delay_ms"] < fifo[Priority.HIGHEST]["median_delay_ms"]


def test_continuous_beacons_swamp_the_channel_even_with_priorities(cfg):
    # Blind repeats, no backoff: priorities cannot rescue the highest level from 10 Hz beacons.
    calm = simulate(200, cfg, priority=True, channels=1, slots=False, rng=np.random.default_rng(3))
    prio = simulate(200, cfg, priority=True, channels=1, slots=False, rng=np.random.default_rng(3), beacons=True)
    assert prio[Priority.HIGHEST]["delivery"] < 0.5 * calm[Priority.HIGHEST]["delivery"]


def test_more_channels_carry_more_beacon_load(cfg):
    one = simulate(200, cfg, priority=True, channels=1, slots=False, rng=np.random.default_rng(4), beacons=True)
    three = simulate(200, cfg, priority=True, channels=3, slots=False, rng=np.random.default_rng(4), beacons=True)
    assert three[Priority.LOW]["delivery"] > one[Priority.LOW]["delivery"]


def _scripted(monkeypatch, cfg, arrivals, *, repeats=2, life_frames=None):
    """All senders try each slot. Times are in frames so preemption is deterministic."""
    frame = espnow_frame_s(cfg["alert_bytes"], cfg)
    params = {**cfg, "seconds": 16 * frame, "repeats": repeats}
    for level in Priority:
        params["life_" + level.name.lower()] = (life_frames or 12) * frame
    events = [(t * frame, v, p) for t, v, p in arrivals]
    monkeypatch.setattr(radio_load, "_arrivals", lambda *_: events)
    attempts = []
    monkeypatch.setattr(radio_load, "_sends", lambda v, step, p, *_: attempts.append((v, step, p)) is None)
    result = simulate(2, params, True, 1, False, np.random.default_rng(1))
    return result, attempts


def test_preemption_preserves_first_success_and_copy_budget(cfg, monkeypatch):
    low, urgent = Priority.LOW, Priority.HIGHEST
    result, attempts = _scripted(monkeypatch, cfg, [(0, 0, low), (0.5, 0, urgent)])
    assert [p for _, _, p in attempts] == [low, urgent, urgent, low]
    assert result[low]["sent"] == result[low]["delivered"] == 1
    assert result[urgent]["delivered"] == 1
    assert result[low]["p95_delay_ms"] == pytest.approx(1000 * espnow_frame_s(cfg["alert_bytes"], cfg))


def test_preempted_collision_has_only_one_attempt_left(cfg, monkeypatch):
    low, urgent = Priority.LOW, Priority.HIGHEST
    result, attempts = _scripted(monkeypatch, cfg, [(0, 0, low), (0, 1, low), (0.5, 0, urgent)])
    assert sum(v == 0 and p == low for v, _, p in attempts) == 2
    assert result[low]["delivered"] == 1  # vehicle 1 collides twice
    assert result[urgent]["delivered"] == 1


def test_distinct_identical_arrivals_have_separate_copy_budgets(cfg, monkeypatch):
    low = Priority.LOW
    result, attempts = _scripted(monkeypatch, cfg, [(0, 0, low), (0, 0, low)])
    assert len(attempts) == 4
    assert result[low]["delivered"] == 2


def test_frame_finishing_after_expiry_is_a_miss(cfg, monkeypatch):
    low = Priority.LOW
    result, _ = _scripted(monkeypatch, cfg, [(0.5, 0, low)], life_frames=1)
    assert result[low]["sent"] == 1
    assert result[low]["delivered"] == 0
    assert np.isnan(result[low]["p95_delay_ms"])


def test_published_radio_results_have_valid_counts_and_delays():
    import csv

    with (radio_load.RESULTS / "radio_load.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for row in rows:
        sent, delivered = int(row["sent"]), int(row["delivered"])
        assert 0 <= delivered <= sent, row
        if sent:
            assert float(row["delivery"]) == pytest.approx(delivered / sent, abs=0.000051)
        if delivered:
            assert 0 < float(row["median_delay_ms"]) <= float(row["p95_delay_ms"])
        else:
            assert not row["p95_delay_ms"] and not row["median_delay_ms"]
