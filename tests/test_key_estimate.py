import numpy as np
import pytest

from hs.build.key_estimate import (
    KK,
    TEMPERLEY,
    collapse,
    error_type,
    features,
    fit_learned,
    rotate,
)
from hs.build.parse_chords import parse_chordonomicon as p


def feats(tokens: str) -> np.ndarray:
    return features([p(t) for t in tokens.split()])


C_MAJOR = "C F G C Amin F G C"
A_MINOR = "Amin Dmin E Amin Dmin E7 Amin"


@pytest.mark.parametrize("model", [KK, TEMPERLEY])
def test_profiles_find_obvious_keys(model):
    pred = model.predict(np.stack([feats(C_MAJOR), feats(A_MINOR)]))
    assert list(pred["est_tonic"]) == [0, 9]
    assert list(pred["est_mode"]) == ["major", "minor"]


@pytest.mark.parametrize("shift", range(12))
def test_transposition_invariance(shift):
    names = ["C", "Cs", "D", "Eb", "E", "F", "Fs", "G", "Ab", "A", "Bb", "B"]
    prog = ["C", "F", "G", "C"]
    base = {"C": 0, "F": 5, "G": 7}
    toks = " ".join(names[(base[c] + shift) % 12] for c in prog)
    pred = KK.predict(feats(toks)[None, :])
    assert pred["est_tonic"].iloc[0] == shift


def test_features_blocks_normalised_and_collapse():
    f = feats("C C C G G C")
    assert f.shape == (48,)
    assert np.isclose(f[:12].sum(), 1) and np.isclose(f[12:24].sum(), 1)
    assert f[24 + 0] == 1 and f[36 + 0] == 1  # first and last root = C
    assert len(collapse([p("C"), p("C"), p("G"), p("C")])) == 3


def test_rotate_roundtrip():
    f = feats(C_MAJOR)
    g = feats("G C D G Emin C D G")  # same progression up a fifth
    assert np.allclose(rotate(g, 7), f)


def test_learned_model_recovers_training_keys():
    X = np.stack([feats(C_MAJOR), feats(A_MINOR)] * 3)
    m = fit_learned(X, np.array([0, 9] * 3), np.array(["major", "minor"] * 3))
    pred = m.predict(np.stack([feats("G C D G Emin C D G"), feats("Emin Amin B Emin")]))
    assert list(pred["est_tonic"]) == [7, 4]
    assert list(pred["est_mode"]) == ["major", "minor"]


@pytest.mark.parametrize(
    "est,true,expected",
    [
        ((0, "major"), (0, "major"), "correct"),
        ((9, "minor"), (0, "major"), "relative"),
        ((0, "major"), (9, "minor"), "relative"),
        ((0, "minor"), (0, "major"), "parallel"),
        ((7, "major"), (0, "major"), "fifth"),
        ((5, "major"), (0, "major"), "fifth"),
        ((2, "major"), (0, "major"), "other"),
        ((0, "minor"), (0, "ambiguous"), "correct"),
    ],
)
def test_error_type(est, true, expected):
    assert error_type(*est, *true) == expected


def test_logit_model_recovers_training_keys():
    from hs.build.key_estimate import fit_logit

    X = np.stack([feats(C_MAJOR), feats(A_MINOR)] * 3)
    m = fit_logit(X, np.array([0, 9] * 3), np.array(["major", "minor"] * 3), l2=0.1)
    pred = m.predict(np.stack([feats("G C D G Emin C D G"), feats("Emin Amin B Emin")]))
    assert list(pred["est_tonic"]) == [7, 4]
    assert list(pred["est_mode"]) == ["major", "minor"]
    assert (pred["key_score"] <= 1).all() and (pred["key_margin"] >= 0).all()
