import numpy as np
import pandas as pd

from hs.models.trends import fe_within, ols_cluster, ri_fit


def _sim(seed=0, G=400, slope_between=-0.03, slope_within=-0.005):
    """Artists start in different years (cohorts) and drift a little over their careers."""
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(G):
        start = rng.uniform(1960, 2010)
        a = rng.normal(0, 0.5)
        for _ in range(rng.integers(1, 15)):
            yr = start + rng.uniform(0, 12)
            y = 2.5 + slope_between * (start - 1985) + slope_within * (yr - start) + a
            rows.append((g, yr, y + rng.normal(0, 0.8)))
    return pd.DataFrame(rows, columns=["g", "year", "y"])


def test_ri_fit_recovers_variances_and_a_common_slope():
    d = _sim(slope_between=-0.02, slope_within=-0.02)  # one slope for cohorts and careers
    X = np.column_stack([np.ones(len(d)), d["year"] - 1985])
    f = ri_fit(d["y"], X, d["g"])
    assert abs(f.beta[1] - (-0.02)) < 3 * np.sqrt(f.cov[1, 1]) + 1e-3
    assert 0.15 < f.sigma2_a < 0.40 and 0.55 < f.sigma2 < 0.75  # truth 0.25, 0.64


def test_within_vs_population_average_separate_cohort_from_career():
    d = _sim()
    X = np.column_stack([np.ones(len(d)), d["year"] - 1985])
    pa = ols_cluster(d["y"], X, d["g"])
    fe = fe_within(d["y"], X[:, 1:], d["g"])
    re = ri_fit(d["y"], X, d["g"])
    assert pa.beta[1] < -0.02  # dominated by the cohort slope (-0.03)
    assert abs(fe.beta[0] - (-0.005)) < 3 * np.sqrt(fe.cov[0, 0])  # career slope only
    assert pa.beta[1] < re.beta[1] < fe.beta[0]  # random intercept sits in between


def test_ri_fit_matches_ols_when_no_artist_variance():
    rng = np.random.default_rng(3)
    n = 2000
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    y = X @ [1.0, 0.5] + rng.normal(size=n)
    g = np.arange(n) // 2
    f = ri_fit(y, X, g)
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    assert np.allclose(f.beta, b, atol=0.02)
