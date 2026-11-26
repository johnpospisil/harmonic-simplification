"""P14 figures: genre shift-share and artist-turnover decompositions (dataviz reference palette)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from hs.eda import INK, MUTED, S1, S2, S3, style  # noqa: E402
from hs.viz.trend_figures import LABELS  # noqa: E402

FIG = Path("docs/models/figures")
CONSECUTIVE = [(1950, 1960), (1960, 1970), (1970, 1980), (1980, 1990), (1990, 2000),
               (2000, 2010), (2010, 2020)]  # fmt: skip
SPLITS = {
    "genre": (["within", "mix", "interaction"],
              ["within genres", "genre mix", "interaction"]),
    "artist": (["stayers", "entry", "exit"],
               ["continuing artists", "new artists (entry)", "departing artists (exit)"]),
}  # fmt: skip


def _get(s: pd.DataFrame, measure: str, split: str, part: str, d0: int, d1: int) -> pd.Series:
    r = s[(s["measure"] == measure) & (s["split"] == split) & (s["part"] == part)
          & (s["d0"] == d0) & (s["d1"] == d1)]  # fmt: skip
    if len(r) != 1 or r["est"].isna().all():
        raise ValueError(f"no decomposition value for {measure} {split} {part} {d0}->{d1}")
    return r.iloc[0]


def _label(d0: int, d1: int) -> str:
    a = "1955–59" if d0 == 1950 else f"{d0}s"
    b = "2020–22" if d1 == 2020 else f"{d1}s"
    return f"{a}\n→ {b}"


def decade_bars(s: pd.DataFrame, split: str, measure: str = "stm_w") -> None:
    parts, names = SPLITS[split]
    cols = [S1, S2, S3]
    x = np.arange(len(CONSECUTIVE))
    w = 0.26
    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.axhline(0, color=MUTED, linewidth=0.8)
    for i, (p, nm, c) in enumerate(zip(parts, names, cols, strict=True)):
        rows = [_get(s, measure, split, p, *pr) for pr in CONSECUTIVE]
        est = np.array([r["est"] for r in rows])
        err = np.array([[r["est"] - r["lo"] for r in rows], [r["hi"] - r["est"] for r in rows]])
        ax.bar(x + (i - 1) * w, est, width=w - 0.03, color=c, label=nm, yerr=err,
               error_kw={"ecolor": MUTED, "elinewidth": 1, "capsize": 2})  # fmt: skip
    tot = [_get(s, measure, split, "total", *pr)["est"] for pr in CONSECUTIVE]
    ax.scatter(x, tot, color=INK, marker="D", s=30, zorder=5, label="total change")
    ax.set_xticks(x, [_label(*pr) for pr in CONSECUTIVE])
    ax.set_ylabel(f"change in {LABELS[measure].lower()}")
    title = {
        "genre": "Where the change comes from: within genres vs genre mix",
        "artist": "Where the change comes from: continuing vs new vs departing artists",
    }
    ax.set_title(f"{title[split]} ({measure}, decade to decade, 95% bootstrap CI)")
    ax.legend(loc="upper right", ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / f"decomp_{split}_{measure}.png")
    plt.close(fig)


def long_run(s: pd.DataFrame, measures: list[str], sds: dict[str, float], d0: int = 1970,
             d1: int = 2020) -> None:  # fmt: skip
    """1970s -> 2020s split for every measure, in standard deviations of the measure.

    Percent-of-total is unstable when parts offset each other (small totals), so SD units are
    used; the diamond marks the total change.
    """
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=True)
    y = np.arange(len(measures))
    for ax, split in zip(axes, ("genre", "artist"), strict=True):
        parts, names = SPLITS[split]
        left_pos = np.zeros(len(measures))
        left_neg = np.zeros(len(measures))
        for p, nm, c in zip(parts, names, [S1, S2, S3], strict=True):
            v = np.array([_get(s, m, split, p, d0, d1)["est"] / sds[m] for m in measures])
            left = np.where(v >= 0, left_pos, left_neg)
            ax.barh(y, v, left=left, color=c, label=nm, height=0.6, edgecolor="white",
                    linewidth=1)  # fmt: skip
            left_pos += np.where(v >= 0, v, 0)
            left_neg += np.where(v < 0, v, 0)
        tot = np.array([_get(s, m, split, "total", d0, d1)["est"] / sds[m] for m in measures])
        ax.scatter(tot, y, color=INK, marker="D", s=28, zorder=5, label="total change")
        ax.axvline(0, color=MUTED, linewidth=0.8)
        ax.set_yticks(y, [LABELS[m] for m in measures])
        ax.invert_yaxis()
        ax.set_xlabel("change, in standard deviations of the measure")
        ax.set_title({"genre": "Genre split", "artist": "Artist-turnover split"}[split])
        ax.legend(loc="lower right", fontsize=7.5)
    fig.suptitle("Long-run change, 1970s → 2020–22: which part it comes from",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "decomp_long_run.png")
    plt.close(fig)


def make_all(s: pd.DataFrame, sds: dict[str, float]) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    from hs.models.trends import MEASURES

    for split in SPLITS:
        decade_bars(s, split)
    long_run(s, MEASURES, sds)
