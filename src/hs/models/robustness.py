"""P18: do the headline results survive alternative samples, measures and weights?

Three headline claims, each re-estimated under every check:

- **A. Trend:** change in ``stm_w`` 1975→2022, population-average spline (P13 ``raw_ols``).
- **B. Within genres:** share of the 1970s→2020s ``stm_w`` change that is within-genre change
  (P14 shift-share), with a Poisson artist bootstrap.
- **C. Success:** ``stm_w`` (per SD) on log weeks on the Hot 100, all hits, debut-year + genre
  FE + length (P17 ``across``).

A claim **survives** a check when it keeps its sign, its 95% CI excludes zero, and its estimate
is within ±50% of the headline value.

Checks:

- ``no_date_uncertain``: drop songs whose release date may be a reissue (P09 flag)
- ``no_low_conf_key``: drop songs with a low-confidence key (P06 flag)
- ``verse_only`` / ``chorus_only``: measures recomputed from verse (chorus) sections only, for
  songs with ≥8 chord changes in them; ``*_same_songs`` re-runs the whole-song measure on the
  same songs, to separate the measure change from the sample change
- ``with_short``: add back songs with <8 chord changes (P10 filter)
- ``no_covers``: drop every song flagged as a possible cover (the broad P10 title flag)
- ``hot100_only``: songs matched to the Hot 100 only
- ``hot100_weeks_weighted``: Hot 100 songs weighted by weeks on the chart
- ``with_2023``: include the partial year 2023 (change still reported 1975→2022)
- ``length``: trend with a log(chord changes) control; success *without* the length control

Plus two-part models for the zero-heavy share measures (P(any) and mean when present), and the
1975→2022 change of all seven measures under every check.

Usage: ``uv run python -m hs.models.robustness [sections]`` (``sections`` rebuilds the cached
verse/chorus measures, about 2 min).
"""

from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import patsy

from hs.build.measures import song_measures
from hs.build.parse_chords import parse_chordonomicon
from hs.models import success
from hs.models.decomposition import shift_share
from hs.models.trends import FORMULAS, MEASURES, ols_cluster

SONGS = Path("data/processed/songs.parquet")
INTERIM = Path("data/interim")
SECTIONS = INTERIM / "measures_sections.parquet"
OUT = Path("data/processed/models")
Y0, Y1 = 1955, 2022
A, B = 1975, 2022
DEC0, DEC1 = 1970, 2020
N_BOOT = 100
ZERO_HEAVY = ["nondiatonic_share", "nondiatonic_excl_borrowed", "extended_share"]
TOLERANCE = 0.5


# ---------------------------------------------------------------------------- section measures


def section_tokens(roman: str, cats: str, chords: str, section: str):
    """Numerals, categories and extended flags for the chords inside ``<section>`` tags."""
    rn, cc, ext = [], [], []
    cur, k = None, 0
    for r, ch in zip(roman.split(), chords.split(), strict=True):
        if r[0] == "<":
            cur = r[1:-1]
            continue
        if cur == section:
            rn.append(r)
            cc.append(cats[k])
            c = parse_chordonomicon(ch)
            if c is not None:
                ext.append(c.is_extended)
        k += 1
    return rn, "".join(cc), ext


def _section_row(args):
    sid, roman, cats, chords = args
    out = {"id": sid}
    for sec in ("verse", "chorus"):
        rn, cc, ext = section_tokens(roman, cats, chords, sec)
        if not rn:
            continue
        m = song_measures(rn, cc, ext)
        if m["n_changes"] < 8:
            continue
        for y in ["n_changes", *[x for x in MEASURES if x != "conv_surprisal"]]:
            out[f"{sec}_{y}"] = m[y]
    return out


def build_sections(processes: int = 8) -> pd.DataFrame:
    ids = pd.read_parquet(SONGS, columns=["id"])["id"]
    rom = pd.read_parquet(INTERIM / "chordonomicon_roman.parquet")
    src = pd.read_parquet(INTERIM / "chordonomicon.parquet", columns=["id", "chords"])
    df = rom[rom["id"].isin(ids)].merge(src, on="id")
    has = df["roman"].str.contains("<verse>|<chorus>", regex=True)
    df = df[has]
    with Pool(processes) as pool:
        rows = pool.map(_section_row, zip(df["id"], df["roman"], df["categories"], df["chords"],
                                          strict=True), chunksize=2000)  # fmt: skip
    out = pd.DataFrame(rows)
    out.to_parquet(SECTIONS, index=False)
    return out


