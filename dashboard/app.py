"""streamlit run dashboard/app.py. Shows results/ and replays finished runs (docs/TRD.md section 8).

For a road authority: whether the radar sign slows traffic at the crossing, and whether the radio links
hold up. One page per result (FINAL_PLAN S4): Crossing replay, Recheck, Radio load, Bench test, Blind
bend; plus the Map and a Blind-bend run replay. Each page opens with its one-sentence answer and a
"simulation" or "bench test" label. Reads sim/out/<run>/ and results/; needs no live SUMO.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import charts, data  # noqa: E402
from velink.config import load_config  # noqa: E402

PLACEHOLDER_BANNER = (
    "PLACEHOLDER traffic. Simulation with traffic values we set, not measured on a road. "
    "Quote these numbers only with that label."
)
PLACEHOLDER_RESULT = "PLACEHOLDER traffic: simulation with unmeasured traffic. Quote only with this label."
ROAD_COLOUR, UNIT_COLOUR = [29, 79, 145], [245, 184, 0]
MAP_ZOOM = {"village": 14.2, "curve": 15.2}
EVENT_KINDS_ON_TIMELINE = ("detection", "radio", "sign", "pass")

# Each experiment as the question it answers (docs/PLAN.md section 7). Unknown files keep their name.
EXPERIMENTS = {
    "mix": ("V2V alone, or roadside units too?",
            "At the blind curve: hidden-vehicle encounters warned as more cars carry V2V radios, with and without roadside units."),
    "measure": ("Does each sign measure its own effect?",
                "The share of warned drivers who slowed, as the signs measure it, against the true share."),
    "fines": ("False fines",
              "How often a speeding record is made for a driver who was not really over the limit at all three signs."),
    "offline": ("Records when radio messages are lost",
                "How many records reach the authority, and how late, as LoRa messages are lost."),
    "rain": ("Heavy rain", "Warnings at the curve when the radar misses more vehicles."),
    "wrongway": ("Wrong-way drivers", "Wrong-way vehicles detected, and false alarms."),
}

STYLE = """<style>
.milestone { display: inline-block; width: 74px; border: 2px solid #1E2328; border-radius: 34px 34px 5px 5px;
  overflow: hidden; text-align: center; font-weight: 800; line-height: 1.15; vertical-align: middle; margin-right: 14px; }
