"""Regression cases for the optional offline vehicle-to-toll path."""

from contextlib import closing

import pytest

from dashboard import data
from sim.relay import RelayRun, TollLedger
from sim.run import run
from sim.scoring import load_run, score_offline
from sim.sensors import VehicleState
from velink.config import load_config
from velink.relay import Onboard


def sequence(car, start):
    assert car.sample(start, 55) == (1, None)
    assert car.sample(start + 10, 55) == (2, None)
    count, event = car.sample(start + 20, 55)
    assert count == 3
    return event


def vehicle(vid, pos, speed=35):
    return VehicleState(vid, pos, speed, 1)


def test_three_of_four_reach_toll_then_origin_replays():
    relay = RelayRun("demo", load_config(), toll_m=1000)
    with closing(relay.ledger):
        for t in (0, 10, 20):
            relay.step(t, [vehicle("A", t * 15, 54)])
        start = relay.cars["A"]
        original, = start.own.values()
        peers = [vehicle(vid, 460 + i * 10) for i, vid in enumerate("BCDEF")]
        relay.step(30, [vehicle("A", 450, 54), *peers])
        relay.step(31, [vehicle("A", 465, 54), *peers])
        assert [e["dst"] for e in relay.events if e["kind"] == "relay_copy"] == list("BCDE")
        assert all(relay.cars[x].carried == start.own for x in "BCDE")
        assert not relay.cars["F"].carried
        assert not relay.inbox
        # E exits without delivering. C, B and D arrive in that order.
        remaining = ["C", "B", "D"]
        for t in (70, 80, 90):
            vid = remaining.pop(0)
            relay.step(t, [vehicle("A", 950), vehicle(vid, 1000),
                           *(vehicle(x, 990) for x in remaining)])
        assert relay.summary()["relay_delivery"] == 3
        assert relay.summary()["duplicate_copies"] == 2
        assert len(relay.inbox) == 1
        row = relay.inbox[0]
        assert (row["record_id"], row["subject_ref"]) == (original.event_id, original.subject_ref)
        assert (row["t_created"], row["t_received"]) == (20, 70)
        relay.step(400, [vehicle("A", 1001)])
        assert len(relay.inbox) == 1 and relay.summary()["duplicate_copies"] == 3


def test_cooldown_uses_event_time_and_needs_a_new_episode():
    car = Onboard("demo", "A", load_config())
    first = sequence(car, 0)
    assert first.created == 20
    assert car.sample(65, 40) == (0, None)
    assert sequence(car, 100) is None
    assert car.sample(130, 55) == (0, None)
    car.sample(140, 39)
    second = sequence(car, 240)
    assert second.created - first.created == 240
    assert second.event_id != first.event_id
    assert car.sample(600, 55) == (0, None)  # same continuous episode
    assert len(car.own) == 2


def test_cooldown_one_tick_early_and_other_vehicle_independent():
    car = Onboard("demo", "A", load_config())
    first = sequence(car, 0)
    car.sample(30, 40)
    assert sequence(car, 239.9) is None
    other = sequence(Onboard("demo", "B", load_config()), 0)
    assert first.event_id != other.event_id
    assert first.event_id == sequence(Onboard("demo", "A", load_config()), 0).event_id


def test_no_warning_spam_or_nonconsecutive_violation():
    car = Onboard("demo", "A", load_config())
    assert car.sample(0, 55) == (1, None)
    assert car.sample(0, 55) == car.sample(0.1, 55) == (0, None)
    assert car.sample(10, 44) == (0, None)  # threshold is strict
    assert car.sample(20, 55) == (1, None)
    assert car.sample(30, 40) == (0, None)
    assert car.sample(40, 55) == (1, None)
    with pytest.raises(ValueError):
        car.sample(35, 55)


def test_no_self_copy_no_multi_hop_and_late_contact():
    cfg = load_config(overrides={"v2v.range_m": 10.0, "relay.max_carriers": 1})
    a, b, c = (Onboard("demo", name, cfg) for name in "ABC")
    event = sequence(a, 0)
    assert not a.share(a, 0) and not a.share(b, 10.1)
    assert a.share(b, 10) == [event]
    assert not a.share(b, 1) and not a.share(c, 1) and not b.share(c, 1)
    a.sample(30, 40)
    later = sequence(a, 240)
    assert a.share(c, 1) == [later]


def test_reordered_deliveries_shared_readers_and_restart(tmp_path):
    car = Onboard("demo", "A", load_config())
    first = sequence(car, 0)
    car.sample(30, 40)
    second = sequence(car, 240)
    path = tmp_path / "reviews.sqlite"
    with closing(TollLedger(path)) as a, closing(TollLedger(path)) as b:
        assert a.submit(second, 300)
        assert b.submit(second, 301) is None
        assert b.submit(first, 302)
    with closing(TollLedger(path)) as reader:
        assert reader.submit(first, 1000) is None
        assert reader.db.execute("SELECT COUNT(*) FROM reviews").fetchone() == (2,)


def test_no_contact_no_inbox():
    relay = RelayRun("demo", load_config(), 1000)
    with closing(relay.ledger):
        for t in (0, 10, 20):
            relay.step(t, [vehicle("A", t * 15, 54)])
        relay.step(30, [])
        assert relay.summary()["undelivered"] == 1
        assert not relay.inbox


def test_sumo_relay_is_opt_in_and_counts_unique_reviews(tmp_path):
    settings = {"relay.enabled": True, "drivers.true_compliance": 0.0}
    r = load_run(run("village", 1, 5.0, settings, out_root=tmp_path, quiet=True))
    stats = r["meta"]["relay"]
    assert stats["relay_copy"] > 0 and stats["duplicate_copies"] > 0
    assert stats["unique_reviews"] == len({e["record_id"] for e in r["inbox"]}) > 0
    assert stats["unique_reviews"] == len(r["inbox"])
    assert stats["relay_incident"] == score_offline(r)["records"]
    assert all(e["t_received"] >= e["t_created"] for e in r["inbox"])
    assert not any(e["kind"] == "violation" for e in r["events"])
    with pytest.raises(ValueError, match="village"):
        run("curve", 1, 1, settings, out_root=tmp_path, quiet=True)


def test_dashboard_displays_deduplicated_run(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(data, "RUNS_DIR", tmp_path)
    path = run("village", 1, 5.0, {"relay.enabled": True}, out_root=tmp_path, quiet=True)
    r = load_run(path)
    at = AppTest.from_file(str(data.ROOT / "dashboard" / "app.py"), default_timeout=30).run()
    at.sidebar.radio[0].set_value("Village").run()
    assert not at.exception
    assert int(at.metric[2].value) == len(r["inbox"]) > 0
    assert "Incident stored" in at.dataframe[0].value["Action"].tolist()
    at.sidebar.radio[0].set_value("Records").run()
    assert not at.exception
    assert len(at.dataframe[0].value) == len(r["inbox"])
