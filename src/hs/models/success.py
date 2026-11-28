"""P17: is harmonic complexity related to chart success?

**A. Among charted songs** (headline). Hot 100-matched songs debuting 1958–2022, one tab per
chart entry. Outcomes, all "higher = more successful":

- ``log_weeks``: log weeks on the chart (headline outcome)
- ``top10``:     peaked in the top 10 (linear probability)
- ``peak``:      −log(peak position); +0.69 = twice as high (e.g. #40 → #20)

Each complexity measure is standardised over the charted songs (1 SD), one model per measure:

- ``across``:  y ~ z + debut-year FE + genre FE + log(n_changes)      OLS, artist-clustered SEs
- ``within``:  same, plus artist fixed effects (genre is artist-constant, so absorbed): do an
               artist's own more complex hits do better or worse?
- ``no_length``: ``across`` without the length control
- ``era``:     ``across`` with z interacted with the debut era

Debut-year fixed effects compare each hit only with hits from the same chart year, which also
absorbs Billboard's rule changes (SoundScan 1991, recurrent rules, streaming 2012).

**Shape.** Adjusted means by complexity decile, and Simonsohn's (2018) two-lines test for an
inverted U: breakpoint at the maximum of a fitted spline (within the 5th–95th percentile); a
U-shape needs a significant positive slope below it *and* a significant negative slope above.

**B. Which songs chart** (exploratory). All titled songs (release year 1958–2022) by artists
with at least one matched Hot 100 hit: P(on the Hot 100) ~ z + release-year FE + log(n_changes)
+ artist FE. Which non-hits get tabbed depends partly on popularity, so this is descriptive.

Outputs: ``data/processed/models/success_*.parquet``; figures in ``docs/models/figures/``.

Usage: ``uv run python -m hs.models.success``
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import patsy

from hs.models.trends import MEASURES, fe_within, ols_cluster

SONGS = Path("data/processed/songs.parquet")
OUT = Path("data/processed/models")
Y0, Y1 = 1958, 2022
OUTCOMES = ["log_weeks", "top10", "peak"]
ERAS = [(1958, 1974), (1975, 1989), (1990, 2004), (2005, 2022)]
HEADLINE = "stm_w"


# ---------------------------------------------------------------------------- data


def charted(s: pd.DataFrame | None = None, y1: int = Y1) -> pd.DataFrame:
    if s is None:
        s = pd.read_parquet(SONGS)
    h = s[s["on_hot100"].fillna(False).astype(bool)].copy()
    h["debut_year"] = h["hot100_first_date"].dt.year
    h = h[h["debut_year"].between(Y0, y1)]
    # one tab per chart entry (the longest)
    h = h.sort_values("n_changes", ascending=False).drop_duplicates("hot100_key")
    h["log_weeks"] = np.log(h["hot100_weeks"].astype(float))
    h["top10"] = (h["hot100_peak"] <= 10).astype(float)
    h["peak"] = -np.log(h["hot100_peak"].astype(float))
    h["log_len"] = np.log(h["n_changes"].astype(float))
    h["genre"] = h["genre_group"].fillna("unknown")
    h["era"] = pd.cut(h["debut_year"], [a - 1 for a, _ in ERAS] + [ERAS[-1][1]],
                      labels=[f"{a}–{b}" for a, b in ERAS])  # fmt: skip
    return h.reset_index(drop=True)


def zscore(x: pd.Series) -> pd.Series:
    return (x - x.mean()) / x.std(ddof=1)


def _controls(d: pd.DataFrame, year: str, genre: bool, length: bool) -> pd.DataFrame:
    parts = [pd.get_dummies(d[year].astype(int), prefix="y", drop_first=True, dtype=float)]
    if genre:
        parts.append(pd.get_dummies(d["genre"], prefix="g", drop_first=True, dtype=float))
    if length:
        parts.append(d[["log_len"]])
    return pd.concat(parts, axis=1)


def _coef(f, j: int = 0) -> tuple[float, float]:
    return float(f.beta[j]), float(np.sqrt(f.cov[j, j]))


# ---------------------------------------------------------------------------- A: among hits


def fit(d: pd.DataFrame, y: str, x: str, spec: str, year: str = "debut_year") -> dict:
    z = zscore(d[x]).to_numpy()[:, None]
    yy = d[y].to_numpy(float)
    g = d["artist_key"].to_numpy()
    if spec == "within":
        C = _controls(d, year, genre=False, length=True).to_numpy()
        f = fe_within(yy, np.hstack([z, C]), g)
    else:
        C = _controls(d, year, genre=True, length=spec != "no_length").to_numpy()
        f = ols_cluster(yy, np.hstack([z, np.ones((len(d), 1)), C]), g)
    b, se = _coef(f)
    return {"outcome": y, "measure": x, "spec": spec, "beta": b, "se": se,
            "lo": b - 1.96 * se, "hi": b + 1.96 * se, "n": len(d),
            "n_artists": int(f.n_groups)}  # fmt: skip


def fit_era(d: pd.DataFrame, y: str, x: str, spec: str = "across") -> list[dict]:
    """z × debut era. ``spec``: ``across`` (year + genre FE), ``genre_x_era`` (genre FE allowed
    to differ by era) or ``within`` (artist FE + year FE)."""
    z = zscore(d[x]).to_numpy()
    E = pd.get_dummies(d["era"], dtype=float)
    Z = E.to_numpy() * z[:, None]
    yy, g = d[y].to_numpy(float), d["artist_key"].to_numpy()
    if spec == "within":
        C = _controls(d, "debut_year", genre=False, length=True).to_numpy()
        f = fe_within(yy, np.hstack([Z, C]), g)
    else:
        C = _controls(d, "debut_year", genre=spec == "across", length=True)
        if spec == "genre_x_era":
            # genre dummies within each era, pop as the reference in every era (the era
            # levels themselves are already spanned by the year dummies)
            ge = pd.get_dummies(d["genre"] + "|" + d["era"].astype(str), dtype=float)
            ge = ge.loc[:, ~ge.columns.str.startswith("pop|")]
            C = pd.concat([C, ge], axis=1)
        X = np.hstack([Z, np.ones((len(d), 1)), C.to_numpy()])
        # drop all-zero dummy columns (genre × era cells with no songs cannot occur, but be safe)
        X = X[:, np.abs(X).sum(axis=0) > 0]
        f = ols_cluster(yy, X, g)
    rows = []
    for j, era in enumerate(E.columns):
        b, se = _coef(f, j)
        rows.append({"outcome": y, "measure": x, "spec": spec, "era": str(era), "beta": b,
                     "se": se, "n": int(E[era].sum())})  # fmt: skip
    return rows


def deciles(d: pd.DataFrame, y: str, x: str) -> pd.DataFrame:
    """Adjusted outcome mean per complexity decile (controls held at their sample mean)."""
    q = pd.qcut(d[x].rank(method="first"), 10, labels=False)
    D = pd.get_dummies(q, dtype=float).to_numpy()
    C = _controls(d, "debut_year", genre=True, length=True)
    C = (C - C.mean()).to_numpy()
    f = ols_cluster(d[y].to_numpy(float), np.hstack([D, C]), d["artist_key"].to_numpy())
    mid = d.groupby(q)[x].median().to_numpy()
    se = np.sqrt(np.diag(f.cov)[:10])
    return pd.DataFrame({"outcome": y, "measure": x, "decile": np.arange(1, 11), "x_median": mid,
                         "est": f.beta[:10], "lo": f.beta[:10] - 1.96 * se,
                         "hi": f.beta[:10] + 1.96 * se})  # fmt: skip


def _keep_both_sides(z: np.ndarray, xc: float, min_share: float = 0.05) -> float:
    """Move the breakpoint so at least ``min_share`` of songs fall strictly below it and on or
    above it (zero-heavy measures have many ties at their minimum)."""
    v = np.unique(z)
    below = np.array([(z < u).mean() for u in v])
    # the lower segment also needs spread, not just a pile of ties at the minimum
    spread = np.array([((z > v[0]) & (z < u)).mean() for u in v])
    ok = v[(below >= min_share) & (below <= 1 - min_share) & (spread >= min_share / 2)]
    if len(ok) == 0:
        raise ValueError("no breakpoint leaves enough songs on both sides")
    return float(ok[np.argmin(np.abs(ok - xc))])


def two_lines(d: pd.DataFrame, y: str, x: str) -> dict:
    """Simonsohn two-lines test with the breakpoint at the fitted spline's maximum."""
    z = zscore(d[x])
    C = _controls(d, "debut_year", genre=True, length=True)
    C = C - C.mean()
    frame = pd.DataFrame({"z": z})
    # inner knots from the distinct values, so zero-heavy measures don't get duplicate knots
    uz = np.unique(z)
    knots = tuple(np.quantile(uz, [0.25, 0.5, 0.75]))
    S = patsy.dmatrix(f"cr(z, knots={knots}, constraints='center') - 1", frame,
                      return_type="dataframe")  # fmt: skip
    g = d["artist_key"].to_numpy()
    yy = d[y].to_numpy(float)
    f = ols_cluster(yy, np.hstack([np.ones((len(d), 1)), S.to_numpy(), C.to_numpy()]), g)
    lo_q, hi_q = z.quantile([0.05, 0.95])
    grid = np.linspace(lo_q, hi_q, 201)
    G = np.asarray(patsy.build_design_matrices([S.design_info], pd.DataFrame({"z": grid}))[0])
    curve = G @ f.beta[1 : 1 + G.shape[1]]
    xc = float(grid[int(np.argmax(curve))])
    interior = lo_q < xc < hi_q
    if not interior:  # monotone fit: test around the median instead
        xc = float(z.median())
    xc = _keep_both_sides(z.to_numpy(), xc)
    lo_seg = np.where(z < xc, z - xc, 0.0)
    hi_seg = np.where(z >= xc, z - xc, 0.0)
    X = np.column_stack([lo_seg, hi_seg, (z >= xc).astype(float), np.ones(len(d)), C])
    f2 = ols_cluster(yy, X, g)
    (b1, s1), (b2, s2) = _coef(f2, 0), _coef(f2, 1)
    u = interior and b1 / s1 > 1.96 and b2 / s2 < -1.96
    return {"outcome": y, "measure": x, "break_z": xc, "interior_max": bool(interior),
            "slope_below": b1, "se_below": s1, "slope_above": b2, "se_above": s2,
            "inverted_u": bool(u)}  # fmt: skip


