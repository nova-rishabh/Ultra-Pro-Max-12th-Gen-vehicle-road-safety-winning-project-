"""Regression cases for the optional offline vehicle-to-toll path."""

from contextlib import closing
from dataclasses import replace

import pytest

from dashboard import data
from sim.relay import RelayRun, TollLedger
from sim.run import run
from sim.scoring import load_run, score_fines, score_offline
from sim.sensors import VehicleState
from velink.config import load_config
from velink.privacy import hash_tag
from velink.relay import Onboard, authority_ref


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
        relay.step(150, [vehicle("A", 1001)])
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


def test_device_checks_every_10_s_and_a_reading_at_the_limit_clears_the_count():
    car = Onboard("demo", "A", load_config())
    assert car.sample(0, 58) == (1, None)
    assert car.sample(0, 58) == car.sample(9.9, 58) == (0, None)  # readings between checks are ignored
    assert car.sample(10, 56) == (2, None)  # deck page 5: 16 km/h over the limit, second warning
    assert car.sample(20, 39) == (0, None)  # deck page 8: at 39 km/h the count clears
    assert car.sample(30, 41) == (1, None)  # any speed above the limit is a warning
    assert car.sample(40, 40) == (0, None)  # at the limit is within it
    assert car.sample(50, 55) == (1, None)
    with pytest.raises(ValueError):
        car.sample(45, 55)


def test_no_self_copy_short_contact_or_repeat_copy():
    cfg = load_config(overrides={"v2v.range_m": 10.0, "relay.max_carriers": 1})
    a, b, c = (Onboard("demo", name, cfg) for name in "ABC")
    event = sequence(a, 0)
    assert not a.share(a, 0, 20) and not a.share(b, 10.1, 20)
    assert not a.share(b, 10, 20, contact_s=0.5)  # deck page 6: 0.5 s falls short of 0.8 s
    assert a.share(b, 10, 20, contact_s=0.8) == [event]
    assert not a.share(b, 1, 21) and not a.share(c, 1, 21) and not b.share(c, 1, 21)
    a.sample(30, 40)
    later = sequence(a, 240)
    assert a.share(c, 1, 260) == [later]


def test_forwarding_gives_a_copy_a_second_hop_and_switching_it_off_stops_it():
    for forwarding in (True, False):
        a, b, c = (Onboard("demo", name, load_config(overrides={"relay.forwarding": forwarding})) for name in "ABC")
        event = sequence(a, 0)
        assert a.share(b, 50, 23) == [event]
        assert b.share(c, 50, 37) == ([event] if forwarding else [])


def test_copies_reach_at_most_four_vehicles_over_any_number_of_hops():
    cars = [Onboard("demo", name, load_config()) for name in "ABCDEFGH"]
    event = sequence(cars[0], 0)
    for t in range(21, 30):  # every car meets every other car, again and again
        for src in cars:
            for dst in cars:
                src.share(dst, 1, t)
    assert sum(event.event_id in car.carried for car in cars[1:]) == 4


def test_an_expired_copy_is_not_passed_on():
    a, b = (Onboard("demo", name, load_config()) for name in "AB")
    event = sequence(a, 0)
    assert not a.share(b, 1, 20 + 180.1)  # deck page 6: a copy expires after three minutes
    assert a.share(b, 1, 20 + 180) == [event]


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
        relay.step(30, [], left=["A"])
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


