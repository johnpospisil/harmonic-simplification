"""P19: the final, publication-quality figures (spec §6 plus two from P17–P18).

1. ``hero``             within-song surprisal by year, overall + five genres (P13)
2. ``axis_loop``        share of songs whose main loop is I–V–vi–IV, by decade (P15)
3. ``vocabulary``       Roman numeral × decade heatmap (computed here, cached)
4. ``decomposition``    within-genre / genre-mix / interaction, decade to decade (P14)
5. ``minor_key``        minor-key share, corpus and Hot 100, vs Schellenberg & von Scheve (P15)
6. ``validation``       McGill experts vs tabs: trend 1958–91 and per-song bias (P16)
7. ``verse_chorus``     songs whose verse and chorus use exactly the same chords (P18)
8. ``success_era``      chart longevity vs predictability by debut era (P17)

Outputs: ``report/figures/<name>.png|svg`` and ``report/data/<name>.csv`` (derived values only).

Usage: ``uv run python -m hs.viz.figures``
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from hs.models.loops import reduce_token, to_relative_major
from hs.viz.theme import (
    AXIS,
    INK,
    INK2,
    MUTED,
    S1,
    S2,
    SEQUENTIAL,
    SLOTS,
    apply,
    end_labels,
    footer,
    header,
    need,
    save,
)  # fmt: skip

MODELS = Path("data/processed/models")
INTERIM = Path("data/interim")
SONGS = Path("data/processed/songs.parquet")
VOCAB = MODELS / "vocab_by_decade.parquet"
HERO_GENRES = ["pop", "rock", "country", "r&b/soul", "alternative"]
N_NUMERALS = 24


# ---------------------------------------------------------------------------- 1 hero


def hero() -> Path:
    p = pd.read_parquet(MODELS / "trends_pred.parquet")
    p = p[p["measure"] == "stm_w"]
    allc = need(p[(p["model"] == "raw_ols") & (p["genre"] == "all")], "hero overall")
    fig, ax = plt.subplots(figsize=(10, 6))
    fig.subplots_adjust(left=0.08, right=0.84, top=0.87, bottom=0.11)
    ends, rows = [], [allc.assign(series="all songs")]
    for g, col in zip(HERO_GENRES, SLOTS, strict=False):
        s = need(p[(p["model"] == "by_genre_ols") & (p["genre"] == g)].dropna(subset=["est"]),
                 f"hero {g}")  # fmt: skip
        ax.plot(s["year"], s["est"], color=col, linewidth=1.6, alpha=0.95)
        ends.append((g, float(s["year"].iloc[-1]), float(s["est"].iloc[-1])))
        rows.append(s.assign(series=g))
    ax.fill_between(allc["year"], allc["lo"], allc["hi"], color=INK, alpha=0.12, linewidth=0)
    ax.plot(allc["year"], allc["est"], color=INK, linewidth=3)
    ends.append((f"all songs ({allc['est'].iloc[-1]:.2f})", float(allc["year"].iloc[-1]),
                 float(allc["est"].iloc[-1])))  # fmt: skip
    lo, hi = ax.get_ylim()
    end_labels(ax, ends, gap=(hi - lo) * 0.045)
    pk = allc.loc[allc["est"].idxmax()]
    ax.annotate(f"all songs peak {int(pk['year'])}: {pk['est']:.2f} bits",
                (pk["year"], pk["lo"]), xytext=(0, -26), textcoords="offset points",
                ha="center", fontsize=9, color=INK2,
                arrowprops={"arrowstyle": "-", "color": AXIS})  # fmt: skip
    ax.set_xlim(1955, 2022)
    ax.set_ylabel("How surprising each next chord is (bits per chord)\n"
                  "lower = more predictable")  # fmt: skip
    header(fig, "Pop harmony has become more predictable since the mid-1970s",
           "Average surprise of each chord given the song so far. All songs (black, 95% CI) and "
           "five genres; 410,908 songs, 1955–2022.")  # fmt: skip
    footer(fig, "Population-average spline fit; genre lines shown where the genre has ≥50 songs "
           "per 5-year window.")  # fmt: skip
    data = pd.concat(rows)[["series", "year", "est", "lo", "hi"]]
    return save(fig, "hero", data)


# ---------------------------------------------------------------------------- 2 axis loop


def axis_loop() -> Path:
    f = pd.read_parquet(MODELS / "loops_families.parquet")
    s = need(f[(f["family"] == "I–V–vi–IV (axis)") & (f["among"] == "all")], "axis loop")
    s = s.sort_values("decade")
    fig, ax = plt.subplots(figsize=(9, 5.4))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.86, bottom=0.13)
    x = np.arange(len(s))
    pct = s["share"].to_numpy() * 100
    ax.bar(x, pct, width=0.62, color=S1)
    ax.errorbar(x, pct, yerr=[pct - s["lo"].clip(lower=0) * 100, s["hi"] * 100 - pct],
                fmt="none", ecolor=INK2, elinewidth=1, capsize=0)  # fmt: skip
    for i in (0, len(s) - 2, len(s) - 1):
        ax.annotate(f"{pct[i]:.1f}%", (x[i], s["hi"].iloc[i] * 100), xytext=(0, 4),
                    textcoords="offset points", ha="center", fontsize=9, color=INK)  # fmt: skip
    labels = [f"{d}s" if d < 2020 else "2020–22" for d in s["decade"]]
    ax.set_xticks(x, labels)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("% of songs whose main loop is I–V–vi–IV")
    header(fig, "The I–V–vi–IV loop went from almost absent to 1 song in 12",
           "Share of all songs whose most-used 4-chord loop is I–V–vi–IV in any rotation "
           "(including vi–IV–I–V and minor i–bVI–bIII–bVII)")  # fmt: skip
    footer(fig, "Bars: decade share, 95% CI (artist-clustered).")
    data = s[["decade", "share", "lo", "hi", "n"]]
    return save(fig, "axis_loop", data)


# ---------------------------------------------------------------------------- 3 vocabulary


def vocab_sequence(roman: str, mode: str | None) -> list[str]:
    """Song numerals for the vocabulary chart: sections dropped, chord detail dropped, minor keys
    renumbered from the relative major, consecutive repeats collapsed."""
    toks = [reduce_token(t) for t in roman.split() if t[0] != "<"]
    if mode == "minor":
        toks = [to_relative_major(t) for t in toks]
    return [t for i, t in enumerate(toks) if i == 0 or t != toks[i - 1]]


def vocab_counts() -> pd.DataFrame:
    """Chord changes per numeral and decade; minor-key songs renumbered from the relative major,
    chord detail dropped (V7 → V), consecutive repeats collapsed."""
    s = pd.read_parquet(SONGS, columns=["id", "year", "in_window", "est_mode"])
    s = s[s["in_window"] & s["year"].between(1955, 2022)]
    rom = pd.read_parquet(INTERIM / "chordonomicon_roman.parquet", columns=["id", "roman"])
    df = rom.merge(s, on="id")
    counts: dict[int, Counter] = {}
    for roman, year, mode in zip(df["roman"], df["year"], df["est_mode"], strict=True):
        counts.setdefault(int(year) // 10 * 10, Counter()).update(vocab_sequence(roman, mode))
    rows = [
        {"decade": d, "numeral": k, "count": v} for d, c in counts.items() for k, v in c.items()
    ]
    out = pd.DataFrame(rows)
    out["share"] = out["count"] / out.groupby("decade")["count"].transform("sum")
    out.to_parquet(VOCAB, index=False)
    return out


def vocabulary() -> Path:
    v = pd.read_parquet(VOCAB) if VOCAB.exists() else vocab_counts()
    v = need(v, "vocabulary")
    top = (v.groupby("numeral")["share"].mean().sort_values(ascending=False)
           .head(N_NUMERALS).index)  # fmt: skip
    m = v[v["numeral"].isin(top)].pivot(index="numeral", columns="decade", values="share")
    m = m.reindex(top).fillna(0)
    rel = m.div(m.max(axis=1), axis=0)
    fig, ax = plt.subplots(figsize=(9.5, 9))
    fig.subplots_adjust(left=0.1, right=0.9, top=0.89, bottom=0.07)
    im = ax.imshow(rel.to_numpy(), aspect="auto", cmap=SEQUENTIAL, vmin=0, vmax=1)
    for i in range(rel.shape[0]):
        for j in range(rel.shape[1]):
            val = m.iat[i, j] * 100
            txt = f"{val:.1f}" if val >= 0.95 else f"{val:.2f}"
            ax.text(j, i, txt, ha="center", va="center", fontsize=7.5,
                    color="white" if rel.iat[i, j] > 0.6 else INK)  # fmt: skip
    ax.set_xticks(range(rel.shape[1]),
                  [f"{d}s" if d < 2020 else "2020–22" for d in rel.columns])  # fmt: skip
    ax.set_yticks(range(rel.shape[0]), rel.index)
    ax.tick_params(axis="both", length=0)
    ax.grid(False)
    ax.xaxis.tick_top()
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label("share relative to the numeral's own peak decade", fontsize=8.5, color=INK2)
    cb.outline.set_visible(False)
    header(fig, "Which chords pop music uses, decade by decade",
           f"The {N_NUMERALS} most common Roman numerals; cell text = % of all chord changes. "
           "Shade is relative to each row's peak.")  # fmt: skip
    footer(fig, "Minor-key songs numbered from the relative major (i becomes vi); 7ths and other "
           "chord detail dropped.")  # fmt: skip
    data = v[v["numeral"].isin(top)][["numeral", "decade", "count", "share"]]
    return save(fig, "vocabulary", data)


# ---------------------------------------------------------------------------- 4 decomposition


def decomposition() -> Path:
    d = pd.read_parquet(MODELS / "decomposition.parquet")
    d = need(d[(d["measure"] == "stm_w") & (d["split"] == "genre")], "decomposition")
    pairs = [(a, a + 10) for a in range(1950, 2020, 10)] + [(1970, 2020)]
    parts = [("within", S1, "within genres"), ("mix", S2, "genre mix"),
             ("interaction", AXIS, "interaction")]  # fmt: skip
    fig, ax = plt.subplots(figsize=(11, 5.8))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.86, bottom=0.14)
    xs = list(range(len(pairs) - 1)) + [len(pairs)]
    rows = []
    for x, (a, b) in zip(xs, pairs, strict=True):
        cell = d[(d["d0"] == a) & (d["d1"] == b)].set_index("part")
        pos = neg = 0.0
        for part, col, _ in parts:
            v = float(cell.loc[part, "est"])
            base = pos if v >= 0 else neg
            ax.bar(x, v, bottom=base, width=0.62, color=col, edgecolor="white", linewidth=1)
            if v >= 0:
                pos += v
            else:
                neg += v
            rows.append({"d0": a, "d1": b, "part": part, "est": v,
                         "lo": cell.loc[part, "lo"], "hi": cell.loc[part, "hi"]})  # fmt: skip
        t = cell.loc["total"]
        ax.errorbar(x, t["est"], yerr=[[t["est"] - t["lo"]], [t["hi"] - t["est"]]], fmt="D",
                    color=INK, markersize=6, elinewidth=1.2, capsize=0, zorder=5)  # fmt: skip
        rows.append({"d0": a, "d1": b, "part": "total", "est": t["est"], "lo": t["lo"],
                     "hi": t["hi"]})  # fmt: skip
    ax.axhline(0, color=INK2, linewidth=0.9)
    ax.axvline(len(pairs) - 1, color=AXIS, linewidth=1, linestyle=":")
    lab = [f"{a}s to\n{b}s" if b < 2020 else f"{a}s to\n2020–22" for a, b in pairs]
    ax.set_xticks(xs, lab, fontsize=8.5)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Change in within-song surprisal (bits)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, c, _ in parts]
    handles.append(plt.Line2D([], [], color=INK, marker="D", linestyle="none"))
    ax.legend(handles, [lab_ for _, _, lab_ in parts] + ["total change (95% CI)"],
              loc="lower left", ncol=4)  # fmt: skip
    header(fig, "The decline happened inside genres, not because the genre mix changed",
           "Decade-to-decade change in within-song surprisal, split into change within each "
           "genre and change in which genres songs come from")  # fmt: skip
    footer(fig, "Shift-share on per-song decade means; 200-rep artist bootstrap.")
    return save(fig, "decomposition", pd.DataFrame(rows))


# ---------------------------------------------------------------------------- 5 minor key


def minor_key() -> Path:
    y = need(pd.read_parquet(MODELS / "loops_yearly.parquet"), "loops_yearly").set_index("year")
    svs = need(pd.read_parquet(MODELS / "minor_svs_comparison.parquet"), "svs")
    roll = y[["minor", "minor_hot100"]].rolling(3, center=True, min_periods=1).mean() * 100
    fig, ax = plt.subplots(figsize=(10, 5.8))
    fig.subplots_adjust(left=0.07, right=0.84, top=0.86, bottom=0.12)
    ax.plot(roll.index, roll["minor"], color=S1)
    ax.plot(roll.index, roll["minor_hot100"], color=S2)
    mids = np.array([int(b.split("–")[0]) + 2 for b in svs["block"]])
    ax.scatter(mids, svs["svs_minor_pct"], marker="s", s=48, color=INK, zorder=5,
               label="Schellenberg & von Scheve (2012), year-end top 40, by ear")  # fmt: skip
    p = svs["ours_top40_minor_pct"] / 100
    half = 196 * np.sqrt(p * (1 - p) / svs["top40_matched"])
    ax.errorbar(mids + 0.8, svs["ours_top40_minor_pct"], yerr=half, fmt="o", color=INK2,
                markerfacecolor="white", markersize=6, elinewidth=1, capsize=0, zorder=5,
                label="ours, same top-40 songs (matched, 95% CI)")  # fmt: skip
    end_labels(ax, [("all songs", 2022, float(roll["minor"].iloc[-1])),
                    ("Hot 100 songs", 2022, float(roll["minor_hot100"].dropna().iloc[-1]))],
               gap=3)  # fmt: skip
    ax.set_xlim(1955, 2022)
    ax.set_ylim(0, 65)
    ax.set_ylabel("% of songs in a minor key")
    ax.legend(loc="upper left", fontsize=8.5)
    header(fig, "Minor keys tripled, and charting songs went minor fastest",
           "Share of songs whose estimated key is minor (3-year rolling), with a by-ear study "
           "of year-end hits for comparison")  # fmt: skip
    footer(fig, "Key estimated from chords (92.9% major/minor agreement with McGill experts).")
    from hs.viz import theme

    svs_out = svs.assign(year_mid=mids)[["block", "year_mid", "svs_minor_pct",
                                         "ours_top40_minor_pct", "top40_matched"]]  # fmt: skip
    theme.DATA.mkdir(parents=True, exist_ok=True)
    svs_out.assign(ours_half_ci=half.round(2)).to_csv(theme.DATA / "minor_key_svs.csv",
                                                      index=False)  # fmt: skip
    data = roll.reset_index().rename(columns={"minor": "all_songs_pct",
                                              "minor_hot100": "hot100_pct"})  # fmt: skip
    return save(fig, "minor_key", data)


# ---------------------------------------------------------------------------- 6 validation


def validation() -> Path:
    tp = pd.read_parquet(MODELS / "mcgill_trend_pred.parquet")
    ag = pd.read_parquet(MODELS / "mcgill_agreement.parquet")
    ag = need(ag[ag["version"] == "est_key"].copy(), "agreement")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5.6), gridspec_kw={"width_ratios": [1.2, 1]})
    fig.subplots_adjust(left=0.06, right=0.97, top=0.80, bottom=0.13, wspace=0.55)
    rows = []
    for src, col, lab in [("McGill (expert key)", INK, "expert annotations (McGill, 740 songs)"),
                          ("tabs: all songs", S1, "user tabs (Chordonomicon)")]:  # fmt: skip
        s = need(tp[(tp["measure"] == "stm_w") & (tp["source"] == src)], src)
        a1.fill_between(s["year"], s["lo"], s["hi"], color=col, alpha=0.12, linewidth=0)
        a1.plot(s["year"], s["est"], color=col, label=lab)
        rows.append(s.assign(panel="trend"))
    a1.set_xlim(1958, 1991)
    a1.set_ylabel("Within-song surprisal (bits per chord)")
    a1.set_title("Same rise to the mid-1970s, then decline")
    a1.legend(loc="lower center", fontsize=8.5)
    from hs.viz.trend_figures import LABELS

    ag["sd"] = ag["mean_diff"] / ag["diff_in_sd"]
    ag["ci_sd"] = ag["diff_ci"] / ag["sd"]
    ag = ag.iloc[::-1].reset_index(drop=True)
    yy = np.arange(len(ag))
    bias = (ag["diff_in_sd"] - ag["ci_sd"] > 0) | (ag["diff_in_sd"] + ag["ci_sd"] < 0)
    a2.axvline(0, color=INK2, linewidth=0.9)
    for i, r in ag.iterrows():
        col = S2 if bias[i] else S1
        a2.plot([r["diff_in_sd"] - r["ci_sd"], r["diff_in_sd"] + r["ci_sd"]], [i, i], color=col,
                linewidth=1.8)  # fmt: skip
        a2.plot(r["diff_in_sd"], i, "o", color=col, markersize=7)
    a2.set_yticks(yy, [LABELS[m] for m in ag["measure"]], fontsize=8.5)
    a2.set_xlabel("Tab − expert, in SDs (95% CI); orange = tabs differ from experts")
    a2.set_title("Per song: predictability unbiased; tabs show fewer 7ths")
    header(fig, "Checking user tabs against expert transcriptions",
           "322 songs transcribed both ways, and the 1958–91 trend in each source")  # fmt: skip
    footer(fig, "McGill Billboard corpus (Burgoyne et al. 2011). No expert corpus covers "
           "after 1991.")  # fmt: skip
    rows.append(ag[["measure", "pearson", "mean_diff", "diff_ci", "diff_in_sd", "ci_sd"]]
                .assign(panel="agreement"))  # fmt: skip
    return save(fig, "validation", pd.concat(rows, ignore_index=True))


# ---------------------------------------------------------------------------- 7 verse / chorus


def verse_chorus() -> Path:
    v = pd.read_parquet(MODELS / "robustness_verse_chorus.parquet")
    s = need(v[v["measure"] == "same_chords"].sort_values("decade"), "verse_chorus")
    fig, ax = plt.subplots(figsize=(9, 5.2))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.86, bottom=0.13)
    x = np.arange(len(s))
    pct = s["est"].to_numpy() * 100
    ax.bar(x, pct, width=0.62, color=S1)
    ax.errorbar(x, pct, yerr=[pct - s["lo"] * 100, s["hi"] * 100 - pct], fmt="none",
                ecolor=INK2, elinewidth=1)  # fmt: skip
    for i in range(len(s)):
        ax.annotate(f"{pct[i]:.0f}%", (x[i], s["hi"].iloc[i] * 100), xytext=(0, 4),
                    textcoords="offset points", ha="center", fontsize=9, color=INK)  # fmt: skip
    ax.set_xticks(x, [f"{d}s" if d < 2020 else "2020–22" for d in s["decade"]])
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("% of songs")
    header(fig, "Verse and chorus increasingly share the same chords",
           "Songs whose verse and chorus use exactly the same set of chords (songs with both "
           "sections tagged)")  # fmt: skip
    footer(fig, "95% CI, artist-clustered.")
    return save(fig, "verse_chorus", s[["decade", "est", "lo", "hi", "n"]])


# ---------------------------------------------------------------------------- 8 success by era


def success_era() -> Path:
    e = pd.read_parquet(MODELS / "success_era.parquet")
    e = need(e[(e["outcome"] == "log_weeks") & (e["measure"] == "stm_w")], "success_era")
    fig, ax = plt.subplots(figsize=(9, 5.4))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.86, bottom=0.12)
    specs = [("across", S1, "all hits (same debut year and genre)"),
             ("within", S2, "within each artist's own hits")]  # fmt: skip
    rows = []
    for k, (spec, col, lab) in enumerate(specs):
        s = need(e[e["spec"] == spec], spec)
        pct = (np.exp(s["beta"]) - 1) * 100
        lo = (np.exp(s["beta"] - 1.96 * s["se"]) - 1) * 100
        hi = (np.exp(s["beta"] + 1.96 * s["se"]) - 1) * 100
        x = np.arange(len(s)) + (-0.13 if k == 0 else 0.13)
        ax.errorbar(x, pct, yerr=[pct - lo, hi - pct], fmt="o", color=col, ecolor=col,
                    markersize=8, elinewidth=1.6, capsize=0, label=lab)  # fmt: skip
        rows.append(pd.DataFrame({"spec": spec, "era": s["era"], "pct_weeks": pct, "lo": lo,
                                  "hi": hi}))  # fmt: skip
    ax.axhline(0, color=INK2, linewidth=0.9)
    ax.set_xticks(range(len(s)), s["era"])
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("% change in weeks on the Hot 100\nper +1 SD of chord surprisal")
    ax.legend(loc="lower left")
    header(fig, "Since the 2000s, more predictable hits stay on the chart longer",
           "Weeks on the chart for a song one standard deviation less predictable than "
           "otherwise similar hits, by debut era")  # fmt: skip
    footer(fig, "9,182 matched hits, 1958–2022; 95% CI, artist-clustered. Association, not "
           "cause.")  # fmt: skip
    return save(fig, "success_era", pd.concat(rows, ignore_index=True))


FIGURES = [hero, axis_loop, vocabulary, decomposition, minor_key, validation, verse_chorus,
           success_era]  # fmt: skip


def main() -> None:
    apply()
    for f in FIGURES:
        print(f"  {f.__name__}: {f()}", flush=True)
    _ = MUTED


if __name__ == "__main__":
    main()
