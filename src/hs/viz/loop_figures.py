"""P15 figures: loop-based share, loop families, minor-key share vs Schellenberg & von Scheve."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from hs.eda import AXIS, INK, INK2, MUTED, S1, S2, S3, style  # noqa: E402
from hs.viz.trend_figures import SLOTS, _spread  # noqa: E402

FIG = Path("docs/models/figures")
DATA = Path("data/processed/models")


def _need(df: pd.DataFrame, what: str) -> pd.DataFrame:
    if df.empty or df.select_dtypes("number").isna().all().all():
        raise ValueError(f"no data for {what}")
    return df


def _roll(s: pd.Series) -> pd.Series:
    return s.rolling(3, center=True, min_periods=1).mean()


def loops_chart() -> None:
    y = _need(pd.read_parquet(DATA / "loops_yearly.parquet"), "loops_yearly").set_index("year")
    lb = _need(pd.read_parquet(DATA / "loops_loop_based.parquet"), "loop_based")
    fams = ["I–V–vi–IV (axis)", "I–vi–IV–V (doo-wop)", "I–bVII–IV (Mixolydian)",
            "i–bVII–bVI–V (Andalusian)", "two-chord vamp"]  # fmt: skip
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.8))
    for t, lw, col in [(0.4, 1.2, AXIS), (0.6, 1.2, AXIS), (0.75, 1.2, AXIS), (0.5, 2.6, S1)]:
        s = lb[lb["threshold"] == t]
        a1.plot(s["decade"] + 5, s["share"] * 100, color=col, linewidth=lw, marker="o",
                markersize=4 if t == 0.5 else 2)  # fmt: skip
        if t == 0.5:
            a1.fill_between(s["decade"] + 5, s["lo"] * 100, s["hi"] * 100, color=S1, alpha=0.2,
                            linewidth=0)  # fmt: skip
        a1.annotate(f"≥{int(t * 100)}%", (s["decade"].iloc[-1] + 5, s["share"].iloc[-1] * 100),
                    xytext=(5, 0), textcoords="offset points", va="center", fontsize=8,
                    color=INK2)  # fmt: skip
    a1.set_title("Songs built mainly on one 4-chord loop (decade means, 95% CI)")
    a1.set_ylabel("% of songs whose main loop covers ≥ threshold")
    a1.set_xlim(1953, 2033)
    ends = []
    for f, c in zip(fams, SLOTS, strict=False):
        a2.plot(y.index, _roll(y[f]) * 100, color=c, label=f)
        ends.append((f.split(" (")[0] if "vamp" not in f else f, float(_roll(y[f]).iloc[-1] * 100)))
    lo, hi = a2.get_ylim()
    for (name, _), pos in zip(ends, _spread([e[1] for e in ends], (hi - lo) * 0.05), strict=True):
        a2.annotate(name, (2022, pos), xytext=(5, 0), textcoords="offset points", va="center",
                    fontsize=8, color=INK2)  # fmt: skip
    a2.set_xlim(1955, 2036)
    a2.set_title("Main loop by family (% of all songs, 3-year rolling)")
    a2.set_ylabel("% of songs")
    a2.legend(loc="lower left", bbox_to_anchor=(0.0, 0.3), fontsize=7.5)
    fig.tight_layout()
    fig.savefig(FIG / "loops.png")
    plt.close(fig)


def minor_chart() -> None:
    y = _need(pd.read_parquet(DATA / "loops_yearly.parquet"), "loops_yearly").set_index("year")
    svs = _need(pd.read_parquet(DATA / "minor_svs_comparison.parquet"), "svs")
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    ax.plot(y.index, _roll(y["minor"]) * 100, color=S1, label="all songs (estimated key)")
    ax.plot(y.index, _roll(y["minor_hot100"]) * 100, color=S2, label="songs on the Hot 100")
    mids = [int(b.split("–")[0]) + 2 for b in svs["block"]]
    ax.scatter(mids, svs["svs_minor_pct"], color=INK, marker="s", s=46, zorder=5,
               label="Schellenberg & von Scheve (2012), year-end top 40, by ear")  # fmt: skip
    p = svs["ours_top40_minor_pct"] / 100
    half = 196 * (p * (1 - p) / svs["top40_matched"]) ** 0.5  # 95% binomial, in percent
    ax.errorbar(mids, svs["ours_top40_minor_pct"], yerr=half, fmt="o", color=S3,
                ecolor=S3, elinewidth=1.2, capsize=3, markersize=7, zorder=5,
                label="ours, same year-end top-40 songs (matched, 95% CI)")  # fmt: skip
    ax.scatter(mids, svs["ours_top40_minor_pct_corrected"], facecolor="none", edgecolor=S3,
               marker="o", s=60, linewidth=1.5, zorder=5,
               label="ours, corrected for mode-estimation error")  # fmt: skip
    ax.set_xlim(1955, 2023)
    ax.set_ylim(0, 65)
    ax.set_ylabel("% of songs in a minor key")
    ax.set_title("Minor-key share over time, and the comparison with Schellenberg & von Scheve")
    ax.legend(loc="upper left", fontsize=8)
    fig.text(0.01, 0.01, "Lines: 3-year rolling share. Year-end top 40 rebuilt from weekly Hot 100 "
             "chart points; matched songs only.", fontsize=7.5, color=MUTED)  # fmt: skip
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / "minor_key.png")
    plt.close(fig)


def make_all() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    loops_chart()
    minor_chart()
    _ = INK  # palette import kept for consistency
