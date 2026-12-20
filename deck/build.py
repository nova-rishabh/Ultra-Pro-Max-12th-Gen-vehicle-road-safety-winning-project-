"""Build the Skorpel pitch deck: python deck/build.py

Fills deck/src/NN_*.html with the figures from deck/figures.py (computed from results/*.csv), renders
each slide to deck/png/NN.png with headless Chromium, prints all slides to docs/Skorpel_Pitch.pdf and
puts the PNGs, full bleed, with speaker notes, into docs/Skorpel_Pitch.pptx. Every figure and its
source row is written to deck/numbers.csv.

Needs: a Chromium or chrome-headless-shell binary (set CHROME, or Playwright's copy in
~/.cache/ms-playwright is found) and python-pptx (pip install python-pptx).
"""

from __future__ import annotations

import csv
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DECK = Path(__file__).resolve().parent
ROOT = DECK.parent
sys.path.insert(0, str(DECK))
from figures import ROOT as _R, compute  # noqa: E402

SRC, BUILD, PNG = DECK / "src", DECK / "build", DECK / "png"
PDF, PPTX = ROOT / "docs" / "Skorpel_Pitch.pdf", ROOT / "docs" / "Skorpel_Pitch.pptx"
W, H = 1920, 1080
BLUE, GREY, LIGHT, INK, SEC, GRID, RED = "#0071E3", "#AEAEB2", "#D2D2D7", "#1D1D1F", "#6E6E73", "#E8E8ED", "#FF3B30"


def chrome() -> str:
    found = os.environ.get("CHROME") or shutil.which("chromium") or shutil.which("google-chrome")
    if not found:
        hits = sorted(glob.glob(os.path.expanduser(
            "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")))
        found = hits[-1] if hits else None
    if not found:
        sys.exit("No Chromium found: set CHROME to a chromium or chrome-headless-shell binary")
    return found


