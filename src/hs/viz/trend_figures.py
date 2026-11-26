"""P13 figures: hero chart v1 and model-based trend panels (dataviz reference palette)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from hs.eda import AXIS, INK, INK2, MUTED, S1, S2, style  # noqa: E402

FIG = Path("docs/models/figures")
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]  # validated order
LABELS = {
    "stm_w": "Within-song surprisal (bits)",
    "distinct_w": "Distinct chords per 32-chord window",
    "loop_coverage": "Share of song in its main 4-chord loop",
    "nondiatonic_share": "Share of chords outside the key",
    "nondiatonic_excl_borrowed": "…excluding borrowed chords",
    "extended_share": "Share of 7th / extended chords",
    "conv_surprisal": "Corpus surprisal (bits)",
}


def _sel(pred: pd.DataFrame, measure: str, model: str, genre: str | None = None) -> pd.DataFrame:
    """Rows for one curve; fails loudly so a renamed model can't produce a blank chart."""
    s = pred[(pred["measure"] == measure) & (pred["model"] == model)]
    if genre is not None:
        s = s[s["genre"] == genre]
    if s.empty or s["est"].isna().all():
        raise ValueError(f"no predictions for measure={measure} model={model} genre={genre}")
    return s


def _spread(ys: list[float], gap: float) -> list[float]:
    """Nudge label positions apart so they don't overlap (keeps order)."""
    order = np.argsort(ys)
    out = np.array(ys, float)
    for i in range(1, len(order)):
        a, b = order[i - 1], order[i]
        if out[b] - out[a] < gap:
            out[b] = out[a] + gap
    return list(out)


def hero(pred: pd.DataFrame, genres: list[str], measure: str = "stm_w", est: str = "ols") -> None:
    p = pred[pred["measure"] == measure]
    allp = _sel(pred, measure, f"raw_{est}")
    fig, ax = plt.subplots(figsize=(10, 5.6))
    ends = []
    for g, col in zip(genres, SLOTS, strict=True):
        s = p[(p["model"] == f"by_genre_{est}") & (p["genre"] == g)]
        ax.plot(s["year"], s["est"], color=col, linewidth=1.8, label=g)
        ends.append((g, float(s["est"].iloc[-1]), col))
    ax.fill_between(allp["year"], allp["lo"], allp["hi"], color=AXIS, alpha=0.5, linewidth=0)
    ax.plot(allp["year"], allp["est"], color=INK, linewidth=3, label="all songs")
    ends.append(("all songs", float(allp["est"].iloc[-1]), INK))
    ylo, yhi = ax.get_ylim()
    pos = _spread([e[1] for e in ends], gap=(yhi - ylo) * 0.035)
    for (name, _, _), y in zip(ends, pos, strict=True):
        weight = "bold" if name == "all songs" else None
        ax.annotate(name, (2022, y), xytext=(6, 0), textcoords="offset points", va="center",
                    fontsize=8.5, color=INK2, fontweight=weight)  # fmt: skip
    ax.set_xlim(1955, 2031)
    ax.set_xticks(range(1960, 2030, 10))
    ax.set_ylabel(LABELS[measure] + " — lower = more predictable")
    ax.set_title("Harmonic predictability by release year: all songs and within genres")
    ax.legend(loc="upper right", ncol=4)
    fig.text(0.01, 0.01, "Population-average trend: natural cubic splines, artist-clustered "
             "95% CI (band, all songs). Chordonomicon tabs, 1955–2022.", fontsize=7.5,
             color=MUTED)  # fmt: skip
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / f"hero_{measure}.png")
    plt.close(fig)


def raw_vs_adjusted(pred: pd.DataFrame, measures: list[str]) -> None:
    n = len(measures)
    ncol = 4
    fig, axes = plt.subplots(int(np.ceil(n / ncol)), ncol, figsize=(14, 6.6), sharex=True)
    for ax, m in zip(axes.flat, measures, strict=False):
        for kind, col, lab in [
            ("raw_ols", S1, "as observed"),
            ("adjusted_ols", S2, "genre mix held fixed"),
        ]:
            s = _sel(pred, m, kind)
            ax.fill_between(s["year"], s["lo"], s["hi"], color=col, alpha=0.18, linewidth=0)
            ax.plot(s["year"], s["est"], color=col, label=lab)
        ax.set_title(LABELS[m], fontsize=9)
    for ax in axes.flat[n:]:
        ax.set_visible(False)
    axes.flat[0].legend(loc="lower left")
    fig.suptitle("Model trends by year: as observed vs with genre mix held fixed (95% CI)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "trends_raw_vs_adjusted.png")
    plt.close(fig)


def by_genre_panels(pred: pd.DataFrame, summ: pd.DataFrame, measure: str = "stm_w") -> None:
    s = summ[(summ["measure"] == measure) & (summ["model"] == "by_genre_ols")]
    genres = s.sort_values("n_genre", ascending=False)["genre"].tolist()
    allp = _sel(pred, measure, "raw_ols")
    ncol = 5
    nrow = int(np.ceil(len(genres) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(13, 2.3 * nrow), sharex=True, sharey=True)
    for ax, g in zip(axes.flat, genres, strict=False):
        p = _sel(pred, measure, "by_genre_ols", g)
        ax.plot(allp["year"], allp["est"], color=AXIS, linewidth=1.5)
        ax.fill_between(p["year"], p["lo"], p["hi"], color=S1, alpha=0.2, linewidth=0)
        ax.plot(p["year"], p["est"], color=S1)
        n = int(s.loc[s["genre"] == g, "n_genre"].iloc[0])
        ax.set_title(f"{g}  (n={n:,})", fontsize=8.5)
    for ax in axes.flat[len(genres) :]:
        ax.set_visible(False)
    fig.suptitle(f"{LABELS[measure]} by genre: model curve with 95% CI (blue) vs all songs (grey)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / f"by_genre_{measure}.png")
    plt.close(fig)


def estimators(pred: pd.DataFrame, measures: list[str]) -> None:
    """Population average vs random intercept vs within-artist, per measure."""
    n = len(measures)
    ncol = 4
    fig, axes = plt.subplots(int(np.ceil(n / ncol)), ncol, figsize=(14, 6.6), sharex=True)
    spec = [("raw_ols", S1, "population average"), ("raw_re", S2, "artist random intercept"),
            ("raw_fe", SLOTS[2], "within artist (anchored at 1975)")]  # fmt: skip
    for ax, m in zip(axes.flat, measures, strict=False):
        for model, col, lab in spec:
            s = _sel(pred, m, model)
            ax.fill_between(s["year"], s["lo"], s["hi"], color=col, alpha=0.15, linewidth=0)
            ax.plot(s["year"], s["est"], color=col, label=lab)
        ax.set_title(LABELS[m], fontsize=9)
    for ax in axes.flat[n:]:
        ax.set_visible(False)
    axes.flat[0].legend(loc="lower left", fontsize=7)
    fig.suptitle("Three estimators of the year trend (95% CI): most of the change is between "
                 "artists, not within careers", x=0.01, ha="left", fontweight="bold",
                 fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "estimators.png")
    plt.close(fig)


def make_all(pred: pd.DataFrame, summ: pd.DataFrame) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    style()
    from hs.models.trends import HERO_GENRES, MEASURES

    hero(pred, HERO_GENRES)
    raw_vs_adjusted(pred, MEASURES)
    estimators(pred, MEASURES)
    for m in ("stm_w", "nondiatonic_share", "loop_coverage"):
        by_genre_panels(pred, summ, m)
