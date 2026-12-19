"""The static results site (dashboard/static_site.py) builds, links what a judge needs and stays honest."""

from pathlib import Path

from dashboard import static_site


def test_site_builds_with_links_and_simulation_labels(tmp_path: Path) -> None:
    page = static_site.build(tmp_path / "site").read_text(encoding="utf-8")
    assert static_site.REPO_URL in page
    assert 'href="#simulator"' in page or not static_site.SIMULATOR.exists()
    assert "simulated traffic on NH-503" in page and "Two ESP32 boards" in page
    assert "no hardware has been built" not in page
    if (static_site.ROOT / "results" / "VehiLink_Three_Run_Results.csv").exists():
        assert "300 of 300 messages reached the second board" in page
    assert "Simulation" in page  # every result page carries the label
    assert "/blob/main/docs/SOURCES.md" in page
    if any(d.exists() for d in static_site.DECKS):
        assert (tmp_path / "site" / "deck.pdf").exists() and 'href="deck.pdf"' in page


def test_video_link_is_hidden_until_there_is_one(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(static_site, "VIDEO_URL", "")
    page = static_site.build(tmp_path / "a").read_text(encoding="utf-8")
    assert "link coming" in page
    monkeypatch.setattr(static_site, "VIDEO_URL", "https://example.org/v")
    page = static_site.build(tmp_path / "b").read_text(encoding="utf-8")
    assert 'href="https://example.org/v"' in page and "link coming" not in page
