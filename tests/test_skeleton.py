"""Checks that the skeleton is wired up. Real tests per module: docs/TEST_PLAN.md section 1."""

import ast
from pathlib import Path

from velink.config import load_config
from velink.messages import Envelope, PassReport

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = {"sumo", "libsumo", "traci", "pandas", "streamlit", "cv2"}


def test_config_loads_and_overrides():
    config = load_config(overrides={"rules.limit_kmh": 50.0})
    assert config["rules"]["limit_kmh"] == 50.0
    assert config["lora"]["sf"] == 7


def test_unknown_override_is_rejected():
    try:
        load_config(overrides={"rules.no_such_key": 1})
    except KeyError:
        return
    raise AssertionError("unknown key was accepted")


def test_envelope_size():
    report = PassReport("U1", 0.0, 50.0, 1, None, True, True)
    assert Envelope("m1", "U1", "U2", 0, report).size_bytes() == 28


def test_velink_has_no_simulation_imports():
    for path in (ROOT / "velink").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            assert not FORBIDDEN.intersection(names), f"{path.name} imports {names}"
