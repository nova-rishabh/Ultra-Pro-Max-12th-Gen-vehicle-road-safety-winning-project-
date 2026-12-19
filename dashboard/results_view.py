"""Result pages of the dashboard (FINAL_PLAN S4) in a light, Apple-style look: a large headline that
answers the page's question, a row of number tiles, then interactive charts drawn from results/*.csv.
Imported by dashboard/app.py; loading lives in dashboard/data.py.
"""

from __future__ import annotations

import html
import math
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from dashboard import data
from velink.config import load_config

BLUE, GREEN, ORANGE, RED = "#0071E3", "#34C759", "#FF9500", "#FF3B30"
INK, SECONDARY, TERTIARY, GRID, OFF = "#1D1D1F", "#6E6E73", "#AEAEB2", "#E8E8ED", "#AEAEB2"
FONT = "Inter, -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Helvetica Neue', sans-serif"
SIGN_DOMAIN, SIGN_RANGE = ["Posted limit only", "Radar sign on"], [OFF, BLUE]
CHART_H = 320
HIST_STEP_KMH = 4

CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stCaption { font-family: Inter, -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif; }
.block-container { max-width: 1180px; padding-top: 2.6rem; }
section[data-testid="stSidebar"] { background: #F5F5F7; border-right: 1px solid #E8E8ED; }
div[data-testid="stMarkdownContainer"] p.eyebrow { font-size: .82rem; font-weight: 600; letter-spacing: .02em; color: #0071E3; text-transform: uppercase; margin: 0 0 .5rem; }
div[data-testid="stMarkdownContainer"] p.hero { font-size: 2.7rem; line-height: 1.1; font-weight: 700; letter-spacing: -.025em; color: #1D1D1F; margin: 0 0 .9rem; max-width: 26ch; }
div[data-testid="stMarkdownContainer"] p.lede { font-size: 1.22rem; line-height: 1.45; color: #6E6E73; max-width: 60ch; margin: 0 0 1.2rem; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 16px; margin: 0 0 2.2rem; }
.tile { background: #F5F5F7; border-radius: 20px; padding: 22px 24px 20px; }
.tile .k { font-size: .9rem; color: #6E6E73; font-weight: 500; margin-bottom: .35rem; }
.tile .v { font-size: 2.5rem; font-weight: 700; letter-spacing: -.02em; line-height: 1.05; color: #1D1D1F; }
.tile .v.blue { color: #0071E3; } .tile .v.green { color: #248A3D; } .tile .v.red { color: #D70015; }
.tile .s { font-size: .86rem; color: #86868B; margin-top: .45rem; line-height: 1.35; }
div[data-testid="stMarkdownContainer"] p.section { font-size: 1.55rem; font-weight: 700; letter-spacing: -.015em; color: #1D1D1F; margin: 1.6rem 0 .25rem; }
div[data-testid="stMarkdownContainer"] p.section-sub { color: #6E6E73; font-size: 1rem; margin: 0 0 .8rem; }
.pill { display: inline-block; font-size: .78rem; font-weight: 600; color: #6E6E73; background: #F5F5F7; border-radius: 980px; padding: 5px 12px; margin: 0 6px 1.8rem 0; }
.pill.warn { color: #B25000; background: #FFF4E5; }
.card { background: #F5F5F7; border-radius: 20px; padding: 26px 28px; margin: 0 0 1.4rem; color: #1D1D1F; font-size: 1.05rem; line-height: 1.5; }
.card code { background: #FFFFFF; border-radius: 6px; padding: 2px 6px; }
</style>"""


@alt.theme.register("vehilink_apple", enable=True)
def apple_theme() -> dict[str, Any]:
    return {"config": {
        "font": FONT, "background": "white", "view": {"stroke": None},
        "axis": {"labelColor": SECONDARY, "titleColor": SECONDARY, "labelFontSize": 12, "titleFontSize": 12,
                 "titleFontWeight": 500, "gridColor": GRID, "domainColor": TERTIARY, "tickColor": TERTIARY,
                 "tickSize": 0, "labelPadding": 8, "titlePadding": 10},
        "axisX": {"grid": False}, "axisY": {"domain": False},
        "legend": {"labelColor": INK, "titleColor": SECONDARY, "labelFontSize": 12, "orient": "top",
                   "symbolType": "circle", "title": None},
        "title": {"anchor": "start", "color": INK, "fontSize": 15, "fontWeight": 600, "offset": 12},
        "range": {"category": [BLUE, GREEN, ORANGE, "#AF52DE", RED, "#30B0C7"]},
    }}


# ---------------------------------------------------------------- building blocks

def header(eyebrow: str, headline: str, lede: str, pills: list[tuple[str, bool]]) -> None:
    tags = "".join(f'<span class="pill{" warn" if warn else ""}">{html.escape(t)}</span>' for t, warn in pills)
    st.markdown(f'<p class="eyebrow">{html.escape(eyebrow)}</p><p class="hero">{html.escape(headline)}</p>'
                f'<p class="lede">{html.escape(lede)}</p>{tags}', unsafe_allow_html=True)


def tiles(items: list[tuple[str, str, str, str]]) -> None:
    """(label, value, note, colour class) per tile."""
    cells = "".join(f'<div class="tile"><div class="k">{html.escape(k)}</div><div class="v {c}">{html.escape(v)}</div>'
                    f'<div class="s">{html.escape(s)}</div></div>' for k, v, s, c in items)
    st.markdown(f'<div class="tiles">{cells}</div>', unsafe_allow_html=True)


def section(title: str, sub: str = "") -> None:
    st.markdown(f'<p class="section">{html.escape(title)}</p>'
                + (f'<p class="section-sub">{html.escape(sub)}</p>' if sub else ""), unsafe_allow_html=True)


def card(text_html: str) -> None:
    st.markdown(f'<div class="card">{text_html}</div>', unsafe_allow_html=True)


def labels(df: pd.DataFrame) -> list[tuple[str, bool]]:
    out = [("Simulation", False)]
    if data.is_placeholder(df):
        out.append(("PLACEHOLDER traffic, not measured", True))
    return out


def missing(name: str, command: str) -> bool:
    if data.load_result(name).empty:
        st.info(f"No results/{name}.csv yet. From the repository root, run:")
        st.code(command, language="bash")
        return True
    return False


def pct(x: float) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    if 0 < x < 0.001:
        return "under 0.1%"  # 10 Hz beacons deliver about 0.07%; "0.1%" would round it up
    return f"{x:.1%}" if 0 < x < 0.095 or 0.995 < x < 1 else f"{x:.0%}"  # keep small and near-100% shares from rounding away


def table(name: str, df: pd.DataFrame) -> None:
    with st.expander(f"Data: results/{name}.csv"):
        st.dataframe(df, hide_index=True)


def _strip(df: pd.DataFrame, group: str, value: str, domain: list[str], colours: list[str], fmt: str,
           title: str, scale: alt.Scale | None = None) -> alt.LayerChart:
    """One dot per seed, a tick at the mean, and the mean written large."""
    base = alt.Chart(df)
    y = alt.Y(f"{value}:Q", title=None, scale=scale or alt.Scale(zero=False), axis=alt.Axis(format=fmt))
    colour = alt.Color(f"{group}:N", scale=alt.Scale(domain=domain, range=colours), legend=None)
    x = alt.X(f"{group}:N", sort=domain, title=None, axis=alt.Axis(labelAngle=0, labelFontSize=13, labelLimit=240))
    dots = base.mark_circle(size=90, opacity=0.55).encode(
        x=x, y=y, color=colour, tooltip=[group, alt.Tooltip(f"{value}:Q", format=fmt), "seed"])
    mean = base.mark_tick(thickness=4, size=60).encode(x=x, y=f"mean({value}):Q", color=colour)
    text = base.mark_text(dy=-26, fontSize=22, fontWeight=700).encode(
        x=x, y=f"max({value}):Q", text=alt.Text(f"mean({value}):Q", format=fmt), color=colour)
    return (dots + mean + text).properties(height=CHART_H, title=title)


def _range(series: pd.Series, n: int) -> str:
    return f"{series.min():.0%} to {series.max():.0%} across {n} seeds"


# ---------------------------------------------------------------- pages

def page_crossing() -> None:
    if missing("crossing", "python sim/experiments.py crossing"):
        return
    df, speeds = data.load_result("crossing"), data.load_result("crossing_speeds")
    cfg = load_config()
    central, limit = cfg["crossing"]["compliance"], cfg["rules"]["limit_kmh"]
    has_response = "driver_response" in df
    main = df[(df["sign"] == "never") | (df["driver_response"] == central)] if has_response else df
    main = main.assign(setting=main["sign"].map({"never": SIGN_DOMAIN[0], "always": SIGN_DOMAIN[1]}))
    off, on = main[main["sign"] == "never"], main[main["sign"] == "always"]
    header("Crossing replay", "Fewer drivers cross too fast.",
           (data.crossing_answer(df, central) + " " if has_response else "")
           + "The same traffic on the NH-503 village road, run twice per seed. No car carries any equipment.", labels(df))
    if "mean_kmh" not in df:
        table("crossing", df)
        return
    tiles([("Above the limit, posted limit only", pct(off["share_over"].mean()), _range(off["share_over"], len(off)), ""),
           ("Above the limit, radar sign on", pct(on["share_over"].mean()), _range(on["share_over"], len(on)), "blue"),
           ("Mean crossing speed", f"{on['mean_kmh'].mean():.1f}",
            f"km/h with the sign, against {off['mean_kmh'].mean():.1f}", ""),
           ("Vehicles with a reading", pct(on["valid_share"].mean()), "of all that crossed, by the recheck sensor", "")])
    left, right = st.columns([1.6, 1], gap="large")
    with left:
        if not speeds.empty:
            sp = speeds.assign(setting=speeds["sign"].map({"never": SIGN_DOMAIN[0], "always": SIGN_DOMAIN[1]}),
                               bin=(speeds["speed_kmh"] // HIST_STEP_KMH) * HIST_STEP_KMH)
            binned = sp.groupby(["setting", "bin"]).size().rename("vehicles").reset_index()
            hist = alt.Chart(binned).mark_area(
                interpolate="step-after", opacity=0.22, line={"strokeWidth": 2.5}).encode(
                x=alt.X("bin:Q", title="Speed at the crossing (km/h)"),
                y=alt.Y("vehicles:Q", title="Vehicles", stack=None),
                color=alt.Color("setting:N", scale=alt.Scale(domain=SIGN_DOMAIN, range=SIGN_RANGE)),
                tooltip=["setting", alt.Tooltip("bin:Q", title="from km/h"), "vehicles:Q"])
            rule = alt.Chart(pd.DataFrame({"x": [limit]})).mark_rule(
                color=RED, strokeDash=[5, 4], strokeWidth=1.5).encode(x="x:Q")
            st.altair_chart((hist + rule).properties(height=CHART_H, title=f"Speed at the crossing (limit {limit:.0f} km/h)"),
                            use_container_width=True)
    with right:
        st.altair_chart(_strip(main, "setting", "share_over", SIGN_DOMAIN, SIGN_RANGE, ".0%",
                               "Above the limit, per seed", alt.Scale(domain=[0, 1])), use_container_width=True)
    section("If drivers respond differently", "Driver response is an assumption (NHTSA DOT HS 813 170-A). The sign-on "
            "share at three response levels, beside the truth the sensor cannot see.")
    sens = df[df["sign"] == "always"].groupby("driver_response")[["share_over", "true_share_over"]].mean().reset_index()
    tiles([(f"{r.driver_response:.0%} of warned drivers slow", pct(r.share_over), f"truth {r.true_share_over:.0%}",
            "blue" if r.driver_response == central else "") for r in sens.itertuples()])
    table("crossing", df)


def page_recheck() -> None:
    if missing("recheck", "python sim/experiments.py recheck"):
        return
    df = data.load_result("recheck")
    df = df.assign(sign_on=df["sign_on"].astype(str) == "True")
    df = df.assign(window=df["sign_on"].map({False: "Sign-off windows", True: "Sign-on windows"}))
    on, off = df[df["sign_on"]], df[~df["sign_on"]]
    header("Recheck at the crossing", "A second sensor checks the sign worked.",
           data.recheck_answer(df) + " The sign switches on and off every 10 minutes, as a pilot would run it, and "
           "every vehicle at the crossing counts.", labels(df))
    wrong = on["wrong_matches"].sum() / on["confident"].sum() if on["confident"].sum() else math.nan
    tiles([("Above the limit, sign on", pct(on["share_over"].mean()), "all vehicles in sign-on windows", "blue"),
           ("Above the limit, sign off", pct(off["share_over"].mean()), "all vehicles in sign-off windows", ""),
           ("Mean crossing speed", f"{on['mean_kmh'].mean():.1f}", f"km/h with the sign on, {off['mean_kmh'].mean():.1f} off", ""),
           ("Wrong individual matches", pct(wrong), "of confident matches with the sign on: why matching is secondary", "red")])
    domain, colours = ["Sign-off windows", "Sign-on windows"], [OFF, BLUE]
    left, right = st.columns(2, gap="large")
    with left:
        st.altair_chart(_strip(df, "window", "share_over", domain, colours, ".0%", "Above the limit",
                               alt.Scale(domain=[0, 1])), use_container_width=True)
    with right:
        st.altair_chart(_strip(df, "window", "mean_kmh", domain, colours, ".1f", "Mean crossing speed (km/h)"),
                        use_container_width=True)
    section("Individual matches", "Per run, sign-on windows. Drivers who slow down arrive later than their first "
            "speed predicts, so many matches are ambiguous or wrong.")
    counts = pd.DataFrame({"kind": ["Confident", "Ambiguous", "Unmatched"],
                           "vehicles": [on["confident"].mean(), on["ambiguous"].mean(), on["unmatched"].mean()]})
    bars = alt.Chart(counts).mark_bar(cornerRadiusEnd=6, height=28).encode(
        y=alt.Y("kind:N", sort=None, title=None), x=alt.X("vehicles:Q", title="Vehicles per run"),
        color=alt.Color("kind:N", scale=alt.Scale(domain=["Confident", "Ambiguous", "Unmatched"],
                                                  range=[BLUE, ORANGE, OFF]), legend=None),
        tooltip=["kind", alt.Tooltip("vehicles:Q", format=".0f")])
    st.altair_chart(bars.properties(height=150), use_container_width=True)
    table("recheck", df)


RADIO_MODES = {
    "Short alerts": ["one channel, first come first served", "priorities", "priorities + 3 channels"],
    "With 10 Hz position beacons": ["position beacons 10 Hz, first come first served",
                                    "position beacons 10 Hz + priorities",
                                    "position beacons 10 Hz + priorities + 3 channels"],
}
MODE_LABELS = ["No priorities", "Priorities", "Priorities + 3 channels"]


def page_radio() -> None:
    if missing("radio_load", "python sim/radio_load.py"):
        return
    df, lora = data.load_result("radio_load"), data.load_result("lora_budget")
    most = int(df["vehicles"].max())

    def at_most(mode: str, key: str) -> float:
        return df[(df["vehicles"] == most) & (df["mode"] == mode) & (df["priority"] == "highest")][key].mean()

    header("Radio load", "Short alerts mostly get through. Constant beacons don't.",
           "Angad sir's questions: about 500 vehicles, four priorities, small packets, several channels, and India's "
           "duty-cycle rule. ESP-NOW between retrofit boxes; LoRa between sign units. Broadcast has no "
           "acknowledgement, so the model allows two blind attempts. We count each alert once if a copy finishes alone before expiry.",
           [("Simulation, radio model", False)])
    tiles([(f"Urgent alerts sent cleanly, {most} vehicles", f"{at_most('priorities', 'delivery'):.1%}",
            "with priority queuing, one channel", "blue"),
           ("Mean p95 delay on success", f"{at_most('priorities', 'p95_delay_ms'):.0f} ms", "with priorities, one channel", ""),
           ("With 10 Hz beacons, no priorities", pct(at_most(RADIO_MODES["With 10 Hz position beacons"][0], "delivery")),
            "of Highest-priority alerts get through", "red"),
           ("LoRa alerts per hour", f"{int(lora['alerts_per_hour'].max())}" if not lora.empty else "–",
            "per sign unit at SF7 with a 1% budget", "")])
    if getattr(st, "STATIC", False):  # the static site (dashboard/static_site.py) shows both cases
        cases = list(RADIO_MODES)
    else:
        cases = [st.segmented_control("Traffic on the channel", list(RADIO_MODES), default="Short alerts")
                 or "Short alerts"]
    for case in cases:
        if len(cases) > 1:
            section(case)
        _radio_charts(df, case)
    st.caption("With channels, a vehicle hears only its own channel, so each channel must serve a local group such as "
               "one direction of travel. Model: everyone in range, no hidden vehicles, no capture; alert rates assumed.")
    if not lora.empty:
        section("LoRa between sign units", "A 16-byte alert. Longer range (a higher spreading factor) spends the 1% "
                "airtime budget fast.")
        lb = lora.assign(sf=lora["sf"].astype(str))
        bars = alt.Chart(lb).mark_bar(cornerRadiusTopLeft=8, cornerRadiusTopRight=8, size=46).encode(
            x=alt.X("sf:N", title="Spreading factor", sort=[str(v) for v in sorted(lora["sf"])], axis=alt.Axis(labelAngle=0)),
            y=alt.Y("alerts_per_hour:Q", title="Alerts per hour"),
            color=alt.condition(alt.datum.sf == "7", alt.value(BLUE), alt.value("#D2D2D7")),
            tooltip=["sf", "airtime_ms", "alerts_per_hour"])
        text = alt.Chart(lb).mark_text(dy=-10, color=SECONDARY, fontSize=12).encode(
            x=alt.X("sf:N", sort=[str(v) for v in sorted(lora["sf"])]), y="alerts_per_hour:Q", text="alerts_per_hour:Q")
        st.altair_chart((bars + text).properties(height=260), use_container_width=True)
    table("radio_load", df)


def _radio_charts(df: pd.DataFrame, case: str) -> None:
    sub = df[df["mode"].isin(RADIO_MODES[case]) & (df["priority"] == "highest")]
    sub = sub.assign(setup=sub["mode"].map(dict(zip(RADIO_MODES[case], MODE_LABELS))))
    agg = sub.groupby(["vehicles", "setup"])[["delivery", "p95_delay_ms"]].mean().reset_index()
    colour = alt.Color("setup:N", scale=alt.Scale(domain=MODE_LABELS, range=[OFF, BLUE, GREEN]))

    def line(y: str, title: str, fmt: str, scale: alt.Scale, ticks: list[float] | None = None) -> alt.Chart:
        return alt.Chart(agg).mark_line(point=alt.OverlayMarkDef(size=70, filled=True), strokeWidth=3).encode(
            x=alt.X("vehicles:Q", title="Vehicles in radio range"),
            y=alt.Y(y, title=None, scale=scale,
                    axis=alt.Axis(format=fmt, values=ticks) if ticks else alt.Axis(format=fmt)),
            color=colour, tooltip=["setup", "vehicles", alt.Tooltip(y, format=fmt)]).properties(height=CHART_H, title=title)

    left, right = st.columns(2, gap="large")
    with left:
        st.altair_chart(line("delivery:Q", "Urgent alerts sent cleanly before expiry", ".1%", alt.Scale(domain=[0, 1])),
                        use_container_width=True)
    with right:
        st.altair_chart(line("p95_delay_ms:Q", "Mean p95 delay on success (ms)", ",.0f", alt.Scale(type="log"),
                             [1, 10, 100, 1000, 10000]), use_container_width=True)


def page_bench() -> None:
    runs = data.load_result("VehiLink_Three_Run_Results")
    if not runs.empty:
        sent = int(runs["attempts"].sum())
        received = int(runs["unique_received"].sum())
        duplicates = int(runs["duplicates"].sum())
        header("Bench test", f"{received} of {sent} messages reached the second board.",
               f"The ESP32 DevKit sent alerts to an ESP32-C3 using test sketches. The receiver logged "
               f"{duplicates} duplicates. We did not measure range or test moving vehicles.",
               [("Bench test", False)])
        st.dataframe(runs[["mode", "attempts", "unique_received", "duplicates"]], hide_index=True)
        return
    df = data.load_result("bench")
    header("Bench test", "No bench log loaded." if df.empty else "Two boards, no router.",
           "Two ESP32 boards, no router, no internet: a hazard alert sent and received at least 100 times, with "
           "timings logged. The firmware and the logging script are ready.", [("Bench test", False)])
    if df.empty:
        card("Firmware: <code>firmware/retrofit</code>. Wiring and parts: <code>hardware/README.md</code>. "
             "After a test, the command below turns the two serial logs into <code>results/bench.csv</code>.")
        st.code("python hardware/bench_log.py sender.log receiver.log", language="bash")
        return
    st.dataframe(df, hide_index=True)


def page_bend() -> None:
    if missing("bend", "python sim/experiments.py bend"):
        return
    df = data.load_result("bend")
    header("Blind bend", "Longer radar range, more drivers warned in time.",
           "A separate case on NH-5 at Kharaban: a unit at each end of the bend detects traffic on its own approach "
           "and warns the other side. No in-car receivers.", labels(df))
    if "share_units" not in df:
        table("bend", df)
        return
    agg = df.groupby("radar_range_m")["share_units"].agg(["mean", "min", "max"]).reset_index()
    if "pairs" in df:  # per encounter: the pair is the unit of risk
        pairs = df.groupby("radar_range_m")[["pairs", "pairs_both", "pairs_one"]].sum().reset_index()
        tiles([(f"Radar range {r.radar_range_m:.0f} m", pct(r.pairs_both / r.pairs),
                f"of encounters with both drivers warned in time; one only in {pct(r.pairs_one / r.pairs)}",
                "blue" if i == 0 else "") for i, r in enumerate(pairs.itertuples())])
    else:
        tiles([(f"Radar range {r.radar_range_m:.0f} m", pct(r.mean), "of drivers in an encounter warned in time",
                "blue" if i == 0 else "") for i, r in enumerate(agg.itertuples())])
    band = alt.Chart(agg).mark_area(opacity=0.12, color=BLUE).encode(
        x=alt.X("radar_range_m:Q", title="Radar range (m)", axis=alt.Axis(values=list(agg["radar_range_m"]))),
        y=alt.Y("min:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format=".0%"), title=None), y2="max:Q")
    line = alt.Chart(agg).mark_line(point=alt.OverlayMarkDef(size=90, filled=True), color=BLUE, strokeWidth=3).encode(
        x="radar_range_m:Q", y="mean:Q",
        tooltip=[alt.Tooltip("radar_range_m:Q", title="range m"), alt.Tooltip("mean:Q", format=".0%")])
    st.altair_chart((band + line).properties(height=CHART_H, title="Drivers warned in time"), use_container_width=True)
    st.caption("70 m is users' reported range for the HLK-LD2451, not our measurement; Hi-Link lists up to 100 m, so "
               "150 m needs a different sensor. \"In time\" = sign lit 2.5 s before entry, which may still be too late to stop.")
    table("bend", df)
