"""P13: mixed-effects trend models of each measure on release year.

Model family (one per measure), all with a random intercept per artist:

- ``raw``:      y ~ spline(year, df=6)              (trend as observed)
- ``adjusted``: y ~ spline(year, df=6) + genre      (trend with genre mix held fixed)
- ``by_genre``: y ~ genre * spline(year, df=4)      (one curve per genre)

Splines are patsy natural cubic ``cr(..., constraints='center')``; centring keeps the basis from
duplicating the intercept.

Songs without an artist ID get their own singleton "artist". Years 1955–2022 (2023 is a
partial-year artefact; P12). ``unknown`` genre is its own level.

**Estimation.** statsmodels ``MixedLM`` did not converge on the genre models (tens of
thousands of artists), so we fit the same random-intercept model exactly with our own REML
(``ri_fit``). For a variance ratio λ = σ²_artist / σ², the GLS estimate only needs per-artist
sums, so REML is a 1-D optimisation over λ. Checked against statsmodels on the model it does
fit (``check``) and on simulated data (tests). Because it is fast, the main fit uses all songs;
two year-stratified subsamples (≤2,000 songs per year) check stability.

Outputs: ``data/processed/models/trends_*.parquet`` (predictions), ``docs/models/trends.md``
tables, figures in ``docs/models/figures/``.

Usage: ``uv run python -m hs.models.trends [check]``
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import patsy
from scipy.optimize import minimize_scalar

SONGS = Path("data/processed/songs.parquet")
OUT = Path("data/processed/models")
DOCS = Path("docs/models")
YEAR_MIN, YEAR_MAX = 1955, 2022
MEASURES = ["stm_w", "distinct_w", "loop_coverage", "nondiatonic_share",
            "nondiatonic_excl_borrowed", "extended_share", "conv_surprisal"]  # fmt: skip
FORMULAS = {
    "raw": "cr(year, df=6, constraints='center')",
    "adjusted": "cr(year, df=6, constraints='center') + C(genre, Treatment('pop'))",
    "by_genre": "C(genre, Treatment('pop')) * cr(year, df=4, constraints='center')",
}
HERO_GENRES = ["pop", "rock", "country", "r&b/soul", "alternative", "jazz"]
COMPARE = (1975, 2022)  # change reported between these years (EDA peak era -> end)
SUPPORT_MIN = 50  # a genre curve is shown only where its 5-year window has >= this many songs


# ---------------------------------------------------------------------------- estimation


@dataclass
class RIFit:
    beta: np.ndarray
    cov: np.ndarray  # covariance of beta
    sigma2: float  # residual variance
    sigma2_a: float  # artist variance
    names: list[str]
    n: int
    n_groups: int

    @property
    def icc(self) -> float:
        return self.sigma2_a / (self.sigma2_a + self.sigma2)


def ri_fit(y: np.ndarray, X: np.ndarray, groups: np.ndarray, names: list[str] | None = None,
           ) -> RIFit:  # fmt: skip
    """Exact REML fit of y = Xβ + a_g + e, a_g ~ N(0, σ²_a), e ~ N(0, σ²).

    Uses X*'X* = X'X − Σ_g n_g(1−γ_g) x̄_g x̄_g' with γ_g = 1/(1 + n_g λ) (quasi-demeaning), so
    each likelihood evaluation costs O(G p²) after one pass over the data.
    """
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    codes, _ = pd.factorize(groups)
    n, p = X.shape
    G = codes.max() + 1
    ng = np.bincount(codes, minlength=G).astype(float)
    Xbar = np.zeros((G, p))
    np.add.at(Xbar, codes, X)
    ybar = np.bincount(codes, weights=y, minlength=G)
    Xbar /= ng[:, None]
    ybar /= ng
    XtX, Xty, yty = X.T @ X, X.T @ y, y @ y

    def parts(lam: float):
        w = ng * (1 - 1 / (1 + ng * lam))  # n_g (1 − γ_g)
        A = XtX - (Xbar * w[:, None]).T @ Xbar
        b = Xty - (Xbar * w[:, None]).T @ ybar
        c = yty - (w * ybar) @ ybar
        beta = np.linalg.solve(A, b)
        rss = c - b @ beta
        return A, beta, rss

    def neg_reml(loglam: float) -> float:
        lam = np.exp(loglam)
        A, _, rss = parts(lam)
        _, logdet = np.linalg.slogdet(A)
        return (n - p) * np.log(rss) + np.log1p(ng * lam).sum() + logdet

    opt = minimize_scalar(neg_reml, bounds=(-12, 6), method="bounded",
                          options={"xatol": 1e-6})  # fmt: skip
    lam = float(np.exp(opt.x))
    A, beta, rss = parts(lam)
    sigma2 = rss / (n - p)
    cov = sigma2 * np.linalg.inv(A)
    return RIFit(beta, cov, sigma2, lam * sigma2, names or [f"x{i}" for i in range(p)], n, G)


def _cluster_cov(X: np.ndarray, e: np.ndarray, codes: np.ndarray, bread: np.ndarray,
                 extra_dof: int = 0) -> np.ndarray:  # fmt: skip
    """CR1 cluster-robust covariance: bread · Σ_g (X_g'e_g)(X_g'e_g)' · bread."""
    n, p = X.shape
    G = codes.max() + 1
    S = np.zeros((G, p))
    np.add.at(S, codes, X * e[:, None])
    adj = G / (G - 1) * (n - 1) / max(n - p - extra_dof, 1)
    return adj * bread @ (S.T @ S) @ bread


