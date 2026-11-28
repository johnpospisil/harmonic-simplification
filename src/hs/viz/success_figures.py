"""P17 figures: complexity vs chart success (coefficients, deciles, eras)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from hs.eda import INK2, MUTED, S1, S2, style  # noqa: E402
from hs.viz.trend_figures import LABELS  # noqa: E402

FIG = Path("docs/models/figures")
DATA = Path("data/processed/models")
OUT_LABELS = {"log_weeks": "log weeks on chart", "top10": "P(top 10)",
              "peak": "−log peak position"}  # fmt: skip
SPECS = [("across", S1, "all hits (year + genre FE)"),
         ("within", S2, "within artist (artist FE)")]  # fmt: skip


def _need(df: pd.DataFrame, what: str) -> pd.DataFrame:
    if df.empty or df.select_dtypes("number").isna().all().all():
        raise ValueError(f"no data for {what}")
    return df


def coef_chart() -> None:
    c = _need(pd.read_parquet(DATA / "success_coefs.parquet"), "coefs")
    measures = list(dict.fromkeys(c["measure"]))
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.8), sharey=True)
    ypos = np.arange(len(measures))[::-1]
    for ax, out in zip(axes, OUT_LABELS, strict=True):
        for k, (spec, col, lab) in enumerate(SPECS):
            d = _need(c[(c["outcome"] == out) & (c["spec"] == spec)], f"{out} {spec}")
            d = d.set_index("measure").loc[measures]
            yy = ypos + (0.15 if k == 0 else -0.15)
            ax.errorbar(d["beta"], yy, xerr=1.96 * d["se"], fmt="o", color=col, ecolor=col,
                        markersize=6, elinewidth=1.4, capsize=0, label=lab)  # fmt: skip
        ax.axvline(0, color=MUTED, linewidth=0.9)
        ax.set_title(f"{OUT_LABELS[out]} per +1 SD complexity", fontsize=10)
        ax.set_yticks(ypos, [LABELS[m] for m in measures], fontsize=8.5)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="upper right", ncol=2, fontsize=8.5, frameon=False)
    fig.suptitle("Charted songs 1958–2022: success per 1 SD more of each measure "
                 "(95% CI, artist-clustered)", x=0.01, ha="left", fontweight="bold",
                 fontsize=11)  # fmt: skip
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(FIG / "success_coefs.png")
    plt.close(fig)


def decile_chart(measure: str = "stm_w") -> None:
    d = _need(pd.read_parquet(DATA / "success_deciles.parquet"), "deciles")
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2))
    for ax, out in zip(axes, OUT_LABELS, strict=True):
        s = _need(d[(d["outcome"] == out) & (d["measure"] == measure)], f"{out} deciles")
        ax.fill_between(s["decile"], s["lo"], s["hi"], color=S1, alpha=0.18, linewidth=0)
        ax.plot(s["decile"], s["est"], color=S1, marker="o", markersize=5)
        ax.set_xticks(range(1, 11))
        ax.set_xlabel(f"{LABELS[measure]} decile (1 = most predictable)", fontsize=8.5)
        ax.set_title(f"adjusted {OUT_LABELS[out]}", fontsize=10)
    fig.suptitle("Chart success by complexity decile (debut-year, genre and length adjusted, "
                 "95% CI)", x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "success_deciles.png")
    plt.close(fig)


def era_chart(outcome: str = "log_weeks") -> None:
    e = _need(pd.read_parquet(DATA / "success_era.parquet"), "era")
    e = e[e["outcome"] == outcome]
    measures = list(dict.fromkeys(e["measure"]))
    fig, axes = plt.subplots(2, 4, figsize=(14, 6.4), sharey=True)
    for ax, m in zip(axes.flat, measures, strict=False):
        for k, (spec, col, lab) in enumerate(SPECS):
            s = _need(e[(e["measure"] == m) & (e["spec"] == spec)], f"era {m} {spec}")
            x = np.arange(len(s)) + (-0.12 if k == 0 else 0.12)
            ax.errorbar(x, s["beta"], yerr=1.96 * s["se"], fmt="o", color=col, ecolor=col,
                        markersize=5, elinewidth=1.3, label=lab)  # fmt: skip
        ax.axhline(0, color=MUTED, linewidth=0.9)
        ax.set_xticks(np.arange(len(s)), s["era"], fontsize=7.5)
        ax.set_title(LABELS[m], fontsize=9)
    last = axes.flat[-1]
    h, lab = axes.flat[0].get_legend_handles_labels()
    last.axis("off")
    last.legend(h, lab, loc="upper left", fontsize=8.5, frameon=False)
    last.text(0.02, 0.45, "Effect of +1 SD on log weeks on\nthe chart, by debut era.\n"
              "−0.10 ≈ 10% fewer weeks.", fontsize=9, color=INK2, va="top",
              transform=last.transAxes)  # fmt: skip
    fig.suptitle("Has the chart's relation to complexity changed? (95% CI, artist-clustered)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "success_era.png")
    plt.close(fig)


def make_all() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    coef_chart()
    decile_chart()
    era_chart()