# ---------------------------------------------------------------------------- data


def load_songs() -> pd.DataFrame:
    s = pd.read_parquet(SONGS)
    s["artist"] = s["artist_key"].fillna("song_" + s["id"].astype(str))
    s["genre"] = s["genre_group"].fillna("unknown").astype(str)
    s["w"] = 1.0
    return s


def short_songs() -> pd.DataFrame:
    """Songs dropped by the P10 <8-changes filter, with the metadata the models need."""
    f = pd.read_parquet(INTERIM / "songs_filtered.parquet")
    f = f[f["drop_reason"] == "short"][["id", "artist_key", "genre_group", "is_cover"]]
    meta = pd.read_parquet(INTERIM / "song_meta.parquet", columns=["id", "year_corrected"])
    ms = pd.read_parquet(INTERIM / "measures_chordonomicon.parquet",
                         columns=["id", "n_changes", *MEASURES])  # fmt: skip
    d = f.merge(meta, on="id").merge(ms, on="id")
    d = d.rename(columns={"year_corrected": "year"})
    d["artist"] = d["artist_key"].fillna("song_" + d["id"].astype(str))
    d["genre"] = d["genre_group"].fillna("unknown").astype(str)
    d["w"] = 1.0
    return d


def with_section(s: pd.DataFrame, sec: pd.DataFrame, which: str, same_songs: bool) -> pd.DataFrame:
    cols = [c for c in sec.columns if c.startswith(which + "_")]
    x = s.merge(sec[["id", *cols]], on="id", how="inner")
    x = x[x[f"{which}_stm_w"].notna()]
    if not same_songs:
        for c in cols:
            x[c[len(which) + 1 :]] = x[c]
    return x.drop(columns=cols)


def window(d: pd.DataFrame, y1: int = Y1) -> pd.DataFrame:
    d = d[d["year"].between(Y0, y1)].copy()
    d["year"] = d["year"].astype(int)
    d["decade"] = d["year"] // 10 * 10
    return d


# ---------------------------------------------------------------------------- claims


def trend_change(d: pd.DataFrame, y: str = "stm_w", length: bool = False,
                 a: int = A, b: int = B) -> tuple[float, float]:  # fmt: skip
    d = d.dropna(subset=[y])
    f = FORMULAS["raw"] + (" + np.log(n_changes)" if length else "")
    X = patsy.dmatrix(f, d, return_type="dataframe")
    sw = np.sqrt(d["w"].to_numpy(float))
    fit = ols_cluster(d[y].to_numpy(float) * sw, X.to_numpy() * sw[:, None], d["artist"].to_numpy())
    G = np.asarray(patsy.build_design_matrices(
        [X.design_info], pd.DataFrame({"year": [a, b], "n_changes": [20, 20]}))[0])  # fmt: skip
    c = G[1] - G[0]
    return float(c @ fit.beta), float(np.sqrt(c @ fit.cov @ c))


def _within_share(d: pd.DataFrame, w: np.ndarray, y: str) -> tuple[float, float]:
    x = d.assign(_w=w, _s=w * d[y].to_numpy())
    cells = x.groupby(["decade", "genre"])[["_w", "_s"]].sum()
    cells = cells.rename(columns={"_w": "n", "_s": "s"})
    r = shift_share(cells, DEC0, DEC1)
    return r["within"] / r["total"], r["total"]


def within_genre(d: pd.DataFrame, y: str = "stm_w", n_boot: int = N_BOOT,
                 seed: int = 0) -> dict:  # fmt: skip
    d = d.dropna(subset=[y])
    d = d[d["decade"].isin([DEC0, DEC1])]
    w0 = d["w"].to_numpy(float)
    share, total = _within_share(d, w0, y)
    rng = np.random.default_rng(seed)
    codes, _ = pd.factorize(d["artist"])
    boot = [_within_share(d, w0 * rng.poisson(1.0, codes.max() + 1)[codes], y)[0]
            for _ in range(n_boot)]  # fmt: skip
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"est": share, "lo": float(lo), "hi": float(hi), "total": total}


