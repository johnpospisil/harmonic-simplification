"""P18 figure: each headline claim under every robustness check."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from hs.eda import AXIS, MUTED, S1, S2, style  # noqa: E402

FIG = Path("docs/models/figures")
DATA = Path("data/processed/models")
CLAIMS = {
    "A_trend": "A. stm_w change 1975→2022 (bits)",
    "B_within_genre": "B. within-genre share of 1970s→2020s change",
    "C_success": "C. log weeks on chart per +1 SD stm_w",
}
CHECK_LABELS = {
    "baseline": "baseline", "no_date_uncertain": "drop uncertain dates",
    "no_low_conf_key": "drop low-confidence keys", "verse_only": "verse-only measures",
    "verse_same_songs": "  whole song, same songs", "chorus_only": "chorus-only measures",
    "chorus_same_songs": "  whole song, same songs", "with_short": "add songs with <8 changes",
    "no_covers": "drop possible covers", "hot100_only": "Hot 100 songs only",
    "hot100_weeks_weighted": "Hot 100, weighted by weeks", "with_2023": "include 2023",
    "length": "length control flipped",
}  # fmt: skip


STYLE = {
    "survives": (S1, S1),
    "stronger": (S2, S2),
    "weaker": (S2, S2),
    "fails": (S2, None),
}  # verdict -> (colour, marker face; None = hollow)


def verse_chorus_chart() -> None:
    v = _need(pd.read_parquet(DATA / "robustness_verse_chorus.parquet"), "verse_chorus")
    s = _need(v[v["measure"] == "same_chords"], "same_chords")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = s["decade"] + 5
    ax.fill_between(x, s["lo"] * 100, s["hi"] * 100, color=S1, alpha=0.2, linewidth=0)
    ax.plot(x, s["est"] * 100, color=S1, marker="o", markersize=6)
    for xi, e in zip(x, s["est"], strict=True):
        ax.annotate(f"{e * 100:.0f}%", (xi, e * 100), xytext=(0, 8), textcoords="offset points",
                    ha="center", fontsize=8)  # fmt: skip
    ax.set_ylim(0, 40)
    ax.set_xticks(x, [f"{d}s" for d in s["decade"]], fontsize=8.5)
    ax.set_ylabel("% of songs")
    ax.set_title("Songs whose verse and chorus use exactly the same chords "
                 "(decade means, 95% CI)", fontsize=10, loc="left")  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "verse_chorus_same.png")
    plt.close(fig)


def _need(df: pd.DataFrame, what: str) -> pd.DataFrame:
    if df.empty or df.select_dtypes("number").isna().all().all():
        raise ValueError(f"no data for {what}")
    return df


def survival_chart() -> None:
    r = _need(pd.read_parquet(DATA / "robustness_claims.parquet"), "claims")
    order = list(CHECK_LABELS)
    ypos = np.arange(len(order))[::-1]
    fig, axes = plt.subplots(1, 3, figsize=(14, 6.2), sharey=True)
    for ax, (claim, title) in zip(axes, CLAIMS.items(), strict=True):
        c = _need(r[r["claim"] == claim], claim).set_index("check")
        ref = c.loc["baseline", "est"]
        ax.axvspan(ref - 0.5 * abs(ref), ref + 0.5 * abs(ref), color=S1, alpha=0.08, linewidth=0)
        ax.axvline(ref, color=S1, linewidth=0.9, linestyle="--")
        ax.axvline(0, color=MUTED, linewidth=0.9)
        for y, chk in zip(ypos, order, strict=True):
            if chk not in c.index:
                ax.text(0.98, y, "n/a", transform=ax.get_yaxis_transform(), ha="right",
                        va="center", fontsize=7.5, color=AXIS)  # fmt: skip
                continue
            row = c.loc[chk]
            col, face = STYLE[row["verdict"]]
            ax.plot([row["lo"], row["hi"]], [y, y], color=col, linewidth=1.6)
            ax.plot(row["est"], y, "o", color=col, markersize=6,
                    markerfacecolor=face or "white")  # fmt: skip
        ax.set_title(title, fontsize=9.5)
        ax.set_yticks(ypos, [CHECK_LABELS[k] for k in order], fontsize=8.5)
    handles = [plt.Line2D([], [], color=STYLE[k][0], marker="o",
                          markerfacecolor=STYLE[k][1] or "white", label=lab)
               for k, lab in [("survives", "survives"),
                              ("stronger", "same direction, size outside ±50%"),
                              ("fails", "CI includes zero or sign flips")]]  # fmt: skip
    fig.legend(handles=handles, loc="upper right", ncol=3, fontsize=8.5, frameon=False)
    fig.suptitle("Robustness: estimate and 95% CI under each check (shaded = baseline ±50%)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(FIG / "robustness.png")
    plt.close(fig)


def make_all() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    survival_chart()
    verse_chorus_chart()
