import pytest

from hs.build.parse_chords import parse_chordonomicon, parse_harte, parse_song

# token -> (expected label_full, triad, pitch classes)
CHORDONOMICON_CASES = [
    ("C", "C:maj", "maj", {0, 4, 7}),
    ("Amin", "A:min", "min", {9, 0, 4}),
    ("Fs", "F#:maj", "maj", {6, 10, 1}),
    ("Csmin", "C#:min", "min", {1, 4, 8}),
    ("Bb", "Bb:maj", "maj", {10, 2, 5}),
    ("Ebmin7", "Eb:min7", "min", {3, 6, 10, 1}),
    # 'sus' must not be read as a sharp
    ("Csus4", "C:sus4", "sus4", {0, 5, 7}),
    ("Cssus4", "C#:sus4", "sus4", {1, 6, 8}),
    ("Dsus2", "D:sus2", "sus2", {2, 4, 9}),
    ("A7sus4", "A:7sus4", "sus4", {9, 2, 4, 7}),
    # power chords and sixths
    ("Eno3d", "E:power", "power", {4, 11}),
    ("Gadd13", "G:maj(6)", "maj", {7, 11, 2, 4}),
    ("Aminadd13", "A:min(6)", "min", {9, 0, 4, 6}),
    # sevenths and extensions
    ("G7", "G:7", "maj", {7, 11, 2, 5}),
    ("Cmaj7", "C:maj7", "maj", {0, 4, 7, 11}),
    ("Cadd9", "C:maj(add9)", "maj", {0, 2, 4, 7}),
    ("D9", "D:7(9)", "maj", {2, 6, 9, 0, 4}),
    ("E7b9", "E:7(b9)", "maj", {4, 8, 11, 2, 5}),
    ("Bdim", "B:dim", "dim", {11, 2, 5}),
    ("Bdimb7", "B:hdim7", "dim", {11, 2, 5, 9}),
    ("Cdim7", "C:dim7", "dim", {0, 3, 6, 9}),
    ("Caug", "C:aug", "aug", {0, 4, 8}),
    ("Fminmaj7", "F:minmaj7", "min", {5, 8, 0, 4}),
    # slash chords: bass written as an interval above the root
    ("A/Cs", "A:maj/3", "maj", {9, 1, 4}),
    ("C/G", "C:maj/5", "maj", {0, 4, 7}),
    ("D/Fs", "D:maj/3", "maj", {2, 6, 9}),
    ("Amin7/G", "A:min7/b7", "min", {9, 0, 4, 7}),
    ("G/B", "G:maj/3", "maj", {7, 11, 2}),
    ("C/Bb", "C:maj/b7", "maj", {0, 4, 7, 10}),
    # trailing slash with no bass (1,563 tokens in corpus) is tolerated
    ("Cs/", "C#:maj", "maj", {1, 5, 8}),
]


@pytest.mark.parametrize("tok,full,triad,pcs", CHORDONOMICON_CASES)
def test_chordonomicon(tok, full, triad, pcs):
    c = parse_chordonomicon(tok)
    assert c is not None
    assert c.label_full == full
    assert c.triad == triad
    assert c.pcs == frozenset(pcs)


@pytest.mark.parametrize("tok", ["", "H", "Cfoo", "N.C.", "<verse_1>"])
def test_chordonomicon_rejects(tok):
    assert parse_chordonomicon(tok) is None


def test_enharmonic_roots_match():
    assert parse_chordonomicon("Fs").root == parse_chordonomicon("Gb").root
    assert parse_chordonomicon("Csmin").label_full == parse_chordonomicon("Dbmin").label_full


HARTE_CASES = [
    ("Ab:maj", "Ab:maj"),
    ("C:7/5", "C:7/5"),
    ("Db:maj/5", "C#:maj/5"),
    ("F:min/b3", "F:min/b3"),
    ("G:hdim7", "G:hdim7"),
    ("B:dim7", "B:dim7"),
    ("Gb:maj(9)", "F#:maj(add9)"),
    ("A:sus4(b7,9)", "A:7sus4(9)"),
    ("E:7(#9)", "E:7(#9)"),
    ("C:maj6", "C:maj(6)"),
    ("A:min6", "A:min(6)"),
    ("D:5", "D:power"),
    ("D:1", "D:power"),
    ("C:maj(*3)", "C:power"),
    ("C:(1,3,5)", "C:maj"),
    ("F#:min7", "F#:min7"),
    ("Cb:maj", "B:maj"),
    ("C:maj/b7", "C:maj/b7"),
    ("Eb:11", "Eb:7(9,11)"),
]


@pytest.mark.parametrize("label,full", HARTE_CASES)
def test_harte(label, full):
    c = parse_harte(label)
    assert c is not None
    assert c.label_full == full


@pytest.mark.parametrize("label", ["N", "X", "&pause", "C:weird"])
def test_harte_rejects(label):
    assert parse_harte(label) is None


@pytest.mark.parametrize(
    "cn,harte",
    [("Amin7", "A:min7"), ("Cs7", "C#:7"), ("Gadd13", "G:maj6"), ("Bdimb7", "B:hdim7"),
     ("D/Fs", "D:maj/3"), ("Eno3d", "E:5"), ("Fmaj9", "F:maj9"), ("Csus4", "C:sus4")],
)  # fmt: skip
def test_grammars_agree(cn, harte):
    assert parse_chordonomicon(cn) == parse_harte(harte)


def test_simple_label_collapses_extensions():
    assert parse_chordonomicon("Cadd9").simple == "maj"
    assert parse_chordonomicon("C/G").simple == "maj"
    assert parse_chordonomicon("D9").simple == "7"
    assert parse_chordonomicon("Amin11").simple == "min7"
    assert not parse_chordonomicon("C").is_extended
    assert parse_chordonomicon("Cadd9").is_extended


def test_parse_song_tracks_sections():
    chords, bad = parse_song("<intro_1> C G <verse_1> Amin Fzz F")
    assert bad == 1
    assert [(s, c.label_simple) for s, c in chords] == [
        ("intro", "C:maj"),
        ("intro", "G:maj"),
        ("verse", "A:min"),
        ("verse", "F:maj"),
    ]
