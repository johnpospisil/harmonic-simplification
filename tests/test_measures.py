import math

import numpy as np
import pandas as pd
import pytest

from hs.build.measures import (
    TrigramModel,
    balanced_folds,
    canonical_loop,
    collapse,
    cond_entropy,
    lz76,
    song_measures,
    top_loop,
    windows,
)


def seq(s: str) -> list[str]:
    return s.split()


def test_collapse_merges_repeats_and_keeps_categories_aligned():
    assert collapse(seq("I I V vi vi IV"), "dddbdd") == (["I", "V", "vi", "IV"], "ddbd")


def test_windows():
    assert windows(10) == [(0, 10)]
    w = windows(100)
    assert len(w) == 5 and w[0] == (0, 32) and w[-1] == (68, 100)
    assert all(b - a == 32 for a, b in w)


def test_cond_entropy_deterministic_loop_is_zero():
    s = seq("I V vi IV") * 8
    assert cond_entropy(s, 1) == 0.0
    assert cond_entropy(s, 2) == 0.0


def test_cond_entropy_hand_computed():
    # pairs: (I,IV)x2 (IV,I)x2 (I,V)x2 (V,I)x1 -> only context I is uncertain (1 bit), weight 4/7
    s = seq("I IV I V I IV I V")
    assert cond_entropy(s, 1) == pytest.approx(4 / 7)


def test_cond_entropy_miller_madow_adds_positive_bias_correction():
    s = seq("I IV I V I IV I V")
    assert cond_entropy(s, 1, mm=True) > cond_entropy(s, 1)


def test_cond_entropy_random_sequence_near_log2_vocab():
    rng = np.random.default_rng(0)
    s = list(rng.choice(list("ABCD"), 20000))
    assert cond_entropy(s, 1) == pytest.approx(2.0, abs=0.01)


def test_lz76():
    assert lz76(list("aaaaaaaa")) == 2  # a | aaaaaaa
    assert lz76(list("abababab")) == 3  # a | b | abababab-ish
    assert lz76(list("abcdefgh")) == 8  # no repetition: one phrase per symbol


def test_canonical_loop_rotation_invariant():
    a = canonical_loop(("I", "V", "vi", "IV"))
    assert a == canonical_loop(("vi", "IV", "I", "V")) == canonical_loop(("IV", "I", "V", "vi"))


def test_top_loop_full_coverage_and_partial():
    loop, cov = top_loop(seq("I V vi IV") * 4)
    assert set(loop.split()) == {"I", "V", "vi", "IV"} and cov == 1.0
    loop, cov = top_loop(seq("I V vi IV I V vi IV ii iii bVII bVI"))
    assert cov == pytest.approx(8 / 12)


def test_top_loop_ignores_single_chord_vamp():
    assert top_loop(seq("I I I I"))[0] == ""


def test_song_measures_pop_loop():
    toks = seq("I V vi IV") * 10
    m = song_measures(toks, "d" * 40, [False] * 40)
    assert m["n_changes"] == 40 and not m["short"]
    assert m["distinct_chords"] == 4
    assert m["h1_w"] == 0.0 and m["h2_w"] == 0.0
    assert m["loop_coverage"] == 1.0
    assert m["nondiatonic_share"] == 0.0
    assert m["extended_share"] == 0.0


def test_song_measures_categories_and_short_flag():
    toks = seq("I bVII IV I V/vi vi #IV I")
    m = song_measures(toks, "dbddsdcd", [True, False] * 4)
    assert m["short"]
    assert m["nondiatonic_share"] == pytest.approx(3 / 8)
    assert m["nondiatonic_excl_borrowed"] == pytest.approx(2 / 8)
    assert m["borrowed_share"] == pytest.approx(1 / 8)
    assert m["extended_share"] == 0.5


def test_trigram_model_surprisal():
    train = [seq("I V vi IV") * 10] * 50
    m = TrigramModel().fit(train)
    conventional = m.surprisal(seq("I V vi IV") * 3)
    unusual = m.surprisal(seq("I bII #IV VII bIII VI") * 2)
    assert conventional < 1.0 < unusual
    assert math.isnan(m.surprisal(["I", "V"]))


def test_balanced_folds_caps_each_decade():
    years = pd.Series([1965] * 100 + [2015] * 10000)
    f = balanced_folds(years, per_decade=50)
    dec_2010 = f[100:]
    assert (dec_2010 >= 0).sum() == 50
    assert (f[:100] >= 0).sum() == 50
    assert set(np.unique(f)) == {-1, 0, 1}


def test_stm_surprisal_orders_songs_sensibly():
    from hs.build.measures import stm_surprisal

    loop = stm_surprisal(seq("I V vi IV") * 8)
    two_loops = stm_surprisal(seq("I V vi IV") * 4 + seq("ii V I vi") * 4)
    varied = stm_surprisal([f"c{i % 16}" for i in range(32)])  # 16 chords, each twice
    all_new = stm_surprisal([f"c{i}" for i in range(32)])
    assert loop < two_loops < varied < all_new
    # every chord new: each costs at least log2 of the base vocab share it gets
    assert all_new > 4.0
    # plug-in h2 cannot tell the loop from the all-new sequence; stm can
    assert (
        cond_entropy(seq("I V vi IV") * 8, 2) == cond_entropy([f"c{i}" for i in range(32)], 2) == 0
    )


def test_stm_surprisal_first_chord_costs_log2_vocab():
    from hs.build.measures import STM_VOCAB, stm_surprisal

    assert stm_surprisal(["I"]) == pytest.approx(math.log2(STM_VOCAB))
