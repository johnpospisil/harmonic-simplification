import pandas as pd

from hs.build.dedup import cover_pairs, keep_best, moves


def _df(**cols):
    df = pd.DataFrame(cols)
    df["drop_reason"] = pd.Series(pd.NA, index=df.index, dtype="string")
    df["dup_of"] = pd.Series(pd.NA, index=df.index, dtype="Int64")
    return df


def test_keep_best_keeps_longest_then_lowest_id():
    df = _df(id=[1, 2, 3, 4], a=["x", "x", "x", "y"], n_changes=[10, 30, 30, 5])
    keep_best(df, "a", pd.Series(True, index=df.index), "dup")
    assert list(df["drop_reason"].fillna("")) == ["dup", "", "dup", ""]
    assert df.loc[0, "dup_of"] == 2 and df.loc[2, "dup_of"] == 2


def test_keep_best_ignores_already_dropped_and_missing_keys():
    df = _df(id=[1, 2, 3], a=["x", "x", None], n_changes=[50, 20, 40])
    df.loc[0, "drop_reason"] = "short"  # can't win its group
    keep_best(df, "a", pd.Series(True, index=df.index), "dup")
    assert list(df["drop_reason"].fillna("")) == ["short", "", ""]


def test_moves_is_transposition_invariant():
    assert moves("C G Amin F C") == moves("D A Bmin G D")
    assert moves("<verse_1> C C G") == moves("C G")
    assert moves("C G Amin F") != moves("C F G C")


def test_cover_pairs_flags_later_versions_by_other_artists_only():
    df = _df(
        id=[1, 2, 3, 4],
        title_norm=["yesterday", "yesterday", "yesterday", "solo"],
        artist_key=["beatles", "ray", "beatles", "z"],
        year_corrected=pd.array([1965, 1967, 1970, 1990], dtype="Int64"),
        chords=["F Emin A7 Dmin", "G Fsmin B7 Emin", "F Emin A7 Dmin", "C G"],
    )
    p = cover_pairs(df).set_index("id")
    assert list(p.index) == [2]  # id 3 is the same artist; id 4's title is unique
    assert p.loc[2, "orig_id"] == 1 and p.loc[2, "cover_sim"] == 1.0
