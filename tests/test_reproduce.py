"""Check the CLI verdict with real Git output, without rerunning the simulations."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import reproduce


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    if not shutil.which("git"):
        pytest.skip("Git is needed for the repository comparison")
    monkeypatch.setattr(reproduce, "ROOT", tmp_path)
    monkeypatch.setattr(reproduce, "have_sumo", lambda: False)
    monkeypatch.setattr(reproduce, "step", lambda *args: True)
    monkeypatch.setattr(sys, "argv", ["scripts/reproduce.py"])
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    for name in ("results/crossing.csv", "simulator/data.js", "animation/assets/sim.js"):
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.write_text("original\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "--no-gpg-sign", "-qm", "Baseline"], cwd=tmp_path, check=True)
    return tmp_path


def test_matching_data_passes_despite_chart_changes(repo: Path, capsys) -> None:
    (repo / "results/crossing.png").write_bytes(b"rendered chart")
    assert reproduce.main() == 0
    output = capsys.readouterr().out
    assert "PASS (identical)" in output
    assert "RESULT: PASS" in output


@pytest.mark.parametrize(("name", "change"), [
    ("results/crossing.csv", "modify"),
    ("simulator/data.js", "stage"),
    ("animation/assets/sim.js", "delete"),
    ("results/new.csv", "add"),
])
def test_changed_output_fails_the_run(repo: Path, name: str, change: str, capsys) -> None:
    path = repo / name
    if change == "delete":
        path.unlink()
    else:
        path.write_text("changed\n", encoding="utf-8")
    if change == "stage":
        subprocess.run(["git", "add", name], cwd=repo, check=True)

    assert reproduce.main() == 1
    output = capsys.readouterr().out
    assert name in output
    assert "RESULT: FAIL (results match the repository)" in output
    assert "RESULT: PASS" not in output


@pytest.mark.parametrize("problem", ["broken checkout", "missing git", "no checkout"])
def test_unavailable_comparison_fails_the_run(repo: Path, problem: str, monkeypatch, capsys) -> None:
    if problem == "broken checkout":
        monkeypatch.setenv("GIT_DIR", str(repo / "invalid"))
    elif problem == "missing git":
        monkeypatch.setenv("PATH", "")
    else:
        monkeypatch.setattr(reproduce, "ROOT", repo / "results")
    assert reproduce.main() == 1
    output = capsys.readouterr().out
    assert "RESULT: FAIL" in output
    assert "PASS (identical)" not in output


def test_quick_mode_does_not_compare_results(repo: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["scripts/reproduce.py", "--quick"])
    (repo / "results/crossing.csv").unlink()
    assert reproduce.main() == 0
    assert "results match the repository" not in capsys.readouterr().out