def success_effect(s: pd.DataFrame, spec: str = "across", y1: int = success.Y1) -> dict:
    h = success.charted(s, y1=y1).dropna(subset=["stm_w"])
    r = success.fit(h, "log_weeks", "stm_w", spec)
    return {"est": r["beta"], "lo": r["lo"], "hi": r["hi"], "n": r["n"]}


def survives(est: float, lo: float, hi: float, ref: float) -> bool:
    return verdict(est, lo, hi, ref) == "survives"


def verdict(est: float, lo: float, hi: float, ref: float) -> str:
    """``survives``; ``stronger``/``weaker`` (same sign, CI excludes zero, size outside ±50%);
    or ``fails`` (sign flips or CI includes zero)."""
    if np.sign(est) != np.sign(ref) or not (lo > 0 or hi < 0):
        return "fails"
    if abs(est - ref) <= TOLERANCE * abs(ref):
        return "survives"
    return "stronger" if abs(est) > abs(ref) else "weaker"


# ---------------------------------------------------------------------------- verse vs chorus


def section_overlap(roman: str) -> tuple[float, float]:
    """Jaccard overlap of verse and chorus chord sets, and whether they are identical."""
    sets: dict[str, set] = {"verse": set(), "chorus": set()}
    cur = None
    for tok in roman.split():
        if tok[0] == "<":
            cur = tok[1:-1]
        elif cur in sets:
            sets[cur].add(tok)
    v, c = sets["verse"], sets["chorus"]
    if not v or not c:
        return float("nan"), float("nan")
    return len(v & c) / len(v | c), float(v == c)


def verse_chorus(s: pd.DataFrame) -> pd.DataFrame:
    """Decade means (artist-clustered 95% CI) of verse–chorus chord overlap."""
    d = window(s)
    rom = pd.read_parquet(INTERIM / "chordonomicon_roman.parquet")
    rom = rom[rom["id"].isin(d["id"])]
    ov = [section_overlap(r) for r in rom["roman"]]
    rom = rom.assign(jaccard=[a for a, _ in ov], same_chords=[b for _, b in ov])
    x = rom.dropna(subset=["jaccard"])[["id", "jaccard", "same_chords"]]
    x = x.merge(d[["id", "decade", "artist"]], on="id")
    D = pd.get_dummies(x["decade"], dtype=float)
    rows = []
    for y in ["jaccard", "same_chords"]:
        f = ols_cluster(x[y].to_numpy(float), D.to_numpy(), x["artist"].to_numpy())
        se = np.sqrt(np.diag(f.cov))
        for j, dec in enumerate(D.columns):
            rows.append({"measure": y, "decade": int(dec), "est": f.beta[j],
                         "lo": f.beta[j] - 1.96 * se[j], "hi": f.beta[j] + 1.96 * se[j],
                         "n": int(D[dec].sum())})  # fmt: skip
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- checks


def checks(s: pd.DataFrame, sec: pd.DataFrame, short: pd.DataFrame) -> dict:
    """name -> (trend/decomposition sample, success sample or None, options)."""
    hot = s["on_hot100"].fillna(False).astype(bool)
    hw = s[hot].assign(w=s.loc[hot, "hot100_weeks"].astype(float))
    du = s["date_uncertain"].fillna(False).astype(bool)
    kl = s["key_low_conf"].fillna(False).astype(bool)
    cov = s["is_cover"].fillna(False).astype(bool)
    return {
        "baseline": (s, s, {}),
        "no_date_uncertain": (s[~du], s[~du], {}),
        "no_low_conf_key": (s[~kl], s[~kl], {}),
        "verse_only": (with_section(s, sec, "verse", False),
                       with_section(s, sec, "verse", False), {}),
        "verse_same_songs": (with_section(s, sec, "verse", True),
                             with_section(s, sec, "verse", True), {}),
        "chorus_only": (with_section(s, sec, "chorus", False),
                        with_section(s, sec, "chorus", False), {}),
        "chorus_same_songs": (with_section(s, sec, "chorus", True),
                              with_section(s, sec, "chorus", True), {}),
        "with_short": (pd.concat([s, short], ignore_index=True), None, {}),
        "no_covers": (s[~cov], s[~cov], {}),
        "hot100_only": (s[hot], None, {}),
        "hot100_weeks_weighted": (hw, None, {}),
        "with_2023": (s, s, {"y1": 2023}),
        "length": (s, s, {"length": True}),
    }  # fmt: skip


