"""P15: loop-based songs, named loop families, and the minor-key share.

**Loops.** P08 stores each song's main 4-chord cycle (``loop``, rotation-invariant, Roman
numerals in the song's own key) and the share of the song it covers (``loop_coverage``). Here we
1. reduce chord tokens to plain numerals (``V7`` -> ``V``, ``I5`` -> ``I``, ``Isus4`` -> ``I``);
2. renumber minor-key loops from the **relative major** (decision 2026-11-22), so
   i–bVI–bIII–bVII and I–V–vi–IV are the same loop;
3. take the rotation-invariant form again and name the families below.

A song is **loop-based** when its main loop covers at least ``LOOP_MIN`` (0.5) of its chord
changes. 0.4 / 0.6 / 0.75 are sensitivity checks.

**Minor key.** Share of songs whose estimated key (P06) is minor, overall and on the Hot 100.
For the comparison with Schellenberg & von Scheve (2012) we rebuild their sample: the 40
songs with the most chart points (Σ 101 − rank over the calendar year) for each year in their
five blocks, matched to our songs. Our mode estimate agrees with McGill's tonic-chord mode for
92.9% of songs (cross-validated), with unequal errors, so a misclassification-corrected share
(Rogan–Gladen) is reported alongside the raw one.

Usage: ``uv run python -m hs.models.loops``
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from hs.build.measures import canonical_loop
from hs.models.trends import YEAR_MAX, YEAR_MIN, ols_cluster
from hs.textnorm import norm, norm_title

SONGS = Path("data/processed/songs.parquet")
OUT = Path("data/processed/models")
LOOP_MIN = 0.5
LOOP_SENS = (0.4, 0.6, 0.75)

_TOKEN = re.compile(r"^(b|#)?(VII|VI|V|IV|III|II|I|vii|vi|v|iv|iii|ii|i)(°|ø|\+)?")
_DEG = {"I": 0, "II": 2, "III": 4, "IV": 5, "V": 7, "VI": 9, "VII": 11}
_NAME = {0: "I", 1: "bII", 2: "II", 3: "bIII", 4: "III", 5: "IV", 6: "#IV", 7: "V", 8: "bVI",
         9: "VI", 10: "bVII", 11: "VII"}  # fmt: skip

FAMILIES = {
    "I–V–vi–IV (axis)": canonical_loop(("I", "V", "vi", "IV")),
    "I–vi–IV–V (doo-wop)": canonical_loop(("I", "vi", "IV", "V")),
    "i–bVII–bVI–V (Andalusian)": canonical_loop(("vi", "V", "IV", "III")),  # relative major
}
MIXOLYDIAN = "I–bVII–IV (Mixolydian)"  # any 4-cycle using exactly I, bVII and IV
TWO_CHORD = "two-chord vamp"

# Schellenberg & von Scheve (2012), Table 2: % of year-end top-40 recordings in major mode
SVS_BLOCKS = [(1965, 1969), (1975, 1979), (1985, 1989), (1995, 1999), (2005, 2009)]
SVS_MAJOR = [85.0, 75.1, 78.0, 62.7, 42.5]


# ---------------------------------------------------------------------------- loops


def reduce_token(tok: str) -> str | None:
    """'V7' -> 'V', 'bVImaj7' -> 'bVI', 'I5' -> 'I', 'vii°' -> 'vii°'. Secondary chords
    (``V/V``) and unknown tokens are kept as they are (they never match a family)."""
    if "/" in tok:
        return tok
    m = _TOKEN.match(tok)
    if not m:
        return tok
    acc, num, q = m.group(1) or "", m.group(2), m.group(3) or ""
    return acc + num + ("°" if q in ("°", "ø") else "+" if q == "+" else "")


def to_relative_major(tok: str) -> str:
    """Renumber a minor-key numeral from the relative major (minor tonic = vi)."""
    m = _TOKEN.match(tok)
    if "/" in tok or not m:
        return tok
    acc, num, q = m.group(1) or "", m.group(2), m.group(3) or ""
    semis = (_DEG[num.upper()] + {"b": -1, "#": 1, "": 0}[acc] - 3) % 12
    name = _NAME[semis]
    acc2 = name[0] if name[0] in "b#" else ""
    core = name[len(acc2) :]
    return acc2 + (core.lower() if num.islower() else core) + q


def normalise_loop(loop: str | None, mode: str | None) -> tuple[str, ...] | None:
    if not loop:
        return None
    toks = [reduce_token(t) for t in loop.split()]
    if mode == "minor":
        toks = [to_relative_major(t) for t in toks]
    return canonical_loop(tuple(toks))


def family(loop: tuple[str, ...] | None) -> str:
    if loop is None:
        return "none"
    for name, pattern in FAMILIES.items():
        if loop == pattern:
            return name
    if set(loop) == {"I", "bVII", "IV"}:
        return MIXOLYDIAN
    if len(set(loop)) == 2:
        return TWO_CHORD
    return "other"


# ---------------------------------------------------------------------------- data


def load() -> pd.DataFrame:
    cols = ["id", "year", "artist_key", "genre_group", "loop", "loop_coverage", "est_mode",
            "key_low_conf", "hot100_key"]  # fmt: skip
    d = pd.read_parquet(SONGS, columns=cols)
    d = d[d["year"].between(YEAR_MIN, YEAR_MAX)].copy()
    d["year"] = d["year"].astype(int)
    d["decade"] = d["year"] // 10 * 10
    d["artist"] = d["artist_key"].fillna("song_" + d["id"].astype(str))
    norm_loops = {}
    for lp, md in set(zip(d["loop"], d["est_mode"], strict=True)):
        norm_loops[(lp, md)] = normalise_loop(lp, md)
    d["loop_norm"] = [norm_loops[(lp, md)] for lp, md in zip(d["loop"], d["est_mode"], strict=True)]
    d["loop_name"] = d["loop_norm"].map(lambda x: "–".join(x) if x else "")
    d["family"] = d["loop_norm"].map(family)
    d["loop_based"] = d["loop_coverage"] >= LOOP_MIN
    d["minor"] = d["est_mode"].eq("minor")
    return d


def share_by(d: pd.DataFrame, col: str, by: str = "decade") -> pd.DataFrame:
    """Share of songs with ``col`` True per group, with artist-clustered 95% CI."""
    levels = sorted(d[by].unique())
    X = (d[by].to_numpy()[:, None] == np.array(levels)[None, :]).astype(float)
    f = ols_cluster(d[col].astype(float).to_numpy(), X, d["artist"].to_numpy())
    se = np.sqrt(np.diag(f.cov))
    n = d.groupby(by).size().reindex(levels).to_numpy()
    return pd.DataFrame({by: levels, "share": f.beta, "lo": f.beta - 1.96 * se,
                         "hi": f.beta + 1.96 * se, "n": n})  # fmt: skip


# ---------------------------------------------------------------------------- minor key


def mode_error_rates() -> dict:
    """Cross-validated major/minor confusion on McGill songs with a clear mode (P06)."""
    e = pd.read_parquet("data/interim/mcgill_key_eval.parquet")
    c = e[e["mode"].isin(["major", "minor"])]
    tpr = float(((c["mode"] == "minor") & (c["est_mode"] == "minor")).sum()
                / (c["mode"] == "minor").sum())  # fmt: skip
    fpr = float(((c["mode"] == "major") & (c["est_mode"] == "minor")).sum()
                / (c["mode"] == "major").sum())  # fmt: skip
    return {"n": len(c), "agreement": float((c["mode"] == c["est_mode"]).mean()),
            "minor_recall": tpr, "major_called_minor": fpr,
            "true_minor_share": float((c["mode"] == "minor").mean()),
            "est_minor_share": float((c["est_mode"] == "minor").mean())}  # fmt: skip


def corrected(p_obs: np.ndarray, tpr: float, fpr: float) -> np.ndarray:
    """Rogan–Gladen: true share given observed share and classifier error rates."""
    return np.clip((np.asarray(p_obs) - fpr) / (tpr - fpr), 0, 1)


def year_end_top40() -> pd.DataFrame:
    """Approximate Billboard year-end top 40: most chart points (Σ 101 − rank) per year."""
    w = pd.read_parquet("data/interim/hot100_weekly.parquet")
    w["song_key"] = w["title"].map(norm_title) + "|" + w["artist"].map(norm)
    w["chart_year"] = w["chart_date"].dt.year
    pts = (101 - w["rank"].astype(int)).groupby([w["chart_year"], w["song_key"]]).sum()
    pts = pts.rename("points").reset_index()
    pts = pts.sort_values(["chart_year", "points"], ascending=[True, False])
    pts["ye_rank"] = pts.groupby("chart_year").cumcount() + 1
    return pts[pts["ye_rank"] <= 40]


def svs_comparison(d_all: pd.DataFrame, err: dict) -> pd.DataFrame:
    songs = pd.read_parquet(SONGS, columns=["hot100_key", "est_mode", "key_low_conf"])
    songs = songs.dropna(subset=["hot100_key"]).drop_duplicates("hot100_key")
    top = year_end_top40().merge(songs, left_on="song_key", right_on="hot100_key", how="left")
    rows = []
    for (a, b), maj in zip(SVS_BLOCKS, SVS_MAJOR, strict=True):
        t = top[top["chart_year"].between(a, b)]
        m = t.dropna(subset=["est_mode"])
        obs = float((m["est_mode"] == "minor").mean()) if len(m) else np.nan
        hc = m[~m["key_low_conf"].astype(bool)]
        obs_hc = float((hc["est_mode"] == "minor").mean()) if len(hc) else np.nan
        cat = d_all[d_all["year"].between(a, b)]
        rows.append({
            "block": f"{a}–{b}", "svs_minor_pct": round(100 - maj, 1),
            "top40_songs": len(t), "top40_matched": len(m),
            "ours_top40_minor_pct": 100 * obs,
            "ours_top40_minor_pct_corrected": 100 * float(corrected(obs, err["minor_recall"],
                                                                     err["major_called_minor"])),
            "ours_top40_minor_pct_highconf": 100 * obs_hc,
            "ours_all_songs_minor_pct": 100 * float(cat["minor"].mean()),
            "ours_hot100_minor_pct": 100 * float(cat[cat["hot100_key"].notna()]["minor"].mean()),
        })  # fmt: skip
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- run


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    res: dict = {}
    # loop-based share by decade, main threshold and sensitivity
    lb = {f"{t}": share_by(d.assign(_x=d["loop_coverage"] >= t), "_x") for t in
          (LOOP_MIN, *LOOP_SENS)}  # fmt: skip
    lb_tab = pd.concat([v.assign(threshold=float(k)) for k, v in lb.items()], ignore_index=True)
    # family shares by decade (share of all songs whose main loop is the family), loop-based
    fam_rows = []
    for fam in [*FAMILIES, MIXOLYDIAN, TWO_CHORD]:
        a = share_by(d.assign(_x=d["family"].eq(fam)), "_x").assign(family=fam, among="all")
        b = share_by(d.assign(_x=d["family"].eq(fam) & d["loop_based"]), "_x").assign(
            family=fam, among="loop_based_with_family"
        )
        fam_rows += [a, b]
    fam_tab = pd.concat(fam_rows, ignore_index=True)
    # top loops by decade (among loop-based songs)
    top = d[d["loop_based"]].groupby(["decade", "loop_name"]).size().rename("n").reset_index()
    top["share_of_decade"] = top["n"] / top["decade"].map(d.groupby("decade").size())
    top = top.sort_values(["decade", "n"], ascending=[True, False]).groupby("decade").head(10)
    # yearly series for figures
    yearly = d.groupby("year").agg(
        loop_based=("loop_based", "mean"), minor=("minor", "mean"), n=("id", "size")
    )
    for fam in [*FAMILIES, MIXOLYDIAN, TWO_CHORD]:
        yearly[fam] = d["family"].eq(fam).groupby(d["year"]).mean()
    yearly["minor_hot100"] = d[d["hot100_key"].notna()].groupby("year")["minor"].mean()
    yearly["minor_highconf"] = d[~d["key_low_conf"].astype(bool)].groupby("year")["minor"].mean()
    # minor key
    err = mode_error_rates()
    minor_dec = share_by(d, "minor")
    minor_dec["share_corrected"] = corrected(minor_dec["share"], err["minor_recall"],
                                             err["major_called_minor"])  # fmt: skip
    minor_hot = share_by(d[d["hot100_key"].notna()], "minor")
    minor_hc = share_by(d[~d["key_low_conf"].astype(bool)], "minor")
    svs = svs_comparison(d, err)

    lb_tab.to_parquet(OUT / "loops_loop_based.parquet", index=False)
    fam_tab.to_parquet(OUT / "loops_families.parquet", index=False)
    top.to_parquet(OUT / "loops_top_by_decade.parquet", index=False)
    yearly.reset_index().to_parquet(OUT / "loops_yearly.parquet", index=False)
    minor_tabs = pd.concat(
        [minor_dec.assign(sample="all"), minor_hot.assign(sample="hot100"),
         minor_hc.assign(sample="high_conf_keys")], ignore_index=True,
    )  # fmt: skip
    minor_tabs.to_parquet(OUT / "minor_by_decade.parquet", index=False)
    svs.to_parquet(OUT / "minor_svs_comparison.parquet", index=False)
    res["mode_error_rates"] = err
    res["family_counts"] = d["family"].value_counts().to_dict()
    (OUT / "loops_report.json").write_text(json.dumps(res, indent=2))

    pd.set_option("display.width", 220)
    print(lb_tab.pivot(index="decade", columns="threshold", values="share").round(3))
    print(fam_tab[fam_tab["among"] == "all"].pivot(index="decade", columns="family",
                                                   values="share").round(3))  # fmt: skip
    print(minor_tabs.pivot(index="decade", columns="sample", values="share").round(3))
    print(svs.round(1).to_string(index=False))
    print(json.dumps(err, indent=1))
    from hs.viz.loop_figures import make_all

    make_all()


if __name__ == "__main__":
    main()