@pytest.mark.skip(reason="the relay and records pages left the dashboard: earlier design, not in the submission (FINAL_PLAN section 1)")
def test_dashboard_displays_deduplicated_run(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(data, "RUNS_DIR", tmp_path)
    path = run("village", 1, 5.0, {"relay.enabled": True}, out_root=tmp_path, quiet=True)
    r = load_run(path)
    at = AppTest.from_file(str(data.ROOT / "dashboard" / "app.py"), default_timeout=30).run()
    at.sidebar.radio[0].set_value("Village crossing").run()
    assert not at.exception
    assert int(at.metric[2].value) == len(r["inbox"]) > 0
    assert "Incident recorded" in at.dataframe[0].value["What happened"].tolist()
    at.sidebar.radio[0].set_value("Records").run()
    assert not at.exception
    assert len(at.dataframe[0].value) == len(r["inbox"])


# Review fixes (15 Dec)

def test_one_missed_step_loses_neither_the_warnings_nor_the_cooldown():
    relay = RelayRun("demo", load_config(), toll_m=5000)
    with closing(relay.ledger):
        for t in range(0, 430, 10):
            if t != 210:  # A drops out of tracking once, in the middle of the cooldown
                relay.step(t / 10, [vehicle("A", t, 54)])
        first = [e["t"] for e in relay.events if e["kind"] == "relay_incident"]
        assert first == [20]


def test_carried_copies_survive_a_missed_step_and_still_reach_the_toll():
    relay = RelayRun("demo", load_config(), toll_m=1000)
    with closing(relay.ledger):
        for t in (0, 10, 20):
            relay.step(t, [vehicle("A", t * 15, 54), vehicle("B", t * 15 + 20)])
        relay.step(21, [])  # both missing for one step
        relay.step(22, [vehicle("A", 330), vehicle("B", 350)])
        relay.step(60, [vehicle("B", 1000)])
        assert len(relay.inbox) == 1


def test_a_vehicle_that_leaves_before_the_toll_takes_its_copies_with_it():
    relay = RelayRun("demo", load_config(), toll_m=1000)
    with closing(relay.ledger):
        for t in (0, 10, 20):
            relay.step(t, [vehicle("A", t * 15, 54)])
        assert relay.summary()["in_transit"] == 1 and relay.summary()["undelivered"] == 0
        relay.step(30, [], left=["A"])
        assert relay.summary()["in_transit"] == 0 and relay.summary()["undelivered"] == 1


def test_a_carrier_cannot_test_guesses_of_whose_record_it_holds():
    """Everything a carrier knows: the record, the code and the public settings, but not the secret."""
    cfg = load_config()
    incident = sequence(Onboard("demo", "A", cfg), 0)
    guess = sequence(Onboard("demo", "A", load_config(overrides={"relay.secret": "a wrong guess"})), 0)
    assert guess.subject_ref != incident.subject_ref and guess.event_id != incident.event_id
    assert hash_tag("A", incident.event_id) != incident.subject_ref
    assert authority_ref("A", incident.event_id, cfg["relay"]["secret"]) == incident.subject_ref


def test_copies_are_shared_only_with_vehicles_going_the_same_way():
    relay = RelayRun("demo", load_config(), toll_m=1000)
    with closing(relay.ledger):
        for t in (0, 10, 20):
            relay.step(t, [vehicle("A", t * 15, 54)])
        oncoming = [VehicleState(f"O{i}", 310 + i, 35, -1) for i in range(4)]
        relay.step(21, [vehicle("A", 315, 54), vehicle("B", 350), *oncoming])
        relay.step(22, [vehicle("A", 330, 54), vehicle("B", 360), *oncoming])
        assert [e["dst"] for e in relay.events if e["kind"] == "relay_copy"] == ["B"]


def test_an_altered_copy_is_flagged_for_the_reviewer():
    genuine = sequence(Onboard("demo", "A", load_config()), 0)
    altered = replace(genuine, speeds=(140.0, 140.0, 140.0))
    with closing(TollLedger()) as ledger:
        assert ledger.submit(altered, 100)
        assert ledger.submit(genuine, 101) is None
        assert ledger.conflicts == [genuine.event_id]
        assert ledger.submit(altered, 102) is None and len(ledger.conflicts) == 1


def test_a_relay_run_is_not_scored_as_roadside_fines():
    with pytest.raises(ValueError, match="relay"):
        score_fines({"meta": {"relay": {}}, "events": [], "truth": []})


def test_map_page_prefers_a_roadside_run(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(data, "RUNS_DIR", tmp_path)
    run("village", 1, 1.0, {}, out_root=tmp_path, quiet=True)
    run("village", 1, 1.0, {"relay.enabled": True}, out_root=tmp_path, quiet=True)
    at = AppTest.from_file(str(data.ROOT / "dashboard" / "app.py"), default_timeout=30).run()
    at.sidebar.radio[0].set_value("Map").run()
    assert not at.exception
    assert {"U1", "U2", "U3", "U4"} <= set(at.dataframe[0].value["Unit"])
