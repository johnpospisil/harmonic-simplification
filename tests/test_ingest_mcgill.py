import pytest

from hs.ingest.mcgill import _bar_chords, _split_content, parse_salami

FIXTURE = """# title: Test Song
# artist: Test Artist
# metre: 4/4
# tonic: C

0.0\tsilence
1.0\tA, intro, | C:maj | G:maj/5 |, (guitar
5.0\tB, verse, | A:min . F:maj . | C:maj(9,11) | x2
13.0\t| G:7 | (3/4) N |
# tonic: D
17.0\tC, chorus, | D:maj | ->
19.0\tsilence
20.0\tend
"""


@pytest.fixture
def song():
    return parse_salami(FIXTURE, 99)


def test_meta(song):
    m = song.meta
    assert m["title"] == "Test Song"
    assert m["tonic"] == "C"
    assert m["metre"] == "4/4"
    assert m["n_tonic_changes"] == 1
    assert m["duration_s"] == 20.0


def test_chord_sequence(song):
    seq = [c["chord"] for c in song.chords]
    # x2 expands the verse line; commas inside Harte extensions survive
    assert seq == [
        "C:maj",
        "G:maj/5",
        "A:min",
        "F:maj",
        "C:maj(9,11)",
        "A:min",
        "F:maj",
        "C:maj(9,11)",
        "G:7",
        "N",
        "D:maj",
    ]


def test_dot_extends_previous(song):
    a_min = song.chords[2]
    assert a_min["beats"] == 2 and a_min["bar_frac"] == 0.5


def test_timing(song):
    # verse line 5.0–13.0 holds 2 bars x2 repeats -> 2 s per bar
    c = song.chords
    assert c[2]["start_s"] == 5.0
    assert c[3]["start_s"] == 6.0  # F:maj at beat 2 of 4
    assert c[5]["start_s"] == 9.0  # second repeat
    assert c[4]["dur_s"] == 2.0


def test_sections_and_tonic(song):
    labels = [(s["letter"], s["label"]) for s in song.sections]
    assert labels == [("A", "intro"), ("B", "verse"), ("C", "chorus")]
    assert song.chords[-1]["tonic"] == "D"
    assert song.chords[0]["section_label"] == "intro"
    assert song.chords[8]["section_label"] == "verse"  # unlabelled line continues section


def test_split_content_handles_commas_in_chords():
    pre, bars, post = _split_content("A, verse, | C:maj(9,11) | x2, voice)")
    assert pre == "A, verse, "
    assert bars == "| C:maj(9,11) |"
    assert "x2" in post


def test_bar_chords_leading_dot_uses_previous():
    assert _bar_chords(" . . ", "G:maj") == [("G:maj", 2)]