def run(n_boot: int = N_BOOT) -> tuple[pd.DataFrame, pd.DataFrame]:
    s = load_songs()
    sec = pd.read_parquet(SECTIONS)
    short = short_songs()
    rows, allm = [], []
    for name, (d, h, opt) in checks(s, sec, short).items():
        y1 = opt.get("y1", Y1)
        dw = window(d, y1)
        est, se = trend_change(dw, length=opt.get("length", False))
        rows.append({"check": name, "claim": "A_trend", "est": est, "lo": est - 1.96 * se,
                     "hi": est + 1.96 * se, "n": int(dw["stm_w"].notna().sum())})  # fmt: skip
        wg = within_genre(dw, n_boot=n_boot)
        rows.append({"check": name, "claim": "B_within_genre", "est": wg["est"], "lo": wg["lo"],
                     "hi": wg["hi"], "n": int(dw["decade"].isin([DEC0, DEC1]).sum())})  # fmt: skip
        if h is not None:
            spec = "no_length" if opt.get("length") else "across"
            r = success_effect(h, spec, y1=min(y1, 2023))
            rows.append({"check": name, "claim": "C_success", **r})
        for y in MEASURES:
            if dw[y].notna().sum() < 1000:
                continue
            e, se = trend_change(dw, y, length=opt.get("length", False))
            sd = float(dw[y].std())
            allm.append({"check": name, "measure": y, "change": e, "se": se, "sd": sd,
                         "change_sd": e / sd})  # fmt: skip
        print(f"  {name}: done", flush=True)
    r = pd.DataFrame(rows)
    ref = r[r["check"] == "baseline"].set_index("claim")["est"]
    r["verdict"] = [
        verdict(e, lo, hi, ref[c])
        for e, lo, hi, c in zip(r["est"], r["lo"], r["hi"], r["claim"], strict=True)
    ]
    r["survives"] = r["verdict"] == "survives"
    r["vs_baseline"] = r["est"] / r["claim"].map(ref)  # fmt: skip
    return r, pd.DataFrame(allm)


def two_part(s: pd.DataFrame) -> pd.DataFrame:
    d = window(s)
    rows = []
    for y in ZERO_HEAVY:
        x = d.dropna(subset=[y]).copy()
        x["_any"] = (x[y] > 0).astype(float)
        m_all = trend_change(x, y)
        m_any = trend_change(x, "_any")
        m_pos = trend_change(x[x[y] > 0], y)
        p0 = float(x.loc[x["year"].between(A - 2, A + 2), "_any"].mean())
        rows.append({"measure": y, "share_zero": float(1 - x["_any"].mean()),
                     "mean_change": m_all[0], "mean_ci": 1.96 * m_all[1],
                     "any_change": m_any[0], "any_ci": 1.96 * m_any[1], "p_any_1975": p0,
                     "pos_change": m_pos[0], "pos_ci": 1.96 * m_pos[1]})  # fmt: skip
    return pd.DataFrame(rows)


def main() -> None:
    if "sections" in sys.argv[1:] or not SECTIONS.exists():
        sec = build_sections()
        print(f"section measures: {len(sec)} songs")
    OUT.mkdir(parents=True, exist_ok=True)
    r, allm = run()
    r.to_parquet(OUT / "robustness_claims.parquet", index=False)
    allm.to_parquet(OUT / "robustness_measures.parquet", index=False)
    tp = two_part(load_songs())
    tp.to_parquet(OUT / "robustness_two_part.parquet", index=False)
    vc = verse_chorus(load_songs())
    vc.to_parquet(OUT / "robustness_verse_chorus.parquet", index=False)
    print(vc.round(3).to_string())
    pd.set_option("display.width", 220)
    print(r.round(3).to_string())
    print(allm.pivot(index="check", columns="measure", values="change_sd").round(2).to_string())
    print(tp.round(3).to_string())
    from hs.viz.robustness_figures import make_all

    make_all()


if __name__ == "__main__":
    main()