def histogram_svg() -> str:
    """Speed at the crossing, sign off (grey) and on (blue), share of readings per 2 km/h bin."""
    speeds: dict[str, list[float]] = {"never": [], "always": []}
    with (_R / "results" / "crossing_speeds.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            speeds[r["sign"]].append(float(r["speed_kmh"]))
    lo, hi, step = 16, 84, 2
    bins = list(range(lo, hi + step, step))
    w, h, ml, mb, mt = 1000, 540, 70, 64, 20
    pw, ph = w - ml - 20, h - mb - mt

    def share(vals: list[float]) -> list[float]:
        counts = [0] * (len(bins) - 1)
        for v in vals:
            i = int((v - lo) // step)
            if 0 <= i < len(counts):
                counts[i] += 1
        return [c / len(vals) for c in counts]

    off, on = share(speeds["never"]), share(speeds["always"])
    ymax = max(off + on) * 1.12
    x = lambda v: ml + (v - lo) / (hi - lo) * pw  # noqa: E731
    y = lambda s: mt + ph - s / ymax * ph  # noqa: E731

    def path(vals: list[float]) -> str:
        d = f"M{x(lo):.1f},{y(0):.1f}"
        for i, s in enumerate(vals):
            d += f" L{x(bins[i]):.1f},{y(s):.1f} L{x(bins[i + 1]):.1f},{y(s):.1f}"
        return d + f" L{x(hi):.1f},{y(0):.1f}"

    out = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg" '
           f'font-family="Inter Deck, Inter, Arial" >']
    for t in [t for t in (0, 0.04, 0.08, 0.12, 0.16) if t < ymax]:
        out.append(f'<line x1="{ml}" x2="{w - 20}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}" stroke-width="1.5"/>')
        out.append(f'<text x="{ml - 14}" y="{y(t) + 7:.1f}" text-anchor="end" font-size="20" fill="{SEC}">{int(t * 100)}%</text>')
    out.append(f'<path d="{path(off)}" fill="{GRID}" fill-opacity="0.7" stroke="{GREY}" stroke-width="3" stroke-linejoin="round"/>')
    out.append(f'<path d="{path(on)}" fill="{BLUE}" fill-opacity="0.14" stroke="{BLUE}" stroke-width="4" stroke-linejoin="round"/>')
    out.append(f'<line x1="{x(40):.1f}" x2="{x(40):.1f}" y1="{mt - 6}" y2="{y(0):.1f}" stroke="{RED}" stroke-width="3" stroke-dasharray="8 7"/>')
    out.append(f'<text x="{x(40) + 14:.1f}" y="{mt + 16}" font-size="22" font-weight="600" fill="{RED}">Limit 40 km/h</text>')
    out.append(f'<line x1="{ml}" x2="{w - 20}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{GREY}" stroke-width="2"/>')
    for t in range(20, 81, 10):
        out.append(f'<text x="{x(t):.1f}" y="{y(0) + 34:.1f}" text-anchor="middle" font-size="20" fill="{SEC}">{t}</text>')
    out.append(f'<text x="{ml + pw / 2:.1f}" y="{h - 4}" text-anchor="middle" font-size="20" fill="{SEC}">'
               f'Speed at the crossing, km/h (all readings, 10 runs each)</text>')
    out.append(f'<text x="{x(66):.1f}" y="{y(0.12):.1f}" font-size="24" font-weight="700" fill="{BLUE}">Radar sign on</text>')
    out.append(f'<text x="{x(66):.1f}" y="{y(0.105):.1f}" font-size="24" font-weight="700" fill="{SEC}">Posted limit only</text>')
    out.append("</svg>")
    return "\n".join(out)


def radio_bars(f: dict[str, str]) -> str:
    rows = [
        ("One channel", "fcfs", GREY, False),
        ("With message priorities", "prio", GREY, False),
        ("Priorities and 3 channels", "prio3", BLUE, False),
        ("10 Hz position beacons", "beacon", RED, True),
        ("Beacons, priorities, 3 channels", "beacon3", RED, True),
    ]
    out = []
    for label, key, colour, beacon in rows:
        pct = float(f[f"radio_{key}_raw"])
        width = max(pct, 0.6)
        out.append(
            f'<div class="bar-row{" beacon" if beacon else ""}"><div class="bar-label">{label}</div>'
            f'<div class="bar-track"><div class="bar" style="width:{width:.2f}%;background:{colour}"></div></div>'
            f'<div class="bar-val" style="color:{colour if colour != GREY else INK}">{f[f"radio_{key}"]}</div></div>')
    return "\n".join(out)


def fill(text: str, f: dict[str, str], name: str) -> str:
    def rep(m: re.Match[str]) -> str:
        key = m.group(1)
        if key not in f:
            sys.exit(f"{name}: unknown figure {{{{{key}}}}}")
        return f[key]
    return re.sub(r"\{\{(\w+)\}\}", rep, text)


def read_notes(f: dict[str, str]) -> dict[str, str]:
    notes: dict[str, str] = {}
    cur = None
    for line in (SRC / "notes.txt").read_text().splitlines():
        m = re.match(r"^## (\d\d)\s*$", line)
        if m:
            cur = m.group(1)
            notes[cur] = ""
        elif cur:
            notes[cur] += line + "\n"
    return {k: fill(v.strip(), f, f"notes {k}") for k, v in notes.items()}


def main() -> None:
    figs = compute()
    f = {k: v for k, (v, _) in figs.items()}
    f["hist_svg"] = histogram_svg()
    f["radio_bars"] = radio_bars(f)

    with (DECK / "numbers.csv").open("w", newline="") as out:
        w = csv.writer(out)
        w.writerow(["key", "value", "source"])
        for k, (v, s) in figs.items():
            w.writerow([k, v, s])

    BUILD.mkdir(exist_ok=True)
    PNG.mkdir(exist_ok=True)
    for old in PNG.glob("*.png"):
        old.unlink()
    slides = sorted(SRC.glob("[0-9][0-9]_*.html"))
    if len(slides) > 10:
        sys.exit("The event allows 10 slides or fewer")
    head = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<title>Skorpel pitch</title><link rel="stylesheet" href="../src/style.css"><style>@page{size:1920px 1080px;margin:0}</style></head><body>')
    bodies = []
    exe = chrome()
    for i, src in enumerate(slides, 1):
        body = fill(src.read_text(), f, src.name).replace("{{page}}", str(i))
        body = body.replace("__PAGE__", f"{i} / {len(slides)}")
        bodies.append(body)
        page = BUILD / f"{i:02d}.html"
        page.write_text(head + body + "</body></html>")
        subprocess.run([exe, "--headless", "--hide-scrollbars", "--force-device-scale-factor=2",
                        f"--window-size={W},{H}", "--virtual-time-budget=3000", "--allow-file-access-from-files",
                        f"--screenshot={PNG / f'{i:02d}.png'}", page.as_uri()],
                       check=True, capture_output=True)
        print("rendered", PNG / f"{i:02d}.png")

    allpage = BUILD / "all.html"
    allpage.write_text(head + "\n".join(bodies) + "</body></html>")
    subprocess.run([exe, "--headless", "--virtual-time-budget=3000", "--allow-file-access-from-files",
                    "--no-pdf-header-footer", f"--print-to-pdf={PDF}", allpage.as_uri()],
                   check=True, capture_output=True)
    print("wrote", PDF)

    build_pptx(len(slides), read_notes(f))


def build_pptx(n: int, notes: dict[str, str]) -> None:
    from pptx import Presentation  # noqa: PLC0415
    from pptx.util import Emu  # noqa: PLC0415

    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)  # 13.333 x 7.5 in, 16:9
    blank = prs.slide_layouts[6]
    for i in range(1, n + 1):
        s = prs.slides.add_slide(blank)
        s.shapes.add_picture(str(PNG / f"{i:02d}.png"), 0, 0, prs.slide_width, prs.slide_height)
        s.notes_slide.notes_text_frame.text = notes.get(f"{i:02d}", "")
    prs.core_properties.title = "Skorpel pitch"
    prs.core_properties.author = "Team T1"
    prs.save(PPTX)
    print("wrote", PPTX)


if __name__ == "__main__":
    main()
