import pytest

from hs.build.parse_chords import parse_chordonomicon as p
from hs.build.roman import analyse, is_diatonic, numeral, song_roman

C, A = 0, 9


def rn(tokens: str, tonic: int, mode: str) -> list[tuple[str, str]]:
    return analyse([p(t) for t in tokens.split()], tonic, mode)


def test_axis_progression_major():
    assert rn("C G Amin F", C, "major") == [
        ("I", "diatonic"),
        ("V", "diatonic"),
        ("vi", "diatonic"),
        ("IV", "diatonic"),
    ]


def test_same_loop_in_relative_minor():
    # the same chords heard in A minor: i bVI bIII bVII
    assert [r for r, _ in rn("Amin F C G", A, "minor")] == ["i", "bVI", "bIII", "bVII"]
    assert {c for _, c in rn("Amin F C G", A, "minor")} == {"diatonic"}


@pytest.mark.parametrize(
    "tok,expected",
    [
        ("Cmaj7", "Imaj7"), ("Dmin7", "ii7"), ("G7", "V7"), ("Bdimb7", "viiø7"),
        ("Bdim", "vii°"), ("Csus4", "Isus4"), ("Gno3d", "V5"), ("Bb", "bVII"),
        ("Ab", "bVI"), ("Eb", "bIII"), ("Fmin", "iv"), ("Fs", "#IV"), ("Db", "bII"),
        ("Caug", "I+"), ("C/E", "I"), ("Cadd9", "I"),
    ],
)  # fmt: skip
def test_numerals_in_c_major(tok, expected):
    assert numeral(p(tok), C) == expected


def test_minor_key_harmonic_dominant_is_diatonic():
    # E major / E7 / G#dim in A minor are diatonic (harmonic minor); Em is too (natural)
    for tok in ["E", "E7", "Gsdim", "Emin", "Dmin", "F", "G", "C"]:
        assert is_diatonic(p(tok), A, "minor"), tok
    assert not is_diatonic(p("D"), A, "minor")  # IV major in minor: borrowed from A major


def test_borrowed_chords_in_major():
    assert rn("C Bb F C", C, "major")[1] == ("bVII", "borrowed")
    assert rn("C Fmin C", C, "major")[1] == ("iv", "borrowed")
    assert rn("C Ab Bb C", C, "major")[0:2] == [("I", "diatonic"), ("bVI", "borrowed")]


def test_secondary_dominants():
    assert rn("C A7 Dmin G7 C", C, "major")[1] == ("V7/ii", "secondary")
    assert rn("C D G C", C, "major")[1] == ("V/V", "secondary")
    assert rn("C E Amin", C, "major")[1] == ("V/vi", "secondary")
    assert rn("C Fs7 Bmin", C, "major")[1][1] != "secondary"  # B minor is not diatonic in C


def test_blues_sevenths_are_diatonic():
    # sevenths are ignored for the category: blues I7 / IV7 are diatonic
    assert rn("C7 F7 C7 G7 F7 C7", C, "major") == [
        ("I7", "diatonic"),
        ("IV7", "diatonic"),
        ("I7", "diatonic"),
        ("V7", "diatonic"),
        ("IV7", "diatonic"),
        ("I7", "diatonic"),
    ]
    assert rn("C C7 F", C, "major")[1] == ("I7", "diatonic")


def test_not_secondary_when_no_resolution():
    assert rn("C D F C", C, "major")[1] == ("II", "chromatic")
    # resolving to the tonic is just V, already diatonic
    assert rn("C G C", C, "major")[1] == ("V", "diatonic")
    # power chord moving down a fifth is not a functional dominant
    assert rn("C Dno3d G", C, "major")[1][1] != "secondary"


def test_chromatic():
    assert rn("C Fs C", C, "major")[1] == ("#IV", "chromatic")
    assert rn("C Db C", C, "major")[1] == ("bII", "chromatic")  # Neapolitan: Db is not in C minor


def test_song_roman_keeps_sections_and_codes():
    rn_str, cats = song_roman("<intro_1> C G <chorus_1> Amin F Bb", C, "major")
    assert rn_str == "<intro> I V <chorus> vi IV bVII"
    assert cats == "ddddb"
