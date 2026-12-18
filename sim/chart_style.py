"""One light look for every chart in results/ (and the replay video): Apple-style system colours,
large left-aligned titles, no boxes, faint grids, labels on the data instead of legends.

    from sim.chart_style import COLOURS, figure, finish, tidy, end_label
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

# Apple system colours (light mode) and greys
COLOURS = {
    "blue": "#0071E3", "green": "#34C759", "orange": "#FF9500", "red": "#FF3B30",
    "purple": "#AF52DE", "teal": "#30B0C7", "indigo": "#5856D6",
    "ink": "#1D1D1F", "secondary": "#6E6E73", "tertiary": "#AEAEB2", "grid": "#E8E8ED",
    "fill": "#F5F5F7", "off": "#AEAEB2",
}
FONT = ["Noto Sans", "Helvetica", "Arial", "DejaVu Sans"]  # SF Pro is not free to ship; Noto Sans is close
DPI = 200


def _mpl() -> Any:
    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": FONT, "font.size": 10,
        "text.color": COLOURS["ink"], "axes.labelcolor": COLOURS["secondary"],
        "axes.edgecolor": COLOURS["grid"], "axes.labelsize": 9.5, "axes.titlesize": 11,
        "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 10,
        "xtick.color": COLOURS["secondary"], "ytick.color": COLOURS["secondary"],
        "xtick.labelsize": 9, "ytick.labelsize": 9, "xtick.major.size": 0, "ytick.major.size": 0,
        "xtick.major.pad": 6, "ytick.major.pad": 6,
        "axes.grid": True, "grid.color": COLOURS["grid"], "grid.linewidth": 0.8, "axes.axisbelow": True,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "legend.frameon": False, "legend.fontsize": 9, "lines.linewidth": 2.2, "lines.markersize": 5,
    })
    return plt


def figure(cols: int = 1, width: float = 11.0, height: float = 5.6, ratios: list[float] | None = None) -> tuple[Any, Any]:
    plt = _mpl()
    fig, axes = plt.subplots(1, cols, figsize=(width, height),
                             gridspec_kw={"width_ratios": ratios} if ratios else None)
    for ax in (axes if cols > 1 else [axes]):
        tidy(ax)
    return fig, axes


def tidy(ax: Any) -> None:
    """No box, no vertical grid; a faint baseline only."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(COLOURS["tertiary"])
    ax.grid(axis="x", visible=False)


def end_label(ax: Any, x: float, y: float, text: str, colour: str, dy: float = 0.0, size: float = 9.0) -> None:
    """A label at the end of a line, in the line's colour, instead of a legend."""
    ax.annotate(text, (x, y), xytext=(8, dy), textcoords="offset points", va="center", fontsize=size,
                color=colour, fontweight="bold", annotation_clip=False)


def finish(fig: Any, path: Path, title: str, subtitle: str, note: str, top: float = 0.78,
           right: float = 0.95, wspace: float = 0.3) -> None:
    """Big title and grey subtitle on the left, small grey note at the bottom, then save."""
    fig.text(0.04, 0.955, title, fontsize=17, fontweight="bold", color=COLOURS["ink"], va="top")
    fig.text(0.04, 0.885, subtitle, fontsize=10.5, color=COLOURS["secondary"], va="top")
    width_chars = int(fig.get_figwidth() * 17)  # about 17 characters per inch at 7.5 pt
    fig.text(0.04, 0.02, textwrap.fill(note, width_chars), fontsize=7.5, color=COLOURS["secondary"], va="bottom")
    fig.subplots_adjust(left=0.07, right=right, top=top, bottom=0.17, wspace=wspace)
    fig.savefig(path, dpi=DPI)
    import matplotlib.pyplot as plt  # noqa: PLC0415
    plt.close(fig)
