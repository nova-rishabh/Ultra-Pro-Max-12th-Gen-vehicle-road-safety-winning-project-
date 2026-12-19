"""Shared pytest setup.

Without SUMO installed (the no-SUMO path in README section 4), tests that start a SUMO run are
reported as skipped instead of failed. With SUMO installed nothing changes: a broken SUMO install
still fails loudly.
"""

from __future__ import annotations

import importlib.util

import pytest

SUMO_MODULES = {"libsumo", "sumo", "traci", "sumolib"}
HAVE_SUMO = importlib.util.find_spec("libsumo") is not None and importlib.util.find_spec("sumo") is not None
NO_SUMO = "SUMO is not installed: pip install -r requirements.txt to run this test"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> object:
    outcome = yield
    if HAVE_SUMO or call.excinfo is None:
        return
    exc = call.excinfo.value
    if isinstance(exc, ModuleNotFoundError) and exc.name in SUMO_MODULES:
        report = outcome.get_result()
        report.outcome = "skipped"
        report.longrepr = (str(item.path), item.location[1] or 0, f"Skipped: {NO_SUMO}")
