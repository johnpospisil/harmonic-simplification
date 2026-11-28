import numpy as np
import pandas as pd
import pytest

from hs.models import success as S


def _sim(n_art=300, per=5, beta=-0.2, quad=0.0, art_sd=0.0, seed=0):
    rng = np.random.default_rng(seed)
    art = np.repeat(np.arange(n_art), per)
    n = len(art)
    a = rng.normal(0, art_sd, n_art)
    x = rng.normal(0, 1, n) + (a[art] if art_sd else 0)
    year = rng.integers(1960, 2020, n)
    y = beta * x + quad * x**2 + 0.01 * (year - 1990) + rng.normal(0, 0.5, n)
    if art_sd:
        y = y + 3 * a[art]  # stars: higher complexity and more success across artists
    d = pd.DataFrame(
        {
            "x": x,
            "y": y,
            "debut_year": year,
            "artist_key": art.astype(str),
            "genre": rng.choice(["pop", "rock"], n),
            "log_len": rng.normal(3, 0.3, n),
        }
    )
    d["era"] = pd.cut(d["debut_year"], [1957, 1974, 1989, 2004, 2022], labels=["a", "b", "c", "d"])
    return d


def test_fit_recovers_slope_per_sd():
    d = _sim(beta=-0.2)
    r = S.fit(d, "y", "x", "across")
    sd = d["x"].std()
    assert r["beta"] == pytest.approx(-0.2 * sd, abs=0.03)


def test_within_removes_artist_confound():
    d = _sim(beta=-0.2, art_sd=1.0)
    across = S.fit(d, "y", "x", "across")["beta"] / d["x"].std()
    within = S.fit(d, "y", "x", "within")["beta"]
    # across-artist estimate is pushed up by the star confound; within-artist is not
    assert across > 0
    within_raw = within / d["x"].std()
    assert within_raw == pytest.approx(-0.2, abs=0.05)


def test_two_lines_detects_inverted_u_and_not_line():
    u = S.two_lines(_sim(beta=0.0, quad=-0.3, seed=1), "y", "x")
    assert u["inverted_u"] and u["slope_below"] > 0 and u["slope_above"] < 0
    line = S.two_lines(_sim(beta=-0.2, seed=2), "y", "x")
    assert not line["inverted_u"]


def test_breakpoint_avoids_tied_minimum():
    z = np.r_[np.zeros(600), np.linspace(0.1, 2, 400)]
    xc = S._keep_both_sides(z, 0.0)
    below = z < xc
    assert below.mean() >= 0.05 and ((z > 0) & below).mean() >= 0.025


def test_charted_dedups_chart_entries():
    s = pd.DataFrame(
        {
            "id": [1, 2, 3],
            "on_hot100": [True, True, True],
            "hot100_key": ["a|x", "a|x", "b|y"],
            "hot100_first_date": pd.to_datetime(["1970-01-01", "1970-01-01", "1980-05-01"]),
            "n_changes": [20, 40, 30],
            "hot100_weeks": [10, 10, 1],
            "hot100_peak": [5, 5, 80],
            "genre_group": ["pop", "pop", None],
        }
    )
    h = S.charted(s)
    assert sorted(h["id"]) == [2, 3]
    assert h.loc[h["id"] == 2, "top10"].item() == 1.0
    assert h.loc[h["id"] == 3, "genre"].item() == "unknown"
    assert h.loc[h["id"] == 3, "peak"].item() == pytest.approx(-np.log(80))
