"""Firmware logic shared by both boards (firmware/common), compiled and run on the host."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(shutil.which("g++") is None, reason="g++ is not installed")
@pytest.mark.parametrize("name", ["tracker_test", "alert_test"])
def test_firmware_host_tests_pass(tmp_path, name):
    exe = tmp_path / name
    build = subprocess.run(["g++", "-std=c++17", "-Wall", "-Werror", "-I", str(ROOT / "firmware/common"),
                            str(ROOT / f"tests/firmware/{name}.cpp"), "-o", str(exe)],
                           capture_output=True, text=True, timeout=120)
    assert build.returncode == 0, build.stderr
    result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
