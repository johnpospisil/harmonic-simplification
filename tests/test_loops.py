import pytest

from hs.models.loops import (
    MIXOLYDIAN,
    TWO_CHORD,
    corrected,
    family,
    normalise_loop,
    reduce_token,
    to_relative_major,
)


def test_reduce_token():
    assert [reduce_token(t) for t in ["V7", "bVImaj7", "I5", "Isus4", "vii°", "ii7"]] == [
        "V", "bVI", "I", "I", "vii°", "ii",
    ]  # fmt: skip
    assert reduce_token("V/V") == "V/V"  # secondary chords never join a family


def test_relative_major_renumbering():
    assert [to_relative_major(t) for t in ["i", "bIII", "bVI", "bVII", "iv", "V", "ii°"]] == [
        "vi", "I", "IV", "V", "ii", "III", "vii°",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("loop", "mode", "fam"),
    [
        ("I V vi IV", "major", "I–V–vi–IV (axis)"),
        ("vi IV I V", "major", "I–V–vi–IV (axis)"),  # rotation
        ("bIII bVII i bVI", "minor", "I–V–vi–IV (axis)"),  # same loop numbered from minor
        ("I vi IV V7", "major", "I–vi–IV–V (doo-wop)"),
        ("i bVII bVI V", "minor", "i–bVII–bVI–V (Andalusian)"),
        ("I bVII IV I", "major", MIXOLYDIAN),
        ("I IV I IV", "major", TWO_CHORD),
        ("I IV V vi", "major", "other"),
    ],
)
def test_families(loop, mode, fam):
    assert family(normalise_loop(loop, mode)) == fam


def test_rogan_gladen_correction():
    # true share 0.5, recall 0.8, false-positive rate 0.05 -> observed 0.425
    assert corrected(0.425, 0.8, 0.05) == pytest.approx(0.5)
    assert corrected(0.01, 0.8, 0.05) == 0.0  # clipped
