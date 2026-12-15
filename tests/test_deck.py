"""The idea presentation is the spec: each run on pages 5 to 8 gives the times it states."""

from functools import cache

from sim.deck import RUNS, replay


@cache
def run(name):
    return replay(RUNS[name])


def events(name, kind):
    return [e for e in run(name)["events"] if e["kind"] == kind]


def to(name, vid):
    return [m for m in run(name)["messages"] if m["to"] == vid]


def test_page_5_car_a_gets_a_second_warning_at_16_kmh_over():
    warnings = events("speed_demo", "relay_warning")
    assert [(w["t"], w["number"], w["speed_kmh"]) for w in warnings] == [(0.0, 1, 58.0), (10.0, 2, 56.0)]
    assert warnings[-1]["speed_kmh"] - run("speed_demo")["limit_kmh"] == 16
    assert all(w["source"] == "onboard" for w in warnings)  # no other vehicle or roadside unit in range


def test_page_6_four_copies_three_deliveries_one_review():
    incident, = events("relay", "relay_incident")
    assert (incident["t"], incident["label"]) == (20.0, "A-001")
    copies = events("relay", "relay_copy")
    assert (copies[0]["t"], copies[0]["dst"]) == (23.0, "B")  # 00:23, B picks up the first copy
    assert sorted(c["dst"] for c in copies) == ["B", "D", "E", "F"]
    deliveries = events("relay", "relay_delivery")
    assert [(d["vid"], d["duplicate"]) for d in deliveries] == [("B", False), ("D", True), ("E", True)]
    assert deliveries[0]["t"] == 50.0  # 00:50, the reader recognises the ID
    assert {e["vid"] for e in events("relay", "relay_left")} == {"A", "F"}  # F leaves the route; A misses the toll
    s = run("relay")["summary"]
    assert (s["relay_copy"], s["relay_delivery"], s["duplicate_copies"], s["unique_reviews"]) == (4, 3, 2, 1)
    review, = run("relay")["inbox"]
    assert review["speeds"] == [58.0, 56.0, 54.0]  # still 54 km/h at the third check


def test_page_6_two_hops_reach_the_reader_only_through_c():
    copies = [(c["t"], c["src"], c["dst"]) for c in events("relay_two_hop", "relay_copy")]
    assert copies == [(23.0, "A", "B"), (37.0, "B", "C")]
    delivery, = events("relay_two_hop", "relay_delivery")
    assert (delivery["t"], delivery["vid"]) == (45.0, "C")


def test_page_6_no_report_without_forwarding_a_long_contact_expiry_or_the_reader():
    for name in ("relay_no_forwarding", "relay_short_contact", "relay_expired", "relay_reader_offline"):
        assert run(name)["summary"]["unique_reviews"] == 0, name
        assert events(name, "relay_warning"), name  # local warnings still work
    assert [c["dst"] for c in events("relay_no_forwarding", "relay_copy")] == ["B"]
    assert [c["dst"] for c in events("relay_short_contact", "relay_copy")] == ["B"]
    assert events("relay_expired", "relay_expired")[0]["t"] > 20 + 180
    assert events("relay_reader_offline", "relay_reader_offline")[0]["vid"] == "C"


def test_page_7_the_roadside_unit_keeps_the_case_private():
    record, = events("roadside", "roadside_record")
    assert (record["t"], record["unit"], record["label"]) == (20.0, "R1", "A-001")
    assert (record["speeds"], record["limit_kmh"]) == ([58.0, 56.0, 54.0], 40.0)
    messages = run("roadside")["messages"]
    assert sum(m["kind"] == "warning" and m["to"] == "A" for m in messages) == 3
    assert sum(m["kind"] == "confirm" and m["from"] == "A" for m in messages) == 3
    receipt, = [m for m in messages if m["kind"] == "receipt"]
    assert (receipt["from"], receipt["to"]) == ("R1", "A")
    assert not to("roadside", "B") and not to("roadside", "U")  # B's add-on radio gets no copy; U has no radio
    assert not any(m["kind"] == "copy" for m in messages)  # no relay packet
    assert {(m["from"], m["to"]) for m in messages if m["kind"] == "zone_limit"} == {("R1", "R2"), ("R2", "R1")}
    assert events("roadside", "roadside_sign")[0]["unit"] == "R1"  # the sign every driver, U too, can see


def test_page_8_at_39_kmh_the_warnings_stop_and_the_counter_resets():
    warnings = [(w["t"], w["number"], w["source"]) for w in events("slows_down", "relay_warning")]
    assert warnings == [(0.0, 1, "R1"), (10.0, 2, "R1")]
    assert not events("slows_down", "roadside_record") and not events("slows_down", "relay_incident")


def test_page_8_the_cooldown_follows_the_car_across_zones():
    first, = events("cooldown", "roadside_record")
    assert (first["t"], first["label"]) == (20.0, "A-001")  # 00:20, R1 records A-001
    held, = events("cooldown", "relay_cooldown")
    assert (held["t"], held["source"], held["cooldown_left_s"]) == (60.0, "onboard", 200.0)  # 01:00, 3 min 20 s left
    second, = events("cooldown", "relay_incident")
    assert (second["t"], second["label"]) == (260.0, "A-002")  # 04:20, a new offline report
