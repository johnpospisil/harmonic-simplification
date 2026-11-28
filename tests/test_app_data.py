import numpy as np
import pytest

from hs.build import app_data as A


def test_era_percentiles_midrank_within_window():
    year = np.array([2000, 2000, 2001, 2001, 2010])
    value = np.array([1.0, 2.0, 3.0, 4.0, 100.0])
    pct = A.era_percentiles(year, value, np.array([2000, 2010]), np.array([2.5, 100.0]), half=2)
    # 2000 window: 1,2,3,4 (2010 is out) -> 2.5 sits above two of four
    assert pct[0] == pytest.approx(50.0)
    # alone in its window: mid-rank of a tie with itself
    assert pct[1] == pytest.approx(50.0)


def test_era_percentiles_ties_and_nan():
    year = np.array([1990] * 4)
    value = np.array([1.0, 1.0, 1.0, np.nan])
    pct = A.era_percentiles(year, value, np.array([1990, 1990]), np.array([1.0, np.nan]))
    assert pct[0] == pytest.approx(50.0) and np.isnan(pct[1])


def test_top_chords_collapses_repeats_and_drops_sections():
    s = A.top_chords("<verse> I I V vi IV <chorus> I V", k=2)
    # changes: I V vi IV I V -> I 2/6, V 2/6
    assert s == "I 33|V 33"
    assert A.top_chords("<intro>") == ""
