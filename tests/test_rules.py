"""docs/TEST_PLAN.md section 1, rules."""

from velink.messages import PassReport
from velink.rules import is_over_limit, is_violation, is_violation_speed, is_wrong_way

ORDER = ["U1", "U2", "U3", "U4"]


def report(unit: str, speed: float, tag: str | None = "abc") -> PassReport:
    return PassReport(unit, 0.0, speed, 1, tag, speed > 40, False)


def test_is_over_limit():
    assert is_over_limit(41, 40)
    assert not is_over_limit(40, 40)


def test_is_violation_speed_boundary():
    assert not is_violation_speed(44, 40, 0.10)
    assert is_violation_speed(44.1, 40, 0.10)


def test_violation_three_consecutive_same_tag():
    chain = [report("U1", 50), report("U2", 50), report("U3", 50)]
    assert is_violation(chain, 40, 0.10, ORDER)


def test_violation_uses_last_three():
    chain = [report("U1", 30), report("U2", 50), report("U3", 50), report("U4", 50)]
    assert is_violation(chain, 40, 0.10, ORDER)


def test_no_violation_cases():
    assert not is_violation([report("U1", 50), report("U2", 50)], 40, 0.10, ORDER)
    assert not is_violation([report("U1", 50), report("U2", 50), report("U4", 50)], 40, 0.10, ORDER)
    assert not is_violation([report("U1", 50), report("U2", 50, "zzz"), report("U3", 50)], 40, 0.10, ORDER)
    assert not is_violation([report("U1", 50, None), report("U2", 50, None), report("U3", 50, None)], 40, 0.10, ORDER)
    assert not is_violation([report("U1", 50), report("U2", 50), report("U3", 44.0)], 40, 0.10, ORDER)
    assert not is_violation([report("U1", 50), report("U2", 50), report("X9", 50)], 40, 0.10, ORDER)


def test_is_wrong_way():
    assert is_wrong_way(-1, +1, 30, 5)
    assert not is_wrong_way(-1, +1, 3, 5)
    assert not is_wrong_way(+1, +1, 30, 5)


def test_violation_needs_times_in_order():
    def chain(*times):
        return [PassReport(u, t, 50.0, 1, "tag", True, True) for u, t in zip(("U1", "U2", "U3"), times)]
    order = ["U1", "U2", "U3"]
    assert is_violation(chain(0.0, 18.0, 36.0), 40.0, 0.10, order)
    assert not is_violation(chain(300.0, 18.0, 336.0), 40.0, 0.10, order)