# ---------------------------------------------------------------------------- B: which songs chart


def artist_pool(s: pd.DataFrame | None = None) -> pd.DataFrame:
    if s is None:
        s = pd.read_parquet(SONGS)
    hit = s["on_hot100"].fillna(False).astype(bool)
    artists = set(s.loc[hit, "artist_key"].dropna())
    a = s[s["artist_key"].isin(artists) & s["year"].between(Y0, Y1) & s["track_title"].notna()]
    a = a.copy()
    a["charted"] = a["on_hot100"].fillna(False).astype(float)
    a["log_len"] = np.log(a["n_changes"].astype(float))
    a["genre"] = a["genre_group"].fillna("unknown")
    return a.reset_index(drop=True)


def fit_pool(a: pd.DataFrame, x: str) -> dict:
    r = fit(a, "charted", x, "within", year="year")
    return {**r, "base_rate": float(a["charted"].mean())}


# ---------------------------------------------------------------------------- main


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    s = pd.read_parquet(SONGS)
    h = charted(s)
    coefs = [fit(h, y, x, sp) for y in OUTCOMES for x in MEASURES
             for sp in ("across", "within", "no_length")]  # fmt: skip
    coefs = pd.DataFrame(coefs)
    coefs.to_parquet(OUT / "success_coefs.parquet", index=False)
    era = pd.DataFrame([r for y in OUTCOMES for x in MEASURES
                        for sp in ("across", "genre_x_era", "within")
                        for r in fit_era(h, y, x, sp)])  # fmt: skip
    era.to_parquet(OUT / "success_era.parquet", index=False)
    dec = pd.concat([deciles(h, y, x) for y in OUTCOMES for x in MEASURES], ignore_index=True)
    dec.to_parquet(OUT / "success_deciles.parquet", index=False)
    tl = pd.DataFrame([two_lines(h, y, x) for y in OUTCOMES for x in MEASURES])
    tl.to_parquet(OUT / "success_two_lines.parquet", index=False)
    a = artist_pool(s)
    pool = pd.DataFrame([fit_pool(a, x) for x in MEASURES])
    pool.to_parquet(OUT / "success_pool.parquet", index=False)
    sd = h[MEASURES].std().rename("sd_charted").reset_index().rename(columns={"index": "measure"})
    sd.to_parquet(OUT / "success_sd.parquet", index=False)
    pd.set_option("display.width", 220)
    print(f"charted songs: {len(h)}, artists {h['artist_key'].nunique()}; pool {len(a)}")
    print(coefs.pivot_table(index="measure", columns=["outcome", "spec"], values="beta").round(3))
    print(coefs.pivot_table(index="measure", columns=["outcome", "spec"], values="se").round(3))
    lw = era[(era["outcome"] == "log_weeks") & (era["spec"] == "across")]
    print(lw.pivot(index="measure", columns="era", values="beta").round(3))
    print(tl.round(3).to_string())
    print(pool.round(4).to_string())
    from hs.viz.success_figures import make_all

    make_all()


if __name__ == "__main__":
    main()
