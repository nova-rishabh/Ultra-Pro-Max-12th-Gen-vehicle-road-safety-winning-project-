"""streamlit run dashboard/app.py. Replays finished runs and shows results/ (docs/TRD.md section 8). Task T24.

Pages: Map, Village (Flow 2), Curve (Flow 1), Records, Results. Reads sim/out/<run>/ and results/;
needs no live SUMO. Loading lives in dashboard/data.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import data  # noqa: E402

PLACEHOLDER_BANNER = (
    "PLACEHOLDER: made with placeholder traffic, not yet counts and speeds from our road video. "
    "Do not quote these numbers in the README, deck or video."
)
ROAD_COLOUR, UNIT_COLOUR = [60, 110, 190], [225, 120, 20]
MAP_ZOOM = {"village": 14.2, "curve": 15.2}
EVENT_KINDS_ON_TIMELINE = ("detection", "sign", "pass")


def hint(what: str, command: str) -> None:
    st.info(f"No {what} yet. From the repository root, run:")
    st.code(command, language="bash")


def placeholder_banner(flag: bool) -> None:
    if flag:
        st.error(PLACEHOLDER_BANNER)


def pick_run(scenario: str) -> data.Run | None:
    runs = data.list_runs(scenario=scenario)
    if not runs:
        hint(f"{scenario} runs in sim/out/", data.RUN_HINT)
        return None
    run_id = st.sidebar.selectbox(f"{scenario.capitalize()} run", runs, key=f"run-{scenario}")
    run = data.load_run(data.RUNS_DIR / run_id)
    placeholder_banner(run.placeholder)
    limit = f"limit {run.limit_kmh} km/h, " if scenario == "village" else ""  # the curve flow has no limit
    st.caption(f"Run {run.run_id}: seed {run.meta.get('seed')}, {run.meta.get('minutes')} min, "
               f"{run.meta.get('vehicles', '?')} vehicles, {limit}"
               f"{run.meta.get('sumo_version', '')}. Changed settings: {run.meta.get('settings') or 'none'}.")
    return run


def road_map(road: pd.Series, units: pd.DataFrame) -> None:
    """One road on a street map: its shape from OpenStreetMap and the units along it."""
    st.subheader(f"{road['scenario'].capitalize()}: {road['road']}")
    here = data.placed_units(units, road["scenario"])
    middle_lon, middle_lat = road["path"][len(road["path"]) // 2]
    layers = [
        pdk.Layer("PathLayer", [{"path": road["path"]}], get_path="path", get_color=ROAD_COLOUR,
                  width_min_pixels=5),
    ]
    if not here.empty:
        layers += [
            pdk.Layer("ScatterplotLayer", here, get_position="[lon, lat]", get_fill_color=UNIT_COLOUR,
                      get_radius=9, radius_min_pixels=7, pickable=True),
            pdk.Layer("TextLayer", here, get_position="[lon, lat]", get_text="unit_id", get_size=16,
                      get_pixel_offset=[0, -20]),
        ]
    view = pdk.ViewState(latitude=middle_lat, longitude=middle_lon, zoom=MAP_ZOOM[road["scenario"]])
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_style="light",
                             tooltip={"text": "{unit_id}: {position_m} m along the road"}))


def latest_run(scenario: str) -> data.Run | None:
    """The newest run with roadside units, or the newest of any kind if there is none."""
    first = None
    for run_id in data.list_runs(scenario=scenario):
        run = data.load_run(data.RUNS_DIR / run_id)
        if "relay" not in run.meta:
            return run
        first = first or run
    return first


def page_map() -> None:
    st.header("Units on both roads")
    runs = [run for run in (latest_run(s) for s in ("village", "curve")) if run is not None]
    units = data.units_table(runs)
    if units.empty:
        hint("runs in sim/out/", data.RUN_HINT)
        return
    placeholder_banner(any(r.placeholder for r in runs))
    roads = data.road_paths(runs)
    if roads.empty:
        st.caption("Position along each road in metres. These runs used a road with no map position.")
        st.scatter_chart(units, x="position_m", y="scenario", color="role")
    else:
        for _, road in roads.iterrows():
            road_map(road, units)
        st.caption("Road shapes © OpenStreetMap contributors, ODbL. Unit positions are our design; nothing is installed.")
    st.dataframe(units, hide_index=True)
    for r in runs:
        if r.meta.get("blind_zone"):
            start, end = r.meta["blind_zone"]
            st.write(f"Curve blind zone: {start} m to {end} m along the road (our estimate).")


def page_village() -> None:
    run = pick_run("village")
    if run is None:
        return
    if "relay" in run.meta:
        page_relay(run)
        return
    st.header("Village stretch (Flow 2): who slowed after each sign")
    per_sign = data.village_per_sign(run)
    if per_sign.empty:
        st.warning("This run has no passes.")
        return
    st.dataframe(per_sign, hide_index=True)
    st.caption("share_slowed = warned vehicles matched at the next unit whose speed there was at or under "
               "the limit, divided by those matched. Unmatched vehicles are counted, not guessed.")
    # Side by side, not stacked: slowed is part of matched_next, which is part of warned.
    st.bar_chart(per_sign.set_index("unit")[["warned", "matched_next", "slowed"]], stack=False)
    passes = run.of_kind("pass")
    st.subheader("Every pass")
    st.scatter_chart(passes, x="t", y="speed_kmh", color="unit")
    st.subheader("How each pass was matched to the unit before")
    st.bar_chart(passes.groupby(["unit", "match"]).size().unstack(fill_value=0))


def page_relay(run: data.Run) -> None:
    st.header("Offline vehicle relay")
    stats = run.meta["relay"]
    for col, (label, key) in zip(st.columns(5), [
        ("Copies delivered", "relay_delivery"), ("Duplicate copies", "duplicate_copies"),
        ("Unique reviews", "unique_reviews"), ("Still on the road", "in_transit"),
        ("Never delivered", "undelivered"),
    ]):
        col.metric(label, stats[key])
    st.caption(f'{stats["relay_copy"]} local copies. {stats["relay_cooldown"]} repeat sequences '
               'suppressed during cooldown. All IDs are synthetic. No penalties are issued.')
    incidents = run.of_kind("relay_incident")
    if incidents.empty:
        st.info("No vehicle completed a qualifying warning sequence in this run.")
        return
    key = st.selectbox("Trace one incident", incidents["record_id"].tolist())
    trace = run.events[run.events["record_id"] == key]
    rows = []
    for e in trace.to_dict("records"):
        if e["kind"] == "relay_incident":
            action, actor = "Incident stored", e["vid"]
        elif e["kind"] == "relay_copy":
            action, actor = "Local copy", f'{e["src"]} to {e["dst"]}'
        else:
            action, actor = ("Duplicate ignored" if e["duplicate"] else "Review opened"), e["vid"]
        rows.append({"Time (s)": e["t"], "Vehicle": actor, "Action": action})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.subheader("Warnings and cooldowns")
    st.dataframe(run.events[run.events["kind"].isin(["relay_warning", "relay_cooldown"])]
                 .dropna(axis=1, how="all"), hide_index=True)


def page_curve() -> None:
    st.header("Blind curve (Flow 1): oncoming vehicles warned")
    run = pick_run("curve")
    if run is None:
        return
    enc = data.curve_encounters(run)
    if enc.empty:
        st.warning("No hidden-vehicle encounters in this run.")
    else:
        col1, col2 = st.columns(2)
        col1.metric("Encounters", len(enc))
        col2.metric("Both drivers warned in time", int(enc["both_warned"].sum()))
        st.dataframe(enc, hide_index=True)
    parts = [p for p in (run.of_kind(k) for k in EVENT_KINDS_ON_TIMELINE) if not p.empty]
    timeline = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if not timeline.empty:
        st.subheader("Timeline: detections, signs lit and passes")
        st.scatter_chart(timeline, x="t", y="unit", color="kind")
    signs = run.of_kind("sign")
    if not signs.empty:
        st.subheader("Sign states")
        st.dataframe(signs, hide_index=True)


def page_records() -> None:
    st.header("Records sent to the authority (hashed IDs only)")
    run = pick_run("village")
    if run is None:
        return
    if run.inbox.empty:
        st.info("No violation or wrong-way records reached the gateway in this run.")
    else:
        st.dataframe(run.inbox, hide_index=True)
    if "relay" in run.meta:
        st.caption("One mock review per incident. Open Village to trace each copy.")
        return
    radio = run.of_kind("radio")
    if not radio.empty:
        lost = int(radio["delivered_t"].isna().sum()) if "delivered_t" in radio else 0
        st.caption(f"Radio messages: {len(radio)} sent, {lost} lost.")
    for kind in ("violation", "wrong_way"):
        rows = run.of_kind(kind)
        st.subheader(kind.replace("_", "-").capitalize() + " events at the units")
        if rows.empty:
            st.write("None.")
        else:
            st.dataframe(rows, hide_index=True)


def page_results() -> None:
    st.header("Experiments (docs/PLAN.md section 7)")
    names = data.list_results()
    if not names:
        hint("results in results/", data.RESULTS_HINT)
        return
    for name in names:
        df = data.load_result(name)
        st.subheader(name)
        placeholder_banner(data.is_placeholder(df))
        chart = data.RESULTS_DIR / f"{name}.png"
        if chart.exists():
            st.image(str(chart))
        st.dataframe(df, hide_index=True)


PAGES = {
    "Map": page_map,
    "Village": page_village,
    "Curve": page_curve,
    "Records": page_records,
    "Results": page_results,
}


def main() -> None:
    st.set_page_config(page_title="VE Link dashboard", layout="wide")
    st.sidebar.title("VE Link")
    PAGES[st.sidebar.radio("Page", list(PAGES))]()


main()
