"""Altair charts and plain-language labels for the dashboard. Colours follow road-sign meaning:
amber = caution (warned), red = prohibition (limit, violations), blue = information."""

from __future__ import annotations

import altair as alt
import pandas as pd

CAUTION, PROHIBIT, INFORM = "#D99A00", "#C8102E", "#1D4F91"
GREY, LIGHT_BLUE = "#8A939B", "#9DB7DA"

MATCH_LABELS = {
    "tag": "FASTag read at both signs",
    "time": "Matched by arrival time",
    "ambiguous": "Too close to call",
    "none": "Not matched",
    "first": "First sign: nothing to match",
}
EVENT_LABELS = {"detection": "Radar detection", "sign": "Sign lit", "pass": "Vehicle passed", "radio": "Radio message"}
OUTCOME_COLOURS = {"Both warned in time": INFORM, "A driver warned late": CAUTION, "A driver not warned": PROHIBIT}


def _axis(title: str) -> dict:
    return {"title": title, "labelFontSize": 13, "titleFontSize": 13, "titleFontWeight": 600}


def per_sign_bars(per_sign: pd.DataFrame) -> alt.Chart:
    """For each sign: warned drivers, how many were seen again at the next sign, and how many of those
    were at or under the limit there. The last sign has no next sign, so it shows only warned."""
    steps = {"warned": "Warned at this sign", "matched_next": "Seen again at the next sign",
             "slowed": "At or under the limit there"}
    long = (per_sign[["unit", *steps]].melt("unit", var_name="step", value_name="drivers")
            .dropna().assign(step=lambda d: d["step"].map(steps)))
    order = list(steps.values())
    return alt.Chart(long).mark_bar(cornerRadiusEnd=3, height=14).encode(
        y=alt.Y("step:N", sort=order, axis=None),
        x=alt.X("drivers:Q", axis=alt.Axis(**_axis("Drivers"))),
        color=alt.Color("step:N", sort=order, scale=alt.Scale(domain=order, range=[CAUTION, LIGHT_BLUE, INFORM]),
                        legend=alt.Legend(title=None, orient="top", labelFontSize=13)),
        row=alt.Row("unit:N", header=alt.Header(title=None, labelAngle=0, labelAlign="left", labelFontSize=15,
                                                labelFontWeight=700)),
        tooltip=[alt.Tooltip("unit:N", title="Sign"), alt.Tooltip("step:N", title=" "),
                 alt.Tooltip("drivers:Q", title="Drivers")],
    ).properties(height=58).configure_view(stroke=None)


def speeds_over_time(passes: pd.DataFrame, limit_kmh: float) -> alt.LayerChart:
    """Every pass at every sign, with the limit drawn as a red line."""
    points = alt.Chart(passes).mark_circle(size=26, opacity=.7).encode(
        x=alt.X("t:Q", axis=alt.Axis(**_axis("Time into the run (s)"))),
        y=alt.Y("speed_kmh:Q", axis=alt.Axis(**_axis("Speed (km/h)"))),
        color=alt.Color("unit:N", scale=alt.Scale(range=[INFORM, CAUTION, "#4A8C5C", GREY, PROHIBIT]),
                        legend=alt.Legend(title="Sign", orient="top", labelFontSize=13)),
        tooltip=[alt.Tooltip("unit:N", title="Sign"), alt.Tooltip("t:Q", title="Time (s)"),
                 alt.Tooltip("speed_kmh:Q", title="Speed (km/h)", format=".0f")],
    )
    line = pd.DataFrame({"limit": [limit_kmh], "text": [f"Limit {limit_kmh:g} km/h"]})
    limit = alt.Chart(line).mark_rule(color=PROHIBIT, strokeWidth=2, strokeDash=[6, 4]).encode(y="limit:Q")
    label = alt.Chart(line).mark_text(align="left", dx=4, dy=-8, color=PROHIBIT, fontWeight=700, fontSize=13
                                      ).encode(y="limit:Q", text="text:N", x=alt.value(0))
    return (points + limit + label).properties(height=300)


def matching_bars(passes: pd.DataFrame) -> alt.Chart:
    """How each pass was linked to the same vehicle at the sign before."""
    counts = (passes.assign(how=passes["match"].map(MATCH_LABELS).fillna(passes["match"]))
              .groupby(["unit", "how"]).size().rename("passes").reset_index())
    counts = counts.assign(share=counts["passes"] / counts.groupby("unit")["passes"].transform("sum"))
    order = list(MATCH_LABELS.values())
    return alt.Chart(counts).mark_bar().encode(
        y=alt.Y("unit:N", axis=alt.Axis(**_axis("Sign"), labelAngle=0)),
        x=alt.X("share:Q", stack="zero", scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(**_axis("Share of passes"), format="%")),
        color=alt.Color("how:N", sort=order,
                        scale=alt.Scale(domain=order, range=[INFORM, LIGHT_BLUE, CAUTION, PROHIBIT, "#C9CED3"]),
                        legend=alt.Legend(title=None, orient="bottom", columns=3, labelFontSize=13, labelLimit=260)),
        tooltip=[alt.Tooltip("unit:N", title="Sign"), alt.Tooltip("how:N", title="Matched"),
                 alt.Tooltip("passes:Q", title="Passes"), alt.Tooltip("share:Q", title="Share", format=".0%")],
    ).properties(height=300).configure(font="Overpass, sans-serif").configure_view(stroke=None)


def outcome_bar(enc: pd.DataFrame) -> alt.Chart:
    """One stacked bar: how many hidden-vehicle encounters ended in each outcome."""
    counts = enc["outcome"].value_counts().rename_axis("outcome").reset_index(name="encounters")
    order = list(OUTCOME_COLOURS)
    counts = counts.assign(rank=counts["outcome"].map({o: i for i, o in enumerate(order)}))
    return alt.Chart(counts).mark_bar(height=34).encode(
        x=alt.X("encounters:Q", stack="zero", axis=alt.Axis(**_axis("Encounters"))),
        color=alt.Color("outcome:N", sort=order, scale=alt.Scale(domain=order, range=list(OUTCOME_COLOURS.values())),
                        legend=alt.Legend(title=None, orient="top", labelFontSize=13)),
        order=alt.Order("rank:Q"),
        tooltip=[alt.Tooltip("outcome:N", title=" "), alt.Tooltip("encounters:Q", title="Encounters")],
    ).properties(height=70)


def curve_timeline(events: pd.DataFrame) -> alt.Chart:
    """Detections, radio messages and lit signs at each roadside unit over time."""
    rows = events.assign(what=events["kind"].map(EVENT_LABELS).fillna(events["kind"]))
    return alt.Chart(rows).mark_tick(thickness=2, size=22).encode(
        x=alt.X("t:Q", axis=alt.Axis(**_axis("Time into the run (s)"))),
        y=alt.Y("unit:N", axis=alt.Axis(**_axis("Unit"))),
        color=alt.Color("what:N", scale=alt.Scale(range=[INFORM, CAUTION, GREY, PROHIBIT]),
                        legend=alt.Legend(title=None, orient="top", labelFontSize=13)),
        tooltip=[alt.Tooltip("unit:N", title="Unit"), alt.Tooltip("what:N", title=" "),
                 alt.Tooltip("t:Q", title="Time (s)")],
    ).properties(height=220).configure(font="Overpass, sans-serif").configure_view(stroke=None)
