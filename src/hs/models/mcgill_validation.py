"""P16: validate the tab-based measures against expert McGill Billboard annotations.

Three McGill versions of every measure, to separate the sources of disagreement:

- ``expert``:   the expert's annotated key (with modulations), every repeat written out
                (the P08 McGill measures).
- ``est_key``:  the same chords analysed in *our* estimated key (P06 cross-validated
                predictions), as Chordonomicon songs are. Differences from ``expert`` are
                key-estimation effects.
- ``tab_style``: ``est_key`` with repeated sections collapsed, the way a tab is usually
                written: only the first occurrence of each section letter, and only the first
                pass of ``xN`` repeats. Comparing this with ``est_key`` tests whether tab
                shorthand changes the measures.

``conv_surprisal`` for McGill uses the Chordonomicon corpus trigram model (fold 0 of the
decade-balanced pool, P08).

Two checks:
1. **Per song** (Chordonomicon tabs matched to McGill in P11): correlation, mean difference
   (tab − McGill) and Bland–Altman limits for each measure and McGill version.
2. **Trends**: the same population-average spline model (P13) on McGill (chart year) and on
   Chordonomicon over the same years (1958–1991), all songs and Hot 100 songs.

Usage: ``uv run python -m hs.models.mcgill_validation``
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import patsy

from hs.build.measures import (
    TrigramModel,
    _strip_sections,
    balanced_folds,
    collapse,
    song_measures,
)
from hs.build.parse_chords import parse_harte
from hs.build.roman import CAT_CODE, analyse
from hs.models.trends import ols_cluster

DATA = Path("data/interim")
OUT = Path("data/processed/models")
SONGS = Path("data/processed/songs.parquet")
MEASURES = ["stm_w", "distinct_w", "loop_coverage", "nondiatonic_share",
            "nondiatonic_excl_borrowed", "extended_share", "conv_surprisal"]  # fmt: skip
VERSIONS = ["expert", "est_key", "tab_style"]
Y0, Y1 = 1958, 1991
SPLINE = "cr(year, df=4, constraints='center')"


# ---------------------------------------------------------------------------- McGill versions


def _chords() -> pd.DataFrame:
    ch = pd.read_parquet(DATA / "mcgill_chords.parquet")
    ch = ch[~ch["chord"].isin(["N", "X", "&pause"])].copy()
    sec = pd.read_parquet(DATA / "mcgill_sections.parquet").sort_values(["id", "start_s"])
    # section instance for every chord: the last section starting at or before the chord
    ch = ch.sort_values("start_s")
    ch = pd.merge_asof(ch, sec[["id", "start_s", "section_idx"]].sort_values("start_s"),
                       on="start_s", by="id", direction="backward")  # fmt: skip
    ch = ch.sort_values(["id", "start_s"]).reset_index(drop=True)
    ch["section_idx"] = ch["section_idx"].fillna(-1).astype(int)
    ch["tab_keep"] = tab_style_mask(ch)
    return ch


def tab_style_mask(ch: pd.DataFrame) -> pd.Series:
    """Keep the first occurrence of each section letter and the first pass of xN repeats."""
    first_inst = ch.groupby(["id", "section_letter"])["section_idx"].transform("min")
    return (ch["section_idx"] == first_inst) & (ch["repeat_idx"].fillna(0) == 0)


def _measures_in_key(g: pd.DataFrame, tonic: int, mode: str) -> dict:
    chords = [parse_harte(x) for x in g["chord"]]
    res = analyse(chords, tonic, mode)
    rn = [r for r, _ in res]
    cats = "".join(CAT_CODE[c] for _, c in res)
    m = song_measures(rn, cats, [c.is_extended for c in chords])
    m["_seq"] = collapse(rn, cats)[0]
    return m


def mcgill_versions() -> pd.DataFrame:
    ch = _chords()
    est = pd.read_parquet(DATA / "mcgill_key_eval.parquet").set_index("id")
    expert = pd.read_parquet(DATA / "measures_mcgill.parquet")
    rom = pd.read_parquet(DATA / "mcgill_roman.parquet").set_index("id")
    rows = []
    for sid, g in ch.groupby("id"):
        if sid not in est.index:
            continue
        t, md = int(est.at[sid, "est_tonic"]), str(est.at[sid, "est_mode"])
        a = _measures_in_key(g, t, md)
        b = _measures_in_key(g[g["tab_keep"]], t, md)
        rows.append({"id": sid, "version": "est_key", **a})
        rows.append({"id": sid, "version": "tab_style", **b,
                     "tab_share_kept": float(g["tab_keep"].mean())})  # fmt: skip
    ex = expert.copy()
    rr, cc = rom.loc[ex["id"], "roman"], rom.loc[ex["id"], "categories"]
    ex["_seq"] = [collapse(r.split(), c)[0] for r, c in zip(rr, cc, strict=True)]
    ex["version"] = "expert"
    out = pd.concat([ex, pd.DataFrame(rows)], ignore_index=True)
    model = corpus_trigram()
    out["conv_surprisal"] = [model.surprisal(s) for s in out["_seq"]]
    meta = pd.read_parquet(DATA / "mcgill_songs.parquet")
    meta = meta[meta["has_annotation"] & ~meta["is_duplicate"]][["id", "chart_year", "artist"]]
    return out.drop(columns="_seq").merge(meta, on="id", how="left")


def corpus_trigram() -> TrigramModel:
    """Fold-0 corpus model from P08 (decade-balanced Chordonomicon pool)."""
    rom = pd.read_parquet(DATA / "chordonomicon_roman.parquet")
    yr = pd.read_parquet(DATA / "chordonomicon.parquet", columns=["id", "release_year"])
    df = rom.merge(yr, on="id", how="left")
    fold = balanced_folds(df["release_year"].fillna(-1).astype(int))
    sel = df[fold == 0]
    seqs = (collapse(_strip_sections(r), c)[0] for r, c in
            zip(sel["roman"], sel["categories"], strict=True))  # fmt: skip
    return TrigramModel().fit(seqs)


# ---------------------------------------------------------------------------- per-song agreement


def matched(mc: pd.DataFrame) -> pd.DataFrame:
    s = pd.read_parquet(SONGS, columns=["id", "mcgill_id", "n_changes", *MEASURES])
    s = s.dropna(subset=["mcgill_id"]).sort_values("n_changes", ascending=False)
    s = s.drop_duplicates("mcgill_id")  # one tab per McGill song (the longest)
    s["mcgill_id"] = s["mcgill_id"].astype(int)
    return s.rename(columns={"id": "cn_id"}).merge(
        mc, left_on="mcgill_id", right_on="id", suffixes=("_tab", "_mc")
    )


def agreement(m: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for v in VERSIONS:
        x = m[m["version"] == v]
        for meas in MEASURES:
            a, b = x[f"{meas}_tab"], x[f"{meas}_mc"]
            ok = a.notna() & b.notna()
            a, b = a[ok].to_numpy(), b[ok].to_numpy()
            dlt = a - b
            sd = dlt.std(ddof=1)
            rows.append({
                "version": v, "measure": meas, "n": int(ok.sum()),
                "pearson": float(np.corrcoef(a, b)[0, 1]),
                "spearman": float(pd.Series(a).corr(pd.Series(b), method="spearman")),
                "mean_tab": float(a.mean()), "mean_mcgill": float(b.mean()),
                "mean_diff": float(dlt.mean()), "diff_ci": float(1.96 * sd / np.sqrt(len(dlt))),
                "loa_lo": float(dlt.mean() - 1.96 * sd), "loa_hi": float(dlt.mean() + 1.96 * sd),
                "diff_in_sd": float(dlt.mean() / np.std(b, ddof=1)),
            })  # fmt: skip
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- trends


def _trend(df: pd.DataFrame, y: str, cluster: str, label: str) -> tuple[pd.DataFrame, dict]:
    df = df.dropna(subset=[y])
    X = patsy.dmatrix(SPLINE, df, return_type="dataframe")
    f = ols_cluster(df[y].to_numpy(), X.to_numpy(), df[cluster].to_numpy())
    grid = pd.DataFrame({"year": np.arange(Y0, Y1 + 1)})
    G = np.asarray(patsy.build_design_matrices([X.design_info], grid)[0])
    est = G @ f.beta
    se = np.sqrt(np.einsum("ij,jk,ik->i", G, f.cov, G))
    pred = grid.assign(est=est, lo=est - 1.96 * se, hi=est + 1.96 * se, source=label, measure=y)
    out = {}
    for a, b in [(1960, 1975), (1975, 1990), (1960, 1990)]:
        c = G[b - Y0] - G[a - Y0]
        out[f"{a}-{b}"] = (float(c @ f.beta), float(1.96 * np.sqrt(c @ f.cov @ c)))
    return pred, {
        "source": label,
        "measure": y,
        "n": len(df),
        **{f"chg_{k}": v[0] for k, v in out.items()},
        **{f"ci_{k}": v[1] for k, v in out.items()},
    }


def trends(mc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    s = pd.read_parquet(SONGS, columns=["id", "year", "artist_key", "hot100_key", *MEASURES])
    s = s[s["year"].between(Y0, Y1)].copy()
    s["artist"] = s["artist_key"].fillna("song_" + s["id"].astype(str))
    m = mc[mc["chart_year"].between(Y0, Y1)].rename(columns={"chart_year": "year"})
    preds, rows = [], []
    for y in MEASURES:
        sources = [
            ("McGill (expert key)", m[m["version"] == "expert"]),
            ("McGill (estimated key)", m[m["version"] == "est_key"]),
            ("tabs: all songs", s),
            ("tabs: Hot 100 songs", s[s["hot100_key"].notna()]),
        ]
        for label, df in sources:
            p, r = _trend(df, y, "artist", label)
            preds.append(p)
            rows.append(r)
    return pd.concat(preds, ignore_index=True), pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mc = mcgill_versions()
    mc.to_parquet(OUT / "mcgill_versions.parquet", index=False)
    m = matched(mc)
    m.to_parquet(OUT / "mcgill_matched.parquet", index=False)
    ag = agreement(m)
    ag.to_parquet(OUT / "mcgill_agreement.parquet", index=False)
    tp, tr = trends(mc)
    tp.to_parquet(OUT / "mcgill_trend_pred.parquet", index=False)
    tr.to_parquet(OUT / "mcgill_trend_summary.parquet", index=False)
    shorthand = (mc[mc["version"] == "tab_style"]["tab_share_kept"].describe()).to_dict()
    (OUT / "mcgill_report.json").write_text(json.dumps(
        {"matched_songs": int(m["mcgill_id"].nunique()), "tab_style_share_kept": shorthand},
        indent=2))  # fmt: skip
    pd.set_option("display.width", 220)
    print(ag.pivot(index="measure", columns="version", values="pearson").round(2))
    print(ag.pivot(index="measure", columns="version", values="mean_diff").round(3))
    print(tr.set_index(["measure", "source"])[["chg_1960-1975", "chg_1975-1990"]].round(3))
    print(json.dumps(shorthand, indent=1))
    from hs.viz.mcgill_figures import make_all

    make_all()


if __name__ == "__main__":
    main()
