"""docs/TEST_PLAN.md section 1, lora."""

import numpy as np
import pytest

from velink.lora import Link, airtime_s
from velink.messages import Envelope, PassReport


def env() -> Envelope:
    return Envelope("m1", "U1", "U2", 0, PassReport("U1", 0.0, 50.0, 1, None, True, True))


def test_airtime_check_value():
    assert airtime_s(20) == pytest.approx(0.0566, abs=0.0005)


def test_airtime_grows_with_payload_and_sf():
    assert airtime_s(50) > airtime_s(20)
    assert airtime_s(20, sf=9) > airtime_s(20, sf=7)
    assert airtime_s(20, sf=12) > airtime_s(20, sf=9)  # low data-rate optimisation branch


def test_link_without_loss_always_delivers_after_airtimes():
    link = Link(0.0, 3, 2.0, np.random.default_rng(1))
    for _ in range(100):
        t = link.send(env(), 10.0)
        assert t is not None
        assert t == pytest.approx(10.0 + airtime_s(28) + airtime_s(6 + 8))


def test_link_with_full_loss_never_delivers():
    link = Link(1.0, 3, 2.0, np.random.default_rng(1))
    assert all(link.send(env(), 0.0) is None for _ in range(100))


def test_link_delivery_rate_with_retries():
    link = Link(0.5, 3, 2.0, np.random.default_rng(7))
    n = 10_000
    delivered = sum(link.send(env(), 0.0) is not None for _ in range(n))
    assert delivered / n == pytest.approx(1 - 0.5 ** 4, abs=0.02)


def test_retries_add_backoff_delay():
    link = Link(0.5, 3, 2.0, np.random.default_rng(3))
    delays = [d for d in (link.send(env(), 0.0) for _ in range(2000)) if d is not None]
    assert max(delays) > 2.0 * 3
    assert min(delays) < 1.0


def test_link_uses_the_coding_rate_and_preamble():
    import numpy as np
    from velink.messages import Envelope, WrongWay
    env = Envelope("m", "U1", "U2", 0, WrongWay("r", "U1", 0.0, 40.0, None))
    plain = Link(0.0, 0, 2.0, np.random.default_rng(0)).send(env, 0.0)
    assert Link(0.0, 0, 2.0, np.random.default_rng(0), cr=4).send(env, 0.0) > plain
    assert Link(0.0, 0, 2.0, np.random.default_rng(0), preamble=16).send(env, 0.0) > plain
