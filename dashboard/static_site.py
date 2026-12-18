"""Static copy of the dashboard for hosting (Vercel): python dashboard/static_site.py [--out site].

Streamlit needs a live server, so this runs the same result pages (dashboard/results_view.py) against a
small stand-in for `streamlit` that writes HTML instead, and draws the same Altair charts in the browser
with Vega-Embed. One page, one section per result, read from results/ at build time.
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import results_view  # noqa: E402

REPO_URL = "https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project-"
SECTIONS = [  # (anchor, nav label, page)
    ("crossing", "Crossing", results_view.page_crossing),
    ("recheck", "Recheck", results_view.page_recheck),
    ("radio", "Radio load", results_view.page_radio),
    ("bend", "Blind bend", results_view.page_bend),
    ("bench", "Bench test", results_view.page_bench),
]
VEGA = ("https://cdn.jsdelivr.net/npm/vega@6", "https://cdn.jsdelivr.net/npm/vega-lite@6",
        "https://cdn.jsdelivr.net/npm/vega-embed@7")
MEDIA = {"crossing_replay.mp4": ROOT / "results" / "crossing_replay.mp4",       # copied when present
         "simulation.mp4": ROOT / "animation" / "renders" / "vehilink_crossing_simulation.mp4"}


class _Column:
    def __init__(self, sink: "HtmlSink") -> None:
        self.sink, self.parts = sink, []

    def __enter__(self) -> "_Column":
        self.sink.stack.append(self.parts)
        return self

    def __exit__(self, *exc: object) -> None:
        self.sink.stack.pop()


class HtmlSink:
    """The parts of the Streamlit API the result pages use, writing HTML."""
    STATIC = True

    def __init__(self) -> None:
        self.stack: list[list[Any]] = [[]]
        self.charts: list[tuple[str, dict[str, Any]]] = []

    @property
    def out(self) -> list[Any]:
        return self.stack[-1]

    def markdown(self, text: str, unsafe_allow_html: bool = False) -> None:
        self.out.append(text if unsafe_allow_html else f"<p>{html.escape(text)}</p>")

    def caption(self, text: str) -> None:
        self.out.append(f'<p class="caption">{html.escape(text)}</p>')

    def info(self, text: str) -> None:
        self.out.append(f'<div class="card">{html.escape(text)}</div>')

    def code(self, text: str, language: str = "") -> None:
        self.out.append(f'<pre class="code"><code>{html.escape(text)}</code></pre>')

    def dataframe(self, df: Any, hide_index: bool = True) -> None:
        self.out.append(df.to_html(index=not hide_index, classes="data", border=0,
                                   float_format=lambda v: f"{v:.4g}"))

    def altair_chart(self, chart: Any, use_container_width: bool = True) -> None:
        spec = chart.to_dict()
        spec["width"] = "container"
        spec["autosize"] = {"type": "fit", "contains": "padding"}
        cid = f"chart{len(self.charts)}"
        self.charts.append((cid, spec))
        self.out.append(f'<div class="chart" id="{cid}"></div>')

    def columns(self, spec: Any, gap: str = "large") -> list[_Column]:
        weights = [1] * spec if isinstance(spec, int) else list(spec)
        cols = [_Column(self) for _ in weights]
        self.out.append(("cols", weights, cols))
        return cols

    @contextmanager
    def expander(self, label: str) -> Iterator[None]:
        inner: list[Any] = []
        self.stack.append(inner)
        try:
            yield
        finally:
            self.stack.pop()
            self.out.append(f'<details class="data"><summary>{html.escape(label)}</summary>{render(inner)}</details>')


def render(parts: list[Any]) -> str:
    out = []
    for p in parts:
        if isinstance(p, tuple) and p[0] == "cols":
            _, weights, cols = p
            template = " ".join(f"minmax(0,{w}fr)" for w in weights)
            cells = "".join(f'<div class="col">{render(c.parts)}</div>' for c in cols)
            out.append(f'<div class="cols" style="grid-template-columns:{template}">{cells}</div>')
        else:
            out.append(p)
    return "\n".join(out)


PAGE_CSS = """
:root { --ink:#1D1D1F; --muted:#6E6E73; --faint:#86868B; --blue:#0071E3; --tint:#F5F5F7; --line:#E8E8ED; }
* { box-sizing: border-box; }
html { scroll-behavior: smooth; scroll-padding-top: 64px; }
body { margin: 0; background: #FFFFFF; color: var(--ink); font-family: Inter, -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif; -webkit-font-smoothing: antialiased; }
nav.top { position: sticky; top: 0; z-index: 10; background: rgba(255,255,255,.78); backdrop-filter: saturate(180%) blur(20px); -webkit-backdrop-filter: saturate(180%) blur(20px); border-bottom: 1px solid rgba(0,0,0,.06); }
nav.top .in { max-width: 1180px; margin: 0 auto; padding: 0 24px; height: 52px; display: flex; align-items: center; gap: 28px; }
nav.top .brand { font-weight: 700; font-size: 1.05rem; letter-spacing: -.01em; margin-right: auto; color: var(--ink); text-decoration: none; }
nav.top a.l { color: var(--muted); text-decoration: none; font-size: .86rem; font-weight: 500; }
nav.top a.l:hover { color: var(--ink); }
.wrap { max-width: 1180px; margin: 0 auto; padding: 0 24px; }
header.hero { text-align: center; padding: 110px 24px 70px; }
header.hero h1 { font-size: clamp(2.8rem, 7vw, 5.2rem); line-height: 1.04; letter-spacing: -.035em; margin: 0 0 18px; font-weight: 700; }
header.hero > p { font-size: clamp(1.15rem, 2vw, 1.5rem); color: var(--muted); max-width: 46ch; margin: 0 auto 28px; line-height: 1.4; }
header.hero .three { display: flex; justify-content: center; gap: 14px; flex-wrap: wrap; margin-top: 34px; }
header.hero .three div { background: var(--tint); border-radius: 22px; padding: 22px 26px; width: 300px; text-align: left; }
header.hero .three b { display: block; font-size: 1.1rem; margin-bottom: 6px; }
header.hero .three span { color: var(--muted); font-size: .95rem; line-height: 1.45; }
.honest { max-width: 820px; margin: 0 auto 30px; background: #FFF8EC; color: #7A4B00; border-radius: 16px; padding: 14px 20px; font-size: .93rem; line-height: 1.5; text-align: left; }
section.page { padding: 72px 0 40px; border-top: 1px solid var(--line); }
.cols { display: grid; gap: 40px; margin: 0 0 8px; }
.chart { width: 100%; min-height: 200px; }
p.caption { color: var(--faint); font-size: .88rem; line-height: 1.5; margin: .6rem 0 1.4rem; }
pre.code { background: var(--tint); border-radius: 12px; padding: 14px 18px; font-size: .88rem; overflow-x: auto; }
details.data { border: 1px solid var(--line); border-radius: 14px; padding: 12px 18px; margin: 12px 0 0; }
details.data summary { cursor: pointer; font-weight: 500; font-size: .95rem; }
details.data table { display: block; overflow: auto; max-height: 420px; }
table.data { border-collapse: collapse; font-size: .8rem; margin-top: 12px; }
table.data th, table.data td { padding: 6px 10px; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
table.data th { color: var(--muted); font-weight: 600; position: sticky; top: 0; background: #fff; }
section.film { padding: 0 0 40px; }
video.film { display: block; width: 100%; border-radius: 28px; box-shadow: 0 30px 80px rgba(0,0,0,.12); background: #fff; }
video.replay { display: block; width: 100%; border-radius: 22px; background: #fff; margin: 6px 0 4px; }
footer { border-top: 1px solid var(--line); margin-top: 60px; padding: 34px 24px 60px; color: var(--faint); font-size: .85rem; line-height: 1.6; }
footer a { color: var(--blue); text-decoration: none; }
@media (max-width: 820px) { .cols { grid-template-columns: minmax(0,1fr) !important; } nav.top a.l { display: none; } header.hero { padding-top: 70px; } }
"""

HERO = """<header class="hero">
<h1>Safer speeds at rural crossings.</h1>
<p>A radar sign warns every driver. A second sensor checks it worked. A &#8377;606 box passes hazard alerts between cars without mobile data.</p>
<div class="honest">Every number on this page comes from a simulation of a real road (NH-503 near Una, Himachal Pradesh) with placeholder traffic, or from a radio model. No road footage was filmed and no hardware has been built. How drivers respond to the sign is an assumption from published studies.</div>
<div class="three">
<div><b>A. Radar sign</b><span>Measures each vehicle 40 m out and warns at once when it is over the limit. Works with zero equipped cars.</span></div>
<div><b>B. Recheck</b><span>A second radar at the crossing compares sign-on and sign-off periods over all vehicles.</span></div>
<div><b>C. ESP32 retrofit</b><span>Short hazard alerts over ESP-NOW with four priorities. No router, no SIM.</span></div>
</div></header>"""

FILM = ('<section class="film"><div class="wrap"><video class="film" src="simulation.mp4" autoplay muted loop playsinline '
        'preload="metadata"></video><p class="caption">The crossing, animated from the simulation: every vehicle position comes '
        'from SUMO, run twice with the same traffic. Placeholder traffic; driver response assumed.</p></div></section>')

REPLAY = ('<video class="replay" src="crossing_replay.mp4" autoplay muted loop playsinline preload="metadata"></video>'
          '<p class="caption">Replay of one seed: every vehicle at the crossing, posted limit only (left) and radar '
          'sign on (right). Simulation.</p>')


def _sections(sink: HtmlSink) -> list[str]:
    out = []
    for anchor, _, page in SECTIONS:
        sink.stack = [[]]
        page()
        body = render(sink.stack[0])
        if anchor == "crossing" and (ROOT / "results" / "crossing_replay.mp4").exists():
            body = body.replace('<div class="tiles">', REPLAY + '<div class="tiles">', 1)
        out.append(f'<section class="page" id="{anchor}"><div class="wrap">{body}</div></section>')
    return out


def build(out: Path) -> Path:
    sink = HtmlSink()
    real_st = results_view.st
    results_view.st = sink  # type: ignore[assignment]
    try:
        sections = _sections(sink)
    finally:
        results_view.st = real_st
    out.mkdir(parents=True, exist_ok=True)
    for name, src in MEDIA.items():
        if src.exists():
            shutil.copy2(src, out / name)
    nav = "".join(f'<a class="l" href="#{a}">{html.escape(label)}</a>' for a, label, _ in SECTIONS)
    charts = json.dumps(dict(sink.charts))
    scripts = "".join(f'<script src="{u}"></script>' for u in VEGA)
    # Streamlit wraps markdown in a test-id container; the static page has none.
    css = (results_view.CSS.replace("<style>", "").replace("</style>", "")
           .replace('div[data-testid="stMarkdownContainer"] ', ""))
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>VehiLink</title>
<meta name="description" content="A radar sign that warns every driver at a rural crossing, a second sensor that checks, and an ESP32 box for offline hazard alerts. Simulation results.">
<style>{css}{PAGE_CSS}</style>{scripts}</head>
<body>
<nav class="top"><div class="in"><a class="brand" href="#">VehiLink</a>{nav}<a class="l" href="{REPO_URL}">GitHub</a></div></nav>
{HERO}
{FILM if MEDIA["simulation.mp4"].exists() else ""}
{"".join(sections)}
<footer><div class="wrap">Team T1, Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT): Rishabh, Shaurya, Aaryav.
Simulation with SUMO (Eclipse, EPL-2.0) on OpenStreetMap roads (&copy; OpenStreetMap contributors, ODbL). Charts: Vega-Lite via Altair. Font: Inter (SIL OFL).
Sources and assumptions: <a href="{REPO_URL}/blob/final/submission/docs/SOURCES.md">SOURCES.md</a>, <a href="{REPO_URL}/blob/final/submission/docs/ASSUMPTIONS.md">ASSUMPTIONS.md</a>.
Code, and how to reproduce every number: <a href="{REPO_URL}">GitHub</a>.</div></footer>
<script>
const charts = {charts};
for (const [id, spec] of Object.entries(charts)) {{
  vegaEmbed('#' + id, spec, {{actions: false, renderer: 'svg'}}).catch(console.error);
}}
</script>
</body></html>"""
    (out / "index.html").write_text(page, encoding="utf-8")
    return out / "index.html"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=str(ROOT / "site"))
    print(build(Path(p.parse_args(argv).out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
