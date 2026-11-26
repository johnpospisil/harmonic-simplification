import pandas as pd
import pytest

from hs.models.decomposition import shift_share, turnover


def _cells(rows, level):
    df = pd.DataFrame(rows, columns=["decade", level, "n", "mean"])
    df["s"] = df["n"] * df["mean"]
    return df.set_index(["decade", level])[["n", "s"]]


def test_shift_share_pure_mix_and_pure_within():
    # genre means fixed, shares move from A-heavy to B-heavy -> all mix
    c = _cells(
        [(0, "A", 80, 3.0), (0, "B", 20, 2.0), (1, "A", 20, 3.0), (1, "B", 80, 2.0)], "genre"
    )
    r = shift_share(c, 0, 1)
    assert r["total"] == pytest.approx(-0.6)
    assert r["mix"] == pytest.approx(-0.6) and r["within"] == pytest.approx(0)
    # shares fixed, every genre drops by 0.5 -> all within
    c = _cells(
        [(0, "A", 50, 3.0), (0, "B", 50, 2.0), (1, "A", 50, 2.5), (1, "B", 50, 1.5)], "genre"
    )
    r = shift_share(c, 0, 1)
    assert r["within"] == pytest.approx(-0.5) and r["mix"] == pytest.approx(0)


def test_shift_share_parts_add_up_and_handle_new_genre():
    c = _cells([(0, "A", 60, 3.0), (0, "B", 40, 2.0), (1, "A", 30, 2.6), (1, "B", 50, 2.2),
                (1, "C", 20, 1.5)], "genre")  # fmt: skip
    r = shift_share(c, 0, 1)
    assert r["within"] + r["mix"] + r["interaction"] == pytest.approx(r["total"])


def test_turnover_entry_drives_change_when_stayers_flat():
    # stayer 'a' unchanged at 3.0; exiter 'x' at 3.0; entrant 'e' at 1.0 with half the songs
    c = _cells([(0, "a", 10, 3.0), (0, "x", 10, 3.0), (1, "a", 10, 3.0), (1, "e", 10, 1.0)],
               "artist")  # fmt: skip
    r = turnover(c, 0, 1)
    assert r["total"] == pytest.approx(-1.0)
    assert r["stayers"] == pytest.approx(0) and r["exit"] == pytest.approx(0)
    assert r["entry"] == pytest.approx(-1.0)
    assert r["stayers"] + r["entry"] + r["exit"] == pytest.approx(r["total"])
    assert r["n_stayers"] == 1
