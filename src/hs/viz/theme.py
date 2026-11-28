"""Publication theme for the final figures (P19).

Palette: the dataviz reference instance (light), validated with the skill's
``validate_palette.js`` (6 categorical slots: all checks pass; slots 3–5 sit below 3:1 contrast
on the surface, so every series that uses them is direct-labelled). Sequential = one blue ramp;
diverging = blue ↔ red with a grey midpoint. Text always uses the ink tokens, never series
colours.

Every figure is saved as PNG (200 dpi) and SVG, plus a tidy CSV of the plotted values for the
interactive versions in the article (P21).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

FIG = Path("report/figures")
DATA = Path("report/data")

# surfaces and inks
SURFACE = "#ffffff"
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e9e8e2", "#c3c2b7"

# categorical, fixed order (never cycled)
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
S1, S2, S3, S4, S5, S6 = SLOTS

# sequential blue (reference ramp 100 → 700, with a near-surface start for "near zero")
BLUE_RAMP = ["#f2f7fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac",
             "#0e3d7e"]  # fmt: skip
SEQUENTIAL = LinearSegmentedColormap.from_list("hs_blue", BLUE_RAMP)
DIVERGING = LinearSegmentedColormap.from_list("hs_div", ["#2a78d6", "#efefef", "#e34948"])

FONTS = ["Inter", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
SOURCE = "Data: Chordonomicon (CC BY-NC 4.0), Billboard Hot 100, McGill Billboard. "


def apply() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK,
        "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.labelsize": 9.5, "xtick.color": INK2, "ytick.color": INK2,
        "xtick.labelsize": 9, "ytick.labelsize": 9, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.7, "axes.spines.top": False, "axes.spines.right": False,
        "axes.spines.left": False, "ytick.left": False, "axes.axisbelow": True,
        "lines.linewidth": 2, "lines.solid_capstyle": "round", "legend.frameon": False,
        "legend.fontsize": 9, "font.family": "sans-serif", "font.sans-serif": FONTS,
        "text.color": INK, "figure.dpi": 110, "savefig.dpi": 200, "svg.fonttype": "none",
    })  # fmt: skip


def need(df: pd.DataFrame, what: str) -> pd.DataFrame:
    """Fail loudly instead of drawing an empty chart."""
    if df.empty or df.select_dtypes("number").isna().all().all():
        raise ValueError(f"no data for {what}")
    return df


def header(fig: plt.Figure, title: str, subtitle: str | None = None) -> None:
    fig.text(0.012, 0.985, title, ha="left", va="top", fontsize=13, fontweight="bold", color=INK)
    if subtitle:
        fig.text(0.012, 0.935, subtitle, ha="left", va="top", fontsize=9.5, color=INK2)


def footer(fig: plt.Figure, note: str = "") -> None:
    fig.text(0.012, 0.012, (note + "  " if note else "") + SOURCE, ha="left", va="bottom",
             fontsize=7.5, color=MUTED)  # fmt: skip


def spread(ys: Sequence[float], gap: float) -> list[float]:
    """Nudge label positions apart, keeping their order."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [float(ys[i]) for i in order]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def end_labels(ax: plt.Axes, items: Sequence[tuple[str, float, float]], gap: float,
               dx: float = 6) -> None:  # fmt: skip
    """Direct labels at line ends: items = (text, x, y); text in ink, never series colour."""
    ys = spread([y for _, _, y in items], gap)
    for (text, x, _), y in zip(items, ys, strict=True):
        ax.annotate(text, (x, y), xytext=(dx, 0), textcoords="offset points", va="center",
                    fontsize=9, color=INK2, annotation_clip=False)  # fmt: skip


def save(fig: plt.Figure, name: str, data: pd.DataFrame | None = None) -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png")
    fig.savefig(FIG / f"{name}.svg")
    plt.close(fig)
    if data is not None:
        DATA.mkdir(parents=True, exist_ok=True)
        need(data, name).to_csv(DATA / f"{name}.csv", index=False)
    return FIG / f"{name}.png"