.milestone .nh { display: block; background: #F5B800; padding: 9px 0 3px; font-size: 15px; }
.milestone .place { display: block; background: #FFFFFF; padding: 4px 2px 7px; font-size: 12px; font-weight: 700; }
.road-head { display: flex; align-items: center; gap: 2px; margin: 1.6rem 0 .4rem; }
.road-head .name { font-size: 1.5rem; font-weight: 800; line-height: 1.25; }
div[data-testid="stMarkdownContainer"] p.answer { font-size: 1.5rem; line-height: 1.35; font-weight: 700; max-width: 46rem; margin: .2rem 0 1.2rem; }
</style>"""


# ---------------------------------------------------------------- shared pieces

def hint(what: str, command: str) -> None:
    st.info(f"No {what} yet. From the repository root, run:")
    st.code(command, language="bash")


def placeholder_banner(flag: bool, text: str = PLACEHOLDER_BANNER) -> None:
    if flag:
        st.error(text)


def answer(sentence: str) -> None:
    """The page's one-sentence answer, above everything else."""
    st.markdown(f'<p class="answer">{html.escape(sentence)}</p>', unsafe_allow_html=True)


def _run_label(run_id: str) -> str:
    """A run as people read it, not its folder name."""
    try:
        meta = json.loads((data.RUNS_DIR / run_id / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return run_id
    minutes = meta.get("minutes")
    parts = [f"Seed {meta.get('seed', '?')}", f"{minutes:g} min" if isinstance(minutes, (int, float)) else "? min"]
    if meta.get("vehicles") is not None:
        parts.append(f"{meta['vehicles']} vehicles")
    if "relay" in meta:
        parts.append("offline relay")
    settings = meta.get("settings") or {}
    if settings:
        parts.append(", ".join(f"{k}={v}" for k, v in settings.items()))
    return f"{', '.join(parts)} (run {run_id.rsplit('-', 1)[-1][:4]})"


def pick_run(scenario: str) -> data.Run | None:
    runs = data.list_runs(scenario=scenario)
    if not runs:
        hint(f"{scenario} runs in sim/out/", data.RUN_HINT)
        return None
    run_id = st.sidebar.selectbox("Simulation run", runs, format_func=_run_label, key=f"run-{scenario}")
    run = data.load_run(data.RUNS_DIR / run_id)
    placeholder_banner(run.placeholder)
    return run


def run_caption(run: data.Run) -> None:
    limit = f"limit {run.limit_kmh:g} km/h, " if run.scenario == "village" and run.limit_kmh else ""
    st.caption(f"{run.meta.get('road', 'Simulated road')}: {run.meta.get('minutes')} min of traffic, "
               f"{run.meta.get('vehicles', '?')} vehicles, {limit}{run.meta.get('sumo_version', '')}.")


def latest_run(scenario: str) -> data.Run | None:
    """The newest run with roadside units, or the newest of any kind if there is none."""
    first = None
    for run_id in data.list_runs(scenario=scenario):
        run = data.load_run(data.RUNS_DIR / run_id)
        if "relay" not in run.meta:
            return run
        first = first or run
    return first


def _pct(x: float | None) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:.0%}"


# ---------------------------------------------------------------- overview

def milestone(road: str) -> str:
    """An Indian national-highway milestone (yellow top, white base) for the road's heading."""
    number = re.search(r"NH-?\s?(\d+)", road)
    place = re.search(r"\b(?:of|at|near) ([A-Z][a-z]+)", road)
    if not number:
        return ""
    return (f'<span class="milestone"><span class="nh">NH {html.escape(number.group(1))}</span>'
            f'<span class="place">{html.escape(place.group(1) if place else "")}</span></span>')


def road_map(road: pd.Series, units: pd.DataFrame) -> None:
    """One road on a street map: its shape from OpenStreetMap and the units along it."""
    here = data.placed_units(units, road["scenario"])
    middle_lon, middle_lat = road["path"][len(road["path"]) // 2]
    layers = [pdk.Layer("PathLayer", [{"path": road["path"]}], get_path="path", get_color=ROAD_COLOUR,
                        width_min_pixels=6)]
    if not here.empty:
        layers += [
            pdk.Layer("ScatterplotLayer", here, get_position="[lon, lat]", get_fill_color=UNIT_COLOUR,
                      get_line_color=[30, 35, 40], line_width_min_pixels=2, stroked=True,
                      get_radius=9, radius_min_pixels=8, pickable=True),
            pdk.Layer("TextLayer", here, get_position="[lon, lat]", get_text="unit_id", get_size=15,
                      get_color=[30, 35, 40], get_pixel_offset=[0, -22]),
        ]
    view = pdk.ViewState(latitude=middle_lat, longitude=middle_lon, zoom=MAP_ZOOM[road["scenario"]])
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_style="light",
                             tooltip={"text": "{unit_id}: {position_m} m along the road"}), height=330)


def key_numbers(run: data.Run) -> None:
    if run.scenario == "village" and "relay" not in run.meta:
        per_sign = data.village_per_sign(run)
        first = per_sign.iloc[0] if not per_sign.empty else None
        st.metric("Vehicles in the run", run.meta.get("vehicles", "–"))
        st.metric(f"Warned at the first sign{' (' + first['unit'] + ')' if first is not None else ''}",
                  int(first["warned"]) if first is not None else "–")
        st.metric("Slowed to the limit by the next sign",
                  _pct(first["share_slowed"]) if first is not None else "–")
    elif run.scenario == "curve":
        enc = data.curve_encounters(run)
        counts = enc["outcome"].value_counts() if not enc.empty else pd.Series(dtype=int)
        st.metric("Hidden-vehicle encounters", len(enc))
        st.metric("Both drivers warned in time", int(counts.get(data.OUTCOME_IN_TIME, 0)))
        st.metric("A driver warned late", int(counts.get(data.OUTCOME_LATE, 0)))
        st.metric("A driver not warned", int(counts.get(data.OUTCOME_MISSED, 0)))


def page_overview() -> None:
    st.title("Where drivers speed, and whether the warnings work")
    runs = [run for run in (latest_run(s) for s in ("village", "curve")) if run is not None]
    units = data.units_table(runs)
    if units.empty:
        hint("runs in sim/out/", data.RUN_HINT)
        return
    placeholder_banner(any(r.placeholder for r in runs))
    st.caption("Sign and recheck units placed on two real roads in a traffic simulation. Nothing is installed yet.")
    roads = data.road_paths(runs)
    by_scenario = {r.scenario: r for r in runs}
    if roads.empty:
        st.caption("These runs used a road with no map position, so units are shown by distance along the road.")
        st.scatter_chart(units, x="position_m", y="scenario", color="role")
    for _, road in roads.iterrows():
        st.markdown(f'<div class="road-head">{milestone(road["road"])}<span class="name">{html.escape(road["road"])}'
                    f'</span></div>', unsafe_allow_html=True)
        left, right = st.columns([3, 2], gap="large")
        with left:
            road_map(road, units)
        with right:
            run = by_scenario.get(road["scenario"])
            if run is not None:
                key_numbers(run)
    st.caption("Road shapes © OpenStreetMap contributors, ODbL. Unit positions are our design.")
    with st.expander("Unit positions"):
        st.dataframe(units.rename(columns={"scenario": "Road", "unit_id": "Unit", "role": "Role",
                                           "position_m": "Metres along the road"}), hide_index=True)


# ---------------------------------------------------------------- village crossing

def page_village() -> None:
    st.title("Village crossing: did warned drivers slow down?")
    run = pick_run("village")
    if run is None:
        return
    run_caption(run)
    if "relay" in run.meta:
        page_relay(run)
        return
    per_sign = data.village_per_sign(run)
    if per_sign.empty:
        st.warning("This run has no vehicle passes. Run a longer simulation.")
        return
    measured = per_sign[per_sign["matched_next"].fillna(0) > 0]
    if measured.empty:
        answer("No warned driver was seen again at the next sign in this run, so there is nothing to measure yet.")
    else:
        row = measured.iloc[0]
        nxt = per_sign["unit"].iloc[per_sign.index.get_loc(row.name) + 1]
        answer(f"At {row['unit']}, {int(row['slowed'])} of the {int(row['matched_next'])} warned drivers seen again "
               f"at {nxt} were at or under {run.limit_kmh:g} km/h ({_pct(row['share_slowed'])}).")

    st.subheader("Sign by sign", anchor=False)
    st.altair_chart(charts.per_sign_bars(per_sign), use_container_width=True)
    st.caption("A warned driver not seen again at the next sign is counted as not seen, never guessed. "
               "The last sign has no next sign.")

    passes = run.of_kind("pass")
    st.subheader("Every vehicle's speed at each sign", anchor=False)
    st.altair_chart(charts.speeds_over_time(passes, run.limit_kmh), use_container_width=True)

    st.subheader("How a vehicle is recognised at the next sign", anchor=False)
    st.altair_chart(charts.matching_bars(passes), use_container_width=True, theme=None)
    with st.expander("Numbers behind the charts"):
        st.dataframe(per_sign.rename(columns={
            "unit": "Sign", "passes": "Vehicles passed", "warned": "Warned", "matched_next": "Seen at next sign",
            "unmatched_next": "Not seen at next sign", "slowed": "At or under the limit there",
            "share_slowed": "Share slowed"}), hide_index=True,
            column_config={"Share slowed": st.column_config.NumberColumn(format="percent")})


def page_relay(run: data.Run) -> None:
    st.subheader("Offline relay: reports carried car to car", anchor=False)
    stats = run.meta["relay"]
    for col, (label, key) in zip(st.columns(5), [
        ("Copies delivered", "relay_delivery"), ("Duplicates ignored", "duplicate_copies"),
        ("Reviews opened", "unique_reviews"), ("Still on the road", "in_transit"),
        ("Never delivered", "undelivered"),
    ]):
        col.metric(label, stats[key])
    st.caption(f'{stats["relay_copy"]} copies passed between cars. {stats["relay_cooldown"]} repeat runs of warnings '
               'fell inside a cooldown. All IDs are synthetic. No penalties are issued.')
    incidents = run.of_kind("relay_incident")
    if incidents.empty:
        st.info("No car had three warnings in a row in this run, so there is nothing to trace.")
        return
    key = st.selectbox("Follow one incident", incidents["record_id"].tolist())
    trace = run.events[run.events["record_id"] == key]
    rows = []
    for e in trace.to_dict("records"):
        if e["kind"] == "relay_incident":
            action, actor = "Incident recorded", e["vid"]
        elif e["kind"] == "relay_copy":
            action, actor = "Copy passed", f'{e["src"]} to {e["dst"]}'
        else:
            action, actor = ("Duplicate ignored" if e["duplicate"] else "Review opened"), e["vid"]
        rows.append({"Time (s)": e["t"], "Vehicle": actor, "What happened": action})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    with st.expander("Every warning and cooldown"):
        st.dataframe(run.events[run.events["kind"].isin(["relay_warning", "relay_cooldown"])]
                     .dropna(axis=1, how="all"), hide_index=True)


# ---------------------------------------------------------------- blind curve

def page_curve() -> None:
    st.title("Blind curve: were drivers warned in time?")
    run = pick_run("curve")
    if run is None:
        return
    run_caption(run)
    enc = data.curve_encounters(run)
    if enc.empty:
        answer("No two vehicles were hidden from each other on the bend in this run.")
    else:
        counts = enc["outcome"].value_counts()
        in_time = int(counts.get(data.OUTCOME_IN_TIME, 0))
        answer(f"In {in_time} of {len(enc)} hidden-vehicle encounters, both drivers were warned in time "
               f"({in_time / len(enc):.0%}).")
        for col, (label, outcome) in zip(st.columns(3), [("Both warned in time", data.OUTCOME_IN_TIME),
                                                         ("A driver warned late", data.OUTCOME_LATE),
                                                         ("A driver not warned", data.OUTCOME_MISSED)]):
            col.metric(label, int(counts.get(outcome, 0)))
        st.altair_chart(charts.outcome_bar(enc), use_container_width=True)
        st.caption("Each encounter counts the worse of its two drivers. Late means the warning came after the "
                   "point where the driver needed it.")
    parts = [p for p in (run.of_kind(k) for k in EVENT_KINDS_ON_TIMELINE) if not p.empty]
    timeline = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if not timeline.empty:
        st.subheader("What the roadside units did", anchor=False)
        st.altair_chart(charts.curve_timeline(timeline), use_container_width=True, theme=None)
    if not enc.empty:
        with st.expander("Every encounter"):
            st.dataframe(enc[["vid_a", "vid_b", "t_overlap_start", "t_overlap_end", "outcome"]].rename(columns={
                "vid_a": "Vehicle A", "vid_b": "Vehicle B", "t_overlap_start": "Hidden from (s)",
                "t_overlap_end": "Hidden until (s)", "outcome": "Outcome"}), hide_index=True)
    signs = run.of_kind("sign")
    if not signs.empty:
        with st.expander("Every sign message"):
            st.dataframe(signs.dropna(axis=1, how="all"), hide_index=True)


# ---------------------------------------------------------------- records

def page_records() -> None:
    st.title("Records sent to the road authority")
    run = pick_run("village")
    if run is None:
        return
    run_caption(run)
    if run.inbox.empty:
        answer("No speeding or wrong-way record reached the authority in this run.")
    else:
        kinds = run.inbox["kind"].value_counts()
        answer(f"{len(run.inbox)} records reached the authority: {kinds.get('violation', 0)} for speeding at three "
               f"signs in a row, {kinds.get('wrong_way', 0)} for driving the wrong way.")
        table = run.inbox.assign(kind=run.inbox["kind"].map({"violation": "Speeding", "wrong_way": "Wrong way"})
                                 .fillna(run.inbox["kind"]))
        st.dataframe(table.rename(columns={
            "kind": "Record", "record_id": "Record ID", "t_received": "Received at (s)", "units": "Signs",
            "speeds": "Speeds (km/h)", "times": "Times (s)", "tag_hash": "FASTag (hashed)", "t_created": "Made at (s)"}),
            hide_index=True)
    st.caption("Only hashed FASTag IDs leave the roadside. Tags of drivers who did nothing wrong are deleted.")
    if "relay" in run.meta:
        st.caption("One review per incident. Open Village crossing to follow each copy.")
        return
    radio = run.of_kind("radio")
    if not radio.empty:
        lost = int(radio["delivered_t"].isna().sum()) if "delivered_t" in radio else 0
        st.metric("Radio messages between units", len(radio), delta=f"{lost} lost", delta_color="inverse")
    for kind, title in (("violation", "Speeding events at the units"), ("wrong_way", "Wrong-way events at the units")):
        rows = run.of_kind(kind)
        with st.expander(f"{title} ({len(rows)})"):
            if rows.empty:
                st.write("None in this run.")
            else:
                st.dataframe(rows.dropna(axis=1, how="all"), hide_index=True)


# ---------------------------------------------------------------- experiments

def page_results() -> None:
    st.title("Experiments: what works, and where it fails")
    names = data.list_results()
    if not names:
        hint("results in results/", data.RESULTS_HINT)
        return
    order = list(EXPERIMENTS)
    for name in sorted(names, key=lambda n: (order.index(n) if n in order else len(order), n)):
        df = data.load_result(name)
        title, question = EXPERIMENTS.get(name, (name, ""))
        st.subheader(title, anchor=False)
        if question:
            st.caption(question)
        placeholder_banner(data.is_placeholder(df), PLACEHOLDER_RESULT)
        chart = data.RESULTS_DIR / f"{name}.png"
        if chart.exists():
            st.image(str(chart), width=760)
        with st.expander(f"Table: results/{name}.csv"):
            st.dataframe(df, hide_index=True)
        st.divider()


# ---------------------------------------------------------------- one page per result (FINAL_PLAN S4)

SIMULATION = "Simulation result"


def result_page(name: str, title: str, label: str, command: str, sentence: Any = None,
                charts: tuple[str, ...] = ()) -> None:
    st.title(title)
    df = data.load_result(name)
    if df.empty:
        hint(f"results/{name}.csv", command)
        return
    if sentence is not None:
        answer(sentence(df))
    st.caption(label)
    placeholder_banner(data.is_placeholder(df), PLACEHOLDER_RESULT)
    for chart in charts or (name,):
        path = data.RESULTS_DIR / f"{chart}.png"
        if path.exists():
            st.image(str(path), width=900)
    with st.expander(f"Table: results/{name}.csv"):
        st.dataframe(df, hide_index=True)


def page_crossing() -> None:
    central = load_config()["crossing"]["compliance"]
    result_page("crossing", "Crossing replay: the same traffic, sign off then on",
                f"{SIMULATION}. NH-503 village road, zero in-car receivers. Driver response is an assumption.",
                "python sim/experiments.py crossing", lambda df: data.crossing_answer(df, central))


def page_recheck() -> None:
    result_page("recheck", "Recheck at the crossing: sign-on against sign-off windows",
                f"{SIMULATION}. All vehicles; individual matches only where confident.",
                "python sim/experiments.py recheck", data.recheck_answer)


def page_radio() -> None:
    result_page("radio_load", "Radio load: 50 to 500 vehicles, priorities and duty cycle",
                f"{SIMULATION}. Shared-channel model of ESP-NOW; LoRa airtime from the Semtech formula.",
                "python sim/radio_load.py", data.radio_answer)


def page_bench() -> None:
    st.title("Bench test: two ESP32 boards, no router")
    df = data.load_result("bench")
    if df.empty:
        answer("Not run: the firmware compiles, but no boards were built.")
        st.caption("Bench test")
        hint("bench results (needs two boards, see hardware/README.md)",
             "python hardware/bench_log.py sender.log receiver.log")
        return
    st.caption("Bench test")
    st.dataframe(df, hide_index=True)


def page_bend() -> None:
    result_page("bend", "Blind bend: drivers warned in time against radar range",
                f"{SIMULATION}. NH-5 at Kharaban, a separate case from the crossing.",
                "python sim/experiments.py bend")


PAGES = {
    "Crossing replay": page_crossing,
    "Recheck": page_recheck,
    "Radio load": page_radio,
    "Bench test": page_bench,
    "Blind bend": page_bend,
    "Blind bend run": page_curve,
    "Map": page_overview,
}


def main() -> None:
    st.set_page_config(page_title="VehiLink dashboard", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.sidebar.markdown("## VehiLink")
    st.sidebar.caption("Radar sign, recheck and retrofit alerts, from the simulation.")
    names = list(PAGES)
    asked = st.query_params.get("page")  # deep link, e.g. ?page=Recheck, for recordings
    start = names.index(asked) if asked in names else 0
    PAGES[st.sidebar.radio("Show", names, index=start)]()


main()
