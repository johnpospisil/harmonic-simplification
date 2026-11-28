import matplotlib.pyplot as plt
import pandas as pd
import pytest

from hs.viz import figures, theme


def test_spread_keeps_order_and_gap():
    out = theme.spread([1.0, 1.05, 0.5], gap=0.2)
    assert out[2] == 0.5 and out[0] == 1.0 and out[1] == pytest.approx(1.2)


def test_need_rejects_empty_and_all_nan():
    with pytest.raises(ValueError):
        theme.need(pd.DataFrame({"x": []}), "empty")
    with pytest.raises(ValueError):
        theme.need(pd.DataFrame({"x": [float("nan")]}), "nan")
    assert len(theme.need(pd.DataFrame({"x": [1.0]}), "ok")) == 1


def test_save_writes_png_svg_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(theme, "FIG", tmp_path / "fig")
    monkeypatch.setattr(theme, "DATA", tmp_path / "data")
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    theme.save(fig, "t", pd.DataFrame({"a": [1.0]}))
    for f in ["fig/t.png", "fig/t.svg", "data/t.csv"]:
        assert (tmp_path / f).exists()


def test_vocab_sequence():
    roman = "<verse> I V7 V7 vi IV <chorus> IV I"
    assert figures.vocab_sequence(roman, "major") == ["I", "V", "vi", "IV", "I"]
    # minor tonic becomes vi, bVII becomes V
    assert figures.vocab_sequence("i bVII i", "minor") == ["vi", "V", "vi"]
