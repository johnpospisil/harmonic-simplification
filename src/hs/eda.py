"""P12: exploratory data analysis of songs.parquet.

Writes static figures to ``docs/eda/figures/`` and summary tables to ``docs/eda/tables/``
(derived data only, so both are committed). The write-up is ``docs/eda/README.md``.

Two weightings everywhere (decision 2026-11-25):
- **per song**: every kept tab counts once.
- **artist-balanced**: each artist counts once per year (their songs averaged first), so a
  few prolific artists can't dominate a year. Songs with no artist ID are left out of this one.

Colours follow the dataviz reference palette (light mode; validated with the skill's checker).

Usage: ``uv run python -m hs.eda``
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

SONGS = Path("data/processed/songs.parquet")
OUT = Path("docs/eda")
FIG = OUT / "figures"
TAB = OUT / "tables"

# palette (dataviz reference, light)
SURFACE, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"  # categorical slots 1-3
DIVERGING = LinearSegmentedColormap.from_list("bgr", ["#2a78d6", "#f0efec", "#e34948"])

ALL = ["n_changes", "distinct_chords", "distinct_w", "h1_w", "h2_w", "lz_w", "stm_w",
       "loop_coverage", "nondiatonic_share", "nondiatonic_excl_borrowed", "secondary_share",
       "borrowed_share", "chromatic_share", "extended_share", "conv_surprisal"]  # fmt: skip
FOCUS = {
    "stm_w": "Within-song surprisal, bits (headline)",
    "distinct_w": "Distinct chords per 32-chord window",
    "nondiatonic_share": "Share of chords outside the key",
    "loop_coverage": "Share of song in its main 4-chord loop",
    "extended_share": "Share of 7th / extended chords",
    "conv_surprisal": "Corpus surprisal, bits (unconventionality)",
}
LOWER_IS_SIMPLER = {"loop_coverage": False}  # all others: higher = more complex


def style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK,
        "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.labelsize": 9, "xtick.color": MUTED, "ytick.color": MUTED,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
        "lines.linewidth": 2, "legend.frameon": False, "legend.fontsize": 8,
        "font.family": "sans-serif", "text.color": INK, "figure.dpi": 110,
    })  # fmt: skip


def load() -> pd.DataFrame:
    d = pd.read_parquet(SONGS)
    d = d[d["in_window"]].copy()
    d["year"] = d["year"].astype(int)
    d["decade"] = d["year"] // 10 * 10
    d["genre"] = d["genre_group"].fillna("unknown").astype(str)
    return d


def by_year(d: pd.DataFrame, col: str) -> pd.DataFrame:
    song = d.groupby("year")[col].mean()
    a = d.dropna(subset=["artist_key"]).groupby(["year", "artist_key"])[col].mean()
    artist = a.groupby("year").mean()
    n = d.groupby("year").size()
    return pd.DataFrame({"per_song": song, "artist_balanced": artist, "n": n})


def smooth(s: pd.Series, k: int = 3) -> pd.Series:
    return s.rolling(k, center=True, min_periods=1).mean()


# ------------------------------------------------------------------------------- figures


def fig_coverage(d: pd.DataFrame) -> None:
    n = d.groupby("year").size()
    shares = pd.DataFrame({
        "genre known": d.groupby("year")["genre_group"].apply(lambda x: x.notna().mean()),
        "date checked (MB / Hot 100)": d.groupby("year")["date_checked"].mean(),
        "on the Hot 100": d.groupby("year")["on_hot100"].mean(),
    })  # fmt: skip
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.6))
    a1.bar(n.index, n.values, width=0.8, color=S1)
    a1.set_title("Songs per year (kept tabs, 1955–2023)")
    a1.set_ylabel("songs")
    a1.yaxis.set_major_formatter(lambda v, _: f"{v / 1000:.0f}k")
    for c, col in zip(shares, [S1, S2, S3], strict=True):
        a2.plot(shares.index, shares[c] * 100, color=col, label=c)
    a2.set_title("Coverage of metadata by year")
    a2.set_ylabel("% of songs")
    a2.set_ylim(0, 100)
    a2.set_xlim(1955, 2024)
    a2.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(FIG / "coverage.png")
    plt.close(fig)


def fig_trends(d: pd.DataFrame) -> pd.DataFrame:
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.4), sharex=True)
    rows = []
    for ax, (col, title) in zip(axes.flat, FOCUS.items(), strict=True):
        t = by_year(d, col)
        for c, colr, lab in [("per_song", S1, "per song"),
                             ("artist_balanced", S2, "artist-balanced")]:  # fmt: skip
            ax.plot(t.index, smooth(t[c]), color=colr, label=lab)
        ax.set_title(title, fontsize=9)
        for dec in range(1950, 2030, 10):
            span = t.loc[dec : dec + 9]
            rows.append({"measure": col, "decade": dec, "per_song": span["per_song"].mean(),
                         "artist_balanced": span["artist_balanced"].mean()})  # fmt: skip
    axes.flat[0].legend(loc="lower left")
    fig.suptitle("Six measures by release year (3-year rolling mean)", x=0.01, ha="left",
                 fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "trends.png")
    plt.close(fig)
    return pd.DataFrame(rows)


def fig_distributions(d: pd.DataFrame) -> None:
    decs = sorted(d["decade"].unique())
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.4), sharex=True)
    for ax, (col, title) in zip(axes.flat, FOCUS.items(), strict=True):
        data = [d.loc[d["decade"] == k, col].dropna().to_numpy() for k in decs]
        bp = ax.boxplot(data, positions=range(len(decs)), widths=0.55, showfliers=False,
                        patch_artist=True, medianprops={"color": SURFACE, "linewidth": 2},
                        whiskerprops={"color": MUTED}, capprops={"color": MUTED})  # fmt: skip
        for b in bp["boxes"]:
            b.set(facecolor=S1, edgecolor=S1)
        ax.set_xticks(range(len(decs)), [f"{k}s" for k in decs], rotation=45)
        ax.set_title(title, fontsize=9)
    fig.suptitle("Distribution by decade (box = middle 50%, line = median; outliers hidden)",
                 x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "distributions.png")
    plt.close(fig)


def fig_genres(d: pd.DataFrame, col: str = "stm_w", min_n: int = 150) -> None:
    genres = d["genre"].value_counts().index.tolist()
    overall = smooth(d.groupby("year")[col].mean(), 5)
    n = len(genres)
    ncol = 5
    fig, axes = plt.subplots(int(np.ceil(n / ncol)), ncol, figsize=(13, 2.3 * np.ceil(n / ncol)),
                             sharex=True, sharey=True)  # fmt: skip
    for ax, g in zip(axes.flat, genres, strict=False):
        sub = d[d["genre"] == g]
        cnt = sub.groupby("decade").size()
        m = sub.groupby("decade")[col].mean()[cnt >= min_n]
        ax.plot(overall.index, overall.values, color=AXIS, linewidth=1.5)
        ax.plot(m.index + 5, m.values, color=S1, marker="o", markersize=4)
        ax.set_title(f"{g}  (n={len(sub):,})", fontsize=8.5)
    for ax in axes.flat[n:]:
        ax.set_visible(False)
    fig.suptitle(f"{FOCUS[col]} by genre: decade means (blue, decades with ≥{min_n} songs) vs "
                 "all songs (grey)", x=0.01, ha="left", fontweight="bold", fontsize=11)  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / f"genres_{col}.png")
    plt.close(fig)


def fig_corr(d: pd.DataFrame) -> pd.DataFrame:
    c = d[ALL].corr(method="spearman")
    fig, ax = plt.subplots(figsize=(8.5, 7.2))
    ax.grid(False)
    im = ax.imshow(c.values, cmap=DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(len(ALL)), ALL, rotation=60, ha="right")
    ax.set_yticks(range(len(ALL)), ALL)
    for i in range(len(ALL)):
        for j in range(len(ALL)):
            v = c.values[i, j]
            ax.text(j, i, f"{v:.2f}".replace("0.", ".").replace("-.", "−."), ha="center",
                    va="center", fontsize=6.5, color=INK if abs(v) < 0.6 else SURFACE)  # fmt: skip
    fig.colorbar(im, ax=ax, shrink=0.7, label="Spearman ρ")
    ax.set_title("Correlations between measures (Spearman, songs 1955–2023)")
    fig.tight_layout()
    fig.savefig(FIG / "correlations.png")
    plt.close(fig)
    return c


# ------------------------------------------------------------------------------- tables


def tables(d: pd.DataFrame, trends: pd.DataFrame, corr: pd.DataFrame) -> None:
    desc = d[ALL].describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9]).T
    desc.round(3).to_csv(TAB / "measures_summary.csv")
    dec = d.groupby("decade")[ALL].mean().T
    dec.round(3).to_csv(TAB / "measures_by_decade.csv")
    trends.round(3).to_csv(TAB / "focus_by_decade_weighting.csv", index=False)
    g = d.pivot_table(index="genre", columns="decade", values="stm_w", aggfunc="mean")
    n = d.pivot_table(index="genre", columns="decade", values="stm_w", aggfunc="size")
    g.where(n >= 150).round(3).to_csv(TAB / "stm_w_by_genre_decade.csv")
    n.fillna(0).astype(int).to_csv(TAB / "songs_by_genre_decade.csv")
    corr.round(3).to_csv(TAB / "correlations.csv")
    mix = pd.crosstab(d["decade"], d["genre"], normalize="index").round(4)
    mix.to_csv(TAB / "genre_mix_by_decade.csv")


def main() -> None:
    for p in (FIG, TAB):
        p.mkdir(parents=True, exist_ok=True)
    style()
    d = load()
    fig_coverage(d)
    tr = fig_trends(d)
    fig_distributions(d)
    for col in ("stm_w", "nondiatonic_share", "loop_coverage"):
        fig_genres(d, col)
    corr = fig_corr(d)
    tables(d, tr, corr)
    print(tr.pivot(index="measure", columns="decade", values="per_song").round(3).to_string())
    print(
        tr.pivot(index="measure", columns="decade", values="artist_balanced").round(3).to_string()
    )


if __name__ == "__main__":
    main()