def ols_cluster(y: np.ndarray, X: np.ndarray, groups: np.ndarray,
                names: list[str] | None = None) -> RIFit:  # fmt: skip
    """Population-average trend: OLS with artist-clustered standard errors."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    codes, _ = pd.factorize(groups)
    bread = np.linalg.inv(X.T @ X)
    beta = bread @ (X.T @ y)
    e = y - X @ beta
    cov = _cluster_cov(X, e, codes, bread)
    n, p = X.shape
    return RIFit(beta, cov, float(e @ e / (n - p)), 0.0, names or [], n, int(codes.max() + 1))


def fe_within(y: np.ndarray, X: np.ndarray, groups: np.ndarray,
              names: list[str] | None = None) -> RIFit:  # fmt: skip
    """Within-artist trend: artist fixed effects (demeaning), artist-clustered SEs.

    ``X`` must not contain an intercept or artist-constant columns. Artists with one song
    contribute nothing.
    """
    y, X = np.asarray(y, float), np.asarray(X, float)
    codes, _ = pd.factorize(groups)
    G = codes.max() + 1
    ng = np.bincount(codes, minlength=G).astype(float)
    Xm = np.zeros((G, X.shape[1]))
    np.add.at(Xm, codes, X)
    Xm /= ng[:, None]
    ym = np.bincount(codes, weights=y, minlength=G) / ng
    Xd, yd = X - Xm[codes], y - ym[codes]
    bread = np.linalg.inv(Xd.T @ Xd)
    beta = bread @ (Xd.T @ yd)
    e = yd - Xd @ beta
    multi = int((ng > 1).sum())
    cov = _cluster_cov(Xd, e, codes, bread, extra_dof=multi)
    return RIFit(beta, cov, float(e @ e / max(len(y) - multi - X.shape[1], 1)), np.nan,
                 names or [], len(y), multi)  # fmt: skip


# ---------------------------------------------------------------------------- data


def load() -> pd.DataFrame:
    cols = ["id", "year", "artist_key", "genre_group", *MEASURES]
    d = pd.read_parquet(SONGS, columns=cols)
    d = d[d["year"].between(YEAR_MIN, YEAR_MAX)].copy()
    d["year"] = d["year"].astype(int)
    d["artist"] = d["artist_key"].fillna("song_" + d["id"].astype(str))
    d["genre"] = d["genre_group"].fillna("unknown").astype(str)
    return d


def stratified(d: pd.DataFrame, per_year: int = 2000, seed: int = 1) -> pd.DataFrame:
    return d.sample(frac=1, random_state=seed).groupby("year").head(per_year)


ESTIMATORS = {"re": ri_fit, "ols": ols_cluster, "fe": fe_within}


@dataclass
class Fitted:
    fit: RIFit
    design: patsy.DesignInfo
    no_intercept: bool = False  # fixed-effects fits identify shape only


def fit_model(d: pd.DataFrame, measure: str, kind: str, est: str = "re") -> Fitted:
    """kind: raw/adjusted/by_genre; est: re (random intercept), ols (population average,
    clustered SEs) or fe (within-artist; raw only)."""
    sub = d.dropna(subset=[measure])
    X = patsy.dmatrix(FORMULAS[kind], sub, return_type="dataframe")
    if est == "fe":
        if kind != "raw":
            raise ValueError("within-artist fits use the raw formula only")
        X = X.drop(columns="Intercept")
    f = ESTIMATORS[est](sub[measure].to_numpy(), X.to_numpy(), sub["artist"].to_numpy(),
                        list(X.columns))  # fmt: skip
    return Fitted(f, X.design_info if est != "fe" else _raw_design(sub), est == "fe")


def _raw_design(sub: pd.DataFrame) -> patsy.DesignInfo:
    return patsy.dmatrix(FORMULAS["raw"], sub.head(2000)).design_info


def _x(m: Fitted, frame: pd.DataFrame) -> np.ndarray:
    X = np.asarray(patsy.build_design_matrices([m.design], frame)[0])
    return X[:, 1:] if m.no_intercept else X


def predict(m: Fitted, years: np.ndarray, genre: str | None = None,
            mix: pd.Series | None = None) -> pd.DataFrame:  # fmt: skip
    """Fixed-effect prediction by year with 95% CI. ``mix`` averages over genres by share."""
    if mix is not None:
        X = sum(w * _x(m, pd.DataFrame({"year": years, "genre": g})) for g, w in mix.items())
    else:
        X = _x(m, pd.DataFrame({"year": years, "genre": genre or "pop"}))
    est = X @ m.fit.beta
    se = np.sqrt(np.einsum("ij,jk,ik->i", X, m.fit.cov, X))
    return pd.DataFrame({"year": years, "est": est, "lo": est - 1.96 * se, "hi": est + 1.96 * se})


def change(m: Fitted, a: int, b: int, genre: str | None = None,
           mix: pd.Series | None = None) -> tuple[float, float]:  # fmt: skip
    """Predicted change from year a to b, with its standard error."""

    def row(y: int) -> np.ndarray:
        if mix is not None:
            return sum(w * _x(m, pd.DataFrame({"year": [y], "genre": g}))[0]
                       for g, w in mix.items())  # fmt: skip
        return _x(m, pd.DataFrame({"year": [y], "genre": genre or "pop"}))[0]

    c = row(b) - row(a)
    return float(c @ m.fit.beta), float(np.sqrt(c @ m.fit.cov @ c))


# ---------------------------------------------------------------------------- run


MODELS = [  # (kind, estimator)
    ("raw", "ols"), ("adjusted", "ols"), ("by_genre", "ols"),
    ("raw", "re"), ("adjusted", "re"), ("by_genre", "re"),
    ("raw", "fe"),
]  # fmt: skip


def run_measure(d: pd.DataFrame, measure: str, mix: pd.Series) -> tuple[list, list, dict]:
    years = np.arange(YEAR_MIN, YEAR_MAX + 1)
    preds, rows = [], []
    sd = float(d[measure].std())
    genres = sorted(d["genre"].unique())
    fits = {(k, e): fit_model(d, measure, k, e) for k, e in MODELS}
    counts = d.groupby(["genre", "year"]).size().unstack(0).reindex(years).fillna(0)
    support = counts.rolling(5, center=True, min_periods=1).sum() >= SUPPORT_MIN
    anchor = None
    for (kind, est), m in fits.items():
        for g in genres if kind == "by_genre" else [None]:
            use_mix = mix if kind == "adjusted" else None
            p = predict(m, years, genre=g, mix=use_mix)
            if est == "fe":  # shape only: anchor to the population-average curve in 1975
                shift = anchor - p.loc[p["year"] == COMPARE[0], "est"].iloc[0]
                p[["est", "lo", "hi"]] += shift
            if (kind, est) == ("raw", "ols"):
                anchor = p.loc[p["year"] == COMPARE[0], "est"].iloc[0]
            a = COMPARE[0]
            if g is not None:  # no extrapolation outside the genre's data
                ok = support[g].to_numpy()
                p.loc[~ok, ["est", "lo", "hi"]] = np.nan
                a = int(max(COMPARE[0], years[ok].min())) if ok.any() else COMPARE[1]
            p = p.assign(measure=measure, model=f"{kind}_{est}", genre=g or "all")
            preds.append(p)
            dlt, se = change(m, a, COMPARE[1], genre=g, mix=use_mix)
            peak = int(p.loc[p["est"].idxmax(), "year"]) if p["est"].notna().any() else -1
            rows.append({"measure": measure, "model": f"{kind}_{est}", "genre": g or "all",
                         "from_year": a, "change": dlt, "se": se, "change_sd": dlt / sd,
                         "peak_year": peak,
                         "n_genre": int((d["genre"] == g).sum()) if g else len(d)})  # fmt: skip
    meta = {
        f"{k}_{e}": {"n": int(f.fit.n), "artists": int(f.fit.n_groups),
                     "sigma2": float(f.fit.sigma2), "sigma2_artist": float(f.fit.sigma2_a),
                     "icc": float(f.fit.icc) if e == "re" else None}
        for (k, e), f in fits.items()
    }  # fmt: skip
    return preds, rows, meta


def stability(d: pd.DataFrame, mix: pd.Series) -> pd.DataFrame:
    rows = []
    for label, data in [("full", d), ("strat_seed1", stratified(d, seed=1)),
                        ("strat_seed2", stratified(d, seed=2))]:  # fmt: skip
        for measure in MEASURES:
            for kind, est in [("raw", "ols"), ("adjusted", "ols"), ("raw", "re"),
                              ("adjusted", "re"), ("raw", "fe")]:  # fmt: skip
                m = fit_model(data, measure, kind, est)
                dlt, se = change(m, *COMPARE, mix=mix if kind == "adjusted" else None)
                rows.append({"sample": label, "n": m.fit.n, "measure": measure,
                             "model": f"{kind}_{est}", "change": dlt, "se": se})  # fmt: skip
    return pd.DataFrame(rows)


def check() -> None:
    """Compare ri_fit with statsmodels MixedLM on the model statsmodels can fit."""
    import statsmodels.formula.api as smf

    d = stratified(load(), seed=1)
    m = fit_model(d, "stm_w", "raw")
    r = smf.mixedlm("stm_w ~ " + FORMULAS["raw"], d, groups=d["artist"]).fit(method="lbfgs")
    years = np.arange(YEAR_MIN, YEAR_MAX + 1)
    ours = predict(m, years)["est"].to_numpy()
    theirs = r.predict(pd.DataFrame({"year": years}))
    out = {
        "max_abs_pred_diff": float(np.abs(ours - np.asarray(theirs)).max()),
        "max_abs_beta_diff": float(np.abs(m.fit.beta - r.fe_params.to_numpy()).max()),
        "max_abs_se_diff": float(np.abs(np.sqrt(np.diag(m.fit.cov)) - r.bse_fe.to_numpy()).max()),
        "sigma2": [m.fit.sigma2, float(r.scale)],
        "sigma2_artist": [m.fit.sigma2_a, float(r.cov_re.iloc[0, 0])],
        "statsmodels_converged": bool(r.converged),
    }
    print(json.dumps(out, indent=2))
    (DOCS / "ri_fit_check.json").write_text(json.dumps(out, indent=2))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    d = load()
    mix = d["genre"].value_counts(normalize=True)  # whole-window genre mix
    preds, rows, meta = [], [], {}
    for measure in MEASURES:
        p, r, mt = run_measure(d, measure, mix)
        preds += p
        rows += r
        meta[measure] = mt
        print(measure, "ICC", round(mt["raw_re"]["icc"], 3), flush=True)
    pred = pd.concat(preds, ignore_index=True)
    summ = pd.DataFrame(rows)
    pred.to_parquet(OUT / "trends_pred.parquet", index=False)
    summ.to_parquet(OUT / "trends_summary.parquet", index=False)
    (OUT / "trends_meta.json").write_text(json.dumps(meta, indent=2))
    stab = stability(d, mix)
    stab.to_parquet(OUT / "trends_stability.parquet", index=False)
    print(stab.pivot_table(index=["measure", "model"], columns="sample", values="change").round(3))
    from hs.viz.trend_figures import make_all

    make_all(pred, summ)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        DOCS.mkdir(parents=True, exist_ok=True)
        check()
    else:
        main()
