import math

import numpy as np
import pandas as pd
import pytest

from hs.models import robustness as R


def test_section_tokens_keep_only_that_section():
    roman = "<intro> I <verse> I IV V <chorus> vi IV <verse> I IV"
    chords = "<intro> C <verse> C F G7 <chorus> Am F <verse> C Fmaj7"
    cats = "d" * 8
    rn, cc, ext = R.section_tokens(roman, cats, chords, "verse")
    assert rn == ["I", "IV", "V", "I", "IV"]
    assert cc == "ddddd"
    assert ext == [False, False, True, False, True]
    rn, _, _ = R.section_tokens(roman, cats, chords, "chorus")
    assert rn == ["vi", "IV"]


def test_section_categories_stay_aligned():
    roman = "<verse> I <chorus> bVII I"
    rn, cc, _ = R.section_tokens(roman, "dbd", "<verse> C <chorus> Bb C", "chorus")
    assert rn == ["bVII", "I"] and cc == "bd"


def test_section_overlap():
    j, same = R.section_overlap("<verse> I V vi IV <chorus> IV I V vi")
    assert j == 1.0 and same == 1.0
    j, same = R.section_overlap("<verse> I IV <chorus> I V")
    assert j == pytest.approx(1 / 3) and same == 0.0
    j, _ = R.section_overlap("<verse> I IV")
    assert math.isnan(j)


@pytest.mark.parametrize(
    ("est", "lo", "hi", "want"),
    [(-0.5, -0.6, -0.4, "survives"), (-0.2, -0.3, -0.1, "weaker"), (-1.2, -1.3, -1.1, "stronger"),
     (-0.4, -0.9, 0.1, "fails"), (0.3, 0.1, 0.5, "fails")],
)  # fmt: skip
def test_verdict(est, lo, hi, want):
    assert R.verdict(est, lo, hi, -0.5) == want


def test_trend_change_recovers_linear_slope_and_weights():
    rng = np.random.default_rng(0)
    n = 6000
    year = rng.integers(1955, 2023, n)
    d = pd.DataFrame({"year": year, "artist": rng.integers(0, 800, n).astype(str),
                      "n_changes": rng.integers(10, 80, n), "w": 1.0})  # fmt: skip
    d["stm_w"] = 3 - 0.01 * (year - 1955) + rng.normal(0, 0.3, n)
    est, se = R.trend_change(d)
    assert est == pytest.approx(-0.47, abs=4 * se)
    est_w, _ = R.trend_change(d.assign(w=rng.uniform(0.5, 2, n)))
    assert est_w == pytest.approx(-0.47, abs=0.05)
