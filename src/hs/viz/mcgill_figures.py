"""P16 figures: McGill vs tab trends (1958–1991) and per-song Bland–Altman plots."""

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
DATA = Path("data/processed/models")
SOURCES = [("McGill (expert key)", INK, "-"), ("McGill (estimated key)", S3, "--"),
           ("tabs: all songs", S1, "-"), ("tabs: Hot 100 songs", S2, "-")]  # fmt: skip


def _need(df: pd.DataFrame, what: str) -> pd.DataFrame:
    if df.empty or df.select_dtypes("number").isna().all().all():
        raise ValueError(f"no data for {what}")
    return df


def trends_chart(measures: list[str]) -> None:
    p = _need(pd.read_parquet(DATA / "mcgill_trend_pred.parquet"), "mcgill trends")
    ncol = 4
    fig, axes = plt.subplots(int(np.ceil(len(measures) / ncol)), ncol, figsize=(14, 6.8),
                             sharex=True)  # fmt: skip
    for ax, m in zip(axes.flat, measures, strict=False):
        for src, col, ls in SOURCES:
            s = _need(p[(p["measure"] == m) & (p["source"] == src)], f"{m} {src}")
            ax.fill_between(s["year"], s["lo"], s["hi"], color=col, alpha=0.12, linewidth=0)
            ax.plot(s["year"], s["est"], color=col, linestyle=ls, label=src)
        ax.set_title(LABELS[m], fontsize=9)
    for ax in axes.flat[len(measures) :]:
        ax.set_visible(False)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    axes.flat[-1].legend(handles, labels, loc="center", fontsize=9)
    axes.flat[-1].set_visible(True)
    axes.flat[-1].axis("off")
    fig.suptitle("Expert annotations (McGill Billboard) vs user tabs, 1958–1991: "
                 "population-average spline, 95% CI", x=0.01, ha="left", fontweight="bold",
                 fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "mcgill_trends.png")
    plt.close(fig)


def bland_altman(measures: list[str], version: str = "est_key") -> None:
    m = _need(pd.read_parquet(DATA / "mcgill_matched.parquet"), "matched")
    m = m[m["version"] == version]
    ag = pd.read_parquet(DATA / "mcgill_agreement.parquet")
    ag = ag[ag["version"] == version].set_index("measure")
    ncol = 4
    fig, axes = plt.subplots(int(np.ceil(len(measures) / ncol)), ncol, figsize=(14, 6.8))
    for ax, meas in zip(axes.flat, measures, strict=False):
        a, b = m[f"{meas}_tab"], m[f"{meas}_mc"]
        ok = a.notna() & b.notna()
        if not ok.any():
            raise ValueError(f"no matched values for {meas}")
        mean, diff = (a[ok] + b[ok]) / 2, a[ok] - b[ok]
        ax.scatter(mean, diff, s=9, color=S1, alpha=0.45, linewidths=0)
        r = ag.loc[meas]
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.axhline(r["mean_diff"], color=INK, linewidth=1.6)
        for v in (r["loa_lo"], r["loa_hi"]):
            ax.axhline(v, color=INK, linewidth=1, linestyle=":")
        ax.set_title(f"{LABELS[meas]}\nr = {r['pearson']:.2f}, mean diff {r['mean_diff']:+.3f}",
                     fontsize=8.5)  # fmt: skip
        ax.set_xlabel("mean of tab and McGill", fontsize=8)
        ax.set_ylabel("tab − McGill", fontsize=8)
    for ax in axes.flat[len(measures) :]:
        ax.set_visible(False)
    fig.suptitle(f"Per-song agreement, {int(m['mcgill_id'].nunique())} matched songs "
                 f"(McGill in our estimated key): solid = mean difference, dotted = 95% limits",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "mcgill_bland_altman.png")
    plt.close(fig)


def make_all() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    from hs.models.mcgill_validation import MEASURES

    trends_chart(MEASURES)
    bland_altman(MEASURES)
