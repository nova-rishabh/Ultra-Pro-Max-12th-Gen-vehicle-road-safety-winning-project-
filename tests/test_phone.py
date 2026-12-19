"""The phone demo's copy of the in-car rules (phone/rules.js) stays in step with velink."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from phone.make_cases import OUT, build

ROOT = Path(__file__).resolve().parent.parent


def test_cases_file_matches_what_velink_decides_now():
    # Stale after a rule or config change: run `python phone/make_cases.py` and commit the result.
    assert json.loads(OUT.read_text()) == json.loads(json.dumps(build(), allow_nan=False))


def test_cases_show_the_presentation_times():
    drives = {d["name"]: d for d in build()["drives"]}
    events = lambda name: [(s[0], e["warning"], e["incident"]) for s, e in zip(drives[name]["samples"], drives[name]["expected"])
                           if e["warning"] or e["incident"]]
    assert events("second_warning") == [(0.0, 1, None), (10.0, 2, None)]
    assert events("incident")[-1] == (20.0, 3, "A-001")
    assert events("slows_down") == [(0.0, 1, None), (10.0, 2, None)]
    cooldown = drives["cooldown"]
    at_60 = cooldown["expected"][60]
    assert (at_60["warning"], at_60["incident"], at_60["cooldown_left_s"]) == (3, None, 200.0)  # 3 min 20 s left at 01:00
    assert events("cooldown")[-1] == (260.0, 3, "A-002")  # 04:20


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_phone_rules_give_velinks_answers():
    result = subprocess.run(["node", "--test", "phone/rules.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
