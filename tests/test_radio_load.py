"""Channel load, priorities and duty cycle (FINAL_PLAN M4). sim/radio_load.py."""

import numpy as np
import pytest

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


def test_continuous_beacons_swamp_the_channel_and_priorities_protect_the_highest_level(cfg):
    calm = simulate(200, cfg, priority=False, channels=1, slots=False, rng=np.random.default_rng(3))
    fifo = simulate(200, cfg, priority=False, channels=1, slots=False, rng=np.random.default_rng(3), beacons=True)
    prio = simulate(200, cfg, priority=True, channels=1, slots=False, rng=np.random.default_rng(3), beacons=True)
    assert fifo[Priority.LOW]["delivery"] < calm[Priority.LOW]["delivery"]
    assert prio[Priority.HIGHEST]["delivery"] > fifo[Priority.HIGHEST]["delivery"]


def test_more_channels_carry_more_beacon_load(cfg):
    one = simulate(200, cfg, priority=True, channels=1, slots=False, rng=np.random.default_rng(4), beacons=True)
    three = simulate(200, cfg, priority=True, channels=3, slots=False, rng=np.random.default_rng(4), beacons=True)
    assert three[Priority.LOW]["delivery"] > one[Priority.LOW]["delivery"]
