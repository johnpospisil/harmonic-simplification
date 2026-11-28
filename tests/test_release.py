import numpy as np
import pandas as pd
import pytest

from hs import release as R


def _songs(n=3):
    d = {c: np.zeros(n) for c in R.COLUMNS}
    d.update({"id": [3, 1, 2], "year": [1990.0, 2001.0, np.nan], "year_source": ["mb"] * n,
              "genre_group": ["pop", None, "rock"], "est_tonic_name": ["C"] * n,
              "est_mode": ["major"] * n, "loop": ["I V vi IV", None, "I IV"],
              "date_uncertain": [True, None, False]})  # fmt: skip
    s = pd.DataFrame(d)
    s["track_title"] = "secret title"  # present in songs.parquet, must not leak
    s["artist_name"] = "someone"
    return s


def test_release_keeps_whitelist_only_and_sorts():
    out = R.build(_songs())
    assert list(out.columns) == list(R.COLUMNS.values())
    assert out["chordonomicon_id"].tolist() == [1, 2, 3]
    assert out["date_uncertain"].dtype == bool
    assert not any("title" in c or "artist" in c for c in out.columns)


def test_forbidden_names_are_rejected(monkeypatch):
    monkeypatch.setitem(R.COLUMNS, "track_title", "track_title")
    with pytest.raises(ValueError):
        R.build(_songs())


def test_data_card_documents_every_column():
    card = open("release/DATA_CARD.md").read()
    for c in R.COLUMNS.values():
        assert f"`{c}`" in card, c
