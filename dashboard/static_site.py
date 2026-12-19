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
SIMULATOR = ROOT / "simulator" / "index.html"  # interactive crossing simulator, served at /simulator/
VEGA = ("https://cdn.jsdelivr.net/npm/vega@6", "https://cdn.jsdelivr.net/npm/vega-lite@6",
        "https://cdn.jsdelivr.net/npm/vega-embed@7")
DECKS = (ROOT / "docs" / "VehiLink_Pitch.pdf", ROOT / "docs" / "VehiLink_Standalone.pdf")  # first found is served
VIDEO_URL = ""  # the 2-minute video, once uploaded (unlisted YouTube or Drive); the link is hidden while empty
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
header.hero p.kicker { font-size: .86rem; font-weight: 600; color: var(--blue); letter-spacing: .01em; margin: 0 auto 18px; max-width: none; }
.cta { display: flex; justify-content: center; flex-wrap: wrap; gap: 12px; margin: 0 0 34px; }
.cta a { display: inline-block; padding: 11px 22px; border-radius: 980px; font-size: .98rem; font-weight: 500; text-decoration: none; color: var(--blue); border: 1px solid rgba(0,113,227,.35); }
.cta a.primary { background: var(--blue); color: #fff; border-color: var(--blue); }
.cta a:hover { border-color: var(--blue); }
.cta span.soon { display: inline-block; padding: 11px 22px; border-radius: 980px; font-size: .98rem; color: var(--faint); border: 1px dashed var(--line); }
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
section.sim { background: #000; color: #f5f5f7; padding: 88px 0 72px; margin-top: 40px; }
section.sim .eyebrow2 { font-size: .82rem; font-weight: 600; color: #2997ff; text-transform: uppercase; letter-spacing: .02em; margin: 0 0 .5rem; }
section.sim h2 { font-size: clamp(2.2rem, 5vw, 3.6rem); line-height: 1.06; letter-spacing: -.03em; margin: 0 0 14px; font-weight: 700; }
section.sim p.lede2 { color: #a1a1a6; font-size: 1.2rem; line-height: 1.45; max-width: 60ch; margin: 0 0 30px; }
.simframe { position: relative; width: 100%; height: min(78vh, 820px); min-height: 560px; border-radius: 28px; overflow: hidden; background: #131719; box-shadow: 0 30px 80px rgba(0,0,0,.5); }
.simframe iframe { width: 100%; height: 100%; border: 0; display: block; }
section.sim .simlinks { display: flex; gap: 22px; margin-top: 18px; font-size: .95rem; }
section.sim .simlinks a { color: #2997ff; text-decoration: none; }
section.sim p.caption { color: #86868b; }
/* Video player: one look for every video on the page */
.player { position: relative; border-radius: 28px; overflow: hidden; background: #fff; box-shadow: 0 30px 80px rgba(0,0,0,.12); margin: 6px 0 4px; }
.player.small { border-radius: 22px; box-shadow: 0 12px 40px rgba(0,0,0,.08); }
.player video { display: block; width: 100%; cursor: pointer; }
.player .big { position: absolute; left: 50%; top: 50%; width: 88px; height: 88px; margin: -44px 0 0 -44px; border: 0; border-radius: 50%; background: rgba(29,29,31,.72); backdrop-filter: blur(20px) saturate(180%); -webkit-backdrop-filter: blur(20px) saturate(180%); display: flex; align-items: center; justify-content: center; cursor: pointer; opacity: 0; transform: scale(.9); transition: opacity .25s, transform .25s; pointer-events: none; }
.player.paused .big, .player.ended .big { opacity: 1; transform: scale(1); pointer-events: auto; }
.player .big svg { width: 34px; height: 34px; fill: #fff; }
.player .bar { position: absolute; left: 50%; bottom: 18px; transform: translateX(-50%); width: min(720px, calc(100% - 36px)); display: flex; align-items: center; gap: 6px; padding: 8px 14px; border-radius: 980px; background: rgba(29,29,31,.72); backdrop-filter: blur(20px) saturate(180%); -webkit-backdrop-filter: blur(20px) saturate(180%); color: #fff; opacity: 0; transition: opacity .25s; }
.player:hover .bar, .player.paused .bar, .player.ended .bar, .player:focus-within .bar { opacity: 1; }
.player .bar button { flex: none; width: 34px; height: 34px; border: 0; border-radius: 50%; background: transparent; color: #fff; display: flex; align-items: center; justify-content: center; cursor: pointer; }
.player .bar button:hover { background: rgba(255,255,255,.14); }
.player .bar button svg { width: 18px; height: 18px; fill: #fff; }
.player .bar .speed { width: auto; padding: 0 10px; border-radius: 980px; font: 600 13px Inter, sans-serif; }
.player .time { flex: none; font: 500 13px Inter, sans-serif; font-variant-numeric: tabular-nums; color: rgba(255,255,255,.85); min-width: 82px; text-align: center; }
.player input[type=range] { flex: 1; -webkit-appearance: none; appearance: none; height: 4px; border-radius: 2px; background: linear-gradient(#fff,#fff) 0/var(--p,0%) 100% no-repeat, rgba(255,255,255,.3); cursor: pointer; }
.player input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 14px; height: 14px; border-radius: 50%; background: #fff; box-shadow: 0 1px 4px rgba(0,0,0,.3); }
.player input[type=range]::-moz-range-thumb { width: 14px; height: 14px; border: 0; border-radius: 50%; background: #fff; }
@media (max-width: 820px) { .player .bar .speed, .player .bar .fs { display: none; } .player .time { min-width: 70px; } }
footer { border-top: 1px solid var(--line); margin-top: 60px; padding: 34px 24px 60px; color: var(--faint); font-size: .85rem; line-height: 1.6; }
footer a { color: var(--blue); text-decoration: none; }
@media (max-width: 820px) { .cols { grid-template-columns: minmax(0,1fr) !important; } nav.top a.l { display: none; } nav.top a.l.keep { display: inline; } header.hero { padding-top: 56px; } header.hero .three div { width: 100%; } .simframe { min-height: 480px; } }
"""

HERO = """<header class="hero">
<p class="kicker">Road Safety Hackathon 2027 &middot; Theme 1: Safer speeds on rural roads and highways</p>
<h1>Safer speeds at rural crossings.</h1>
<p>A radar sign warns every driver. A second sensor checks it worked. A &#8377;606 box passes hazard alerts between cars without mobile data.</p>
{CTA}
<div class="honest">Every number on this page comes from a simulation of a real road (NH-503 near Una, Himachal Pradesh) with placeholder traffic, or from a radio model. No road footage was filmed and no hardware has been built. How drivers respond to the sign is an assumption from published studies.</div>
<div class="three">
<div><b>A. Radar sign</b><span>Measures each vehicle 40 m out and warns at once when it is over the limit. Works with zero equipped cars.</span></div>
<div><b>B. Recheck</b><span>A second radar at the crossing compares sign-on and sign-off periods over all vehicles.</span></div>
<div><b>C. ESP32 retrofit</b><span>Short hazard alerts over ESP-NOW with four priorities. No router, no SIM.</span></div>
</div></header>"""

SIM_SECTION = """<section class="sim" id="simulator"><div class="wrap">
<p class="eyebrow2">Try it</p><h2>Drive the crossing yourself.</h2>
<p class="lede2">Switch the radar sign on and off, follow one car from the driver's seat, compare both runs side by side, knock out the crossing radar, or send a hazard alert over the retrofit link.</p>
<div class="simframe"><iframe src="simulator/" title="VehiLink crossing simulator" loading="lazy" allow="fullscreen" allowfullscreen></iframe></div>
<div class="simlinks"><a href="simulator/" target="_blank" rel="noopener">Open full screen &#8599;</a></div>
<p class="caption">Replays 16 vehicles from the SUMO simulation (one seed, placeholder traffic) on a road drawn shorter than the real 250 m. The full results, over 10 seeds, are in the sections below.</p>
</div></section>"""

FILM = ('<section class="film"><div class="wrap"><div class="player"><video src="simulation.mp4" autoplay muted playsinline '
        'preload="auto"></video></div><p class="caption">The crossing, animated from the simulation: every vehicle position comes '
        'from SUMO, run twice with the same traffic. Placeholder traffic; driver response assumed.</p></div></section>')

REPLAY = ('<div class="player small"><video src="crossing_replay.mp4" muted playsinline preload="metadata"></video></div>'
          '<p class="caption">Replay of one seed: every vehicle at the crossing, posted limit only (left) and radar '
          'sign on (right). Simulation.</p>')


ICONS = {
    "play": '<svg viewBox="0 0 24 24"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.4-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>',
    "pause": '<svg viewBox="0 0 24 24"><rect x="6.5" y="5" width="4" height="14" rx="1.2"/><rect x="13.5" y="5" width="4" height="14" rx="1.2"/></svg>',
    "back": '<svg viewBox="0 0 24 24"><path d="M12 5V2L7.5 6 12 10V7a5 5 0 1 1-5 5H5a7 7 0 1 0 7-7z"/><text x="12" y="15.2" font-size="6.2" text-anchor="middle" font-family="Inter,sans-serif" font-weight="700">10</text></svg>',
    "restart": '<svg viewBox="0 0 24 24"><path d="M6 5h2v14H6zM9.5 12l9 6.5V5.5z"/></svg>',
    "replay": '<svg viewBox="0 0 24 24"><path d="M12 5V1.5L7 6l5 4.5V7a5 5 0 1 1-5 5H5a7 7 0 1 0 7-7z"/></svg>',
    "fs": '<svg viewBox="0 0 24 24"><path d="M4 9V4h5v2H6v3zm11-5h5v5h-2V6h-3zM6 15v3h3v2H4v-5zm12 0h2v5h-5v-2h3z"/></svg>',
}

# Play, pause, back 10 s, restart, scrub, speed and full screen for every .player video. Plays once and
# offers replay at the end, so a viewer can watch it again from the start.
PLAYER_JS = """
const ICONS = %s;
function fmt(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + String(s %% 60).padStart(2, '0'); }
document.querySelectorAll('.player').forEach((box) => {
  const v = box.querySelector('video');
  box.insertAdjacentHTML('beforeend',
    '<button class="big" aria-label="Play">' + ICONS.play + '</button>' +
    '<div class="bar"><button class="pp" aria-label="Play or pause">' + ICONS.pause + '</button>' +
    '<button class="back" aria-label="Back 10 seconds">' + ICONS.back + '</button>' +
    '<button class="restart" aria-label="Restart">' + ICONS.restart + '</button>' +
    '<input type="range" min="0" max="1000" value="0" aria-label="Seek">' +
    '<span class="time">0:00 / 0:00</span>' +
    '<button class="speed" aria-label="Playback speed">1×</button>' +
    '<button class="fs" aria-label="Full screen">' + ICONS.fs + '</button></div>');
  const big = box.querySelector('.big'), pp = box.querySelector('.pp'), seek = box.querySelector('input'),
        time = box.querySelector('.time'), speed = box.querySelector('.speed');
  const rates = [1, 2, 0.5];
  let scrubbing = false;
  const atEnd = () => v.ended || (v.duration && v.currentTime >= v.duration - 0.05);
  const play = () => { if (atEnd()) v.currentTime = 0; v.play().catch(() => {}); };
  const toggle = () => (v.paused || atEnd()) ? play() : v.pause();
  function sync() {
    const ended = atEnd() && v.paused, paused = v.paused && !ended;
    box.classList.toggle('paused', paused); box.classList.toggle('ended', ended);
    big.innerHTML = ended ? ICONS.replay : ICONS.play;
    big.setAttribute('aria-label', ended ? 'Replay' : 'Play');
    pp.innerHTML = v.paused ? ICONS.play : ICONS.pause;
  }
  function tick() {
    const d = v.duration || 0;
    if (!scrubbing && d) { seek.value = Math.round(1000 * v.currentTime / d); }
    seek.style.setProperty('--p', (seek.value / 10) + '%%');
    time.textContent = fmt(v.currentTime) + ' / ' + fmt(d);
  }
  v.addEventListener('click', toggle); big.addEventListener('click', play);
  pp.addEventListener('click', toggle);
  box.querySelector('.back').addEventListener('click', () => { v.currentTime = Math.max(0, v.currentTime - 10); });
  box.querySelector('.restart').addEventListener('click', () => { v.currentTime = 0; v.play().catch(() => {}); });
  box.querySelector('.fs').addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen(); else (box.requestFullscreen || box.webkitRequestFullscreen).call(box);
  });
  speed.addEventListener('click', () => {
    const next = rates[(rates.indexOf(v.playbackRate) + 1) %% rates.length];
    v.playbackRate = next; speed.textContent = next + '×';
  });
  seek.addEventListener('input', () => { scrubbing = true; v.currentTime = (seek.value / 1000) * (v.duration || 0); tick(); });
  seek.addEventListener('change', () => { scrubbing = false; });
  box.tabIndex = 0;
  box.addEventListener('keydown', (e) => {
    if (e.key === ' ' || e.key === 'k') { e.preventDefault(); toggle(); }
    if (e.key === 'ArrowLeft') v.currentTime = Math.max(0, v.currentTime - 5);
    if (e.key === 'ArrowRight') v.currentTime = Math.min(v.duration || 0, v.currentTime + 5);
  });
  ['play', 'pause', 'ended', 'loadedmetadata', 'seeked'].forEach((ev) => v.addEventListener(ev, () => { sync(); tick(); }));
  v.addEventListener('timeupdate', tick);
  // Start the small replay only when it scrolls into view
  if (!v.autoplay && 'IntersectionObserver' in window) {
    new IntersectionObserver((es, o) => es.forEach((e) => { if (e.isIntersecting) { v.play().catch(() => {}); o.disconnect(); } }),
                             { threshold: 0.5 }).observe(box);
  }
  sync(); tick();
});
""" % json.dumps(ICONS)


def _hero(deck: str) -> str:
    links = ['<a class="primary" href="#simulator">Try the simulator</a>' if SIMULATOR.exists() else "",
             f'<a href="{REPO_URL}">Code on GitHub</a>',
             f'<a href="{deck}">Pitch deck (PDF)</a>' if deck else "",
             f'<a href="{html.escape(VIDEO_URL)}">Watch the 2-minute video</a>' if VIDEO_URL
             else '<span class="soon">2-minute video: link coming</span>']
    return HERO.replace("{CTA}", '<div class="cta">' + "".join(links) + "</div>")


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
    deck = next((d for d in DECKS if d.exists()), None)
    if deck:
        shutil.copy2(deck, out / "deck.pdf")
    if SIMULATOR.exists():
        (out / "simulator").mkdir(exist_ok=True)
        for f in SIMULATOR.parent.glob("*.*"):  # index.html and data.js
            shutil.copy2(f, out / "simulator" / f.name)
    nav = ('<a class="l" href="#simulator">Simulator</a>' if SIMULATOR.exists() else "") + "".join(
        f'<a class="l" href="#{a}">{html.escape(label)}</a>' for a, label, _ in SECTIONS)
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
<nav class="top"><div class="in"><a class="brand" href="#">VehiLink</a>{nav}<a class="l keep" href="{REPO_URL}">GitHub</a></div></nav>
{_hero("deck.pdf" if deck else "")}
{FILM if MEDIA["simulation.mp4"].exists() else ""}
{SIM_SECTION if SIMULATOR.exists() else ""}
{"".join(sections)}
<footer><div class="wrap">Team T1, Road Safety Hackathon 2027 (CoERS, IIT Madras, with PanIIT): Rishabh, Shaurya, Aaryav.
Simulation with SUMO (Eclipse, EPL-2.0) on OpenStreetMap roads (&copy; OpenStreetMap contributors, ODbL). Charts: Vega-Lite via Altair. Font: Inter (SIL OFL).
Sources and assumptions: <a href="{REPO_URL}/blob/main/docs/SOURCES.md">SOURCES.md</a>, <a href="{REPO_URL}/blob/main/docs/ASSUMPTIONS.md">ASSUMPTIONS.md</a>.
Code, and how to reproduce every number: <a href="{REPO_URL}">GitHub</a>.</div></footer>
<script>
{PLAYER_JS}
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
