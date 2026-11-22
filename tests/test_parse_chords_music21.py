"""Cross-check chord pitch classes against music21 for common chord types in all 12 roots."""

import pytest

from hs.build.parse_chords import parse_chordonomicon

harmony = pytest.importorskip("music21.harmony")

# Chordonomicon suffix -> music21 figure suffix. Together these cover >99.5% of tokens.
SUFFIX_TO_M21 = {
    "": "", "min": "m", "7": "7", "min7": "m7", "maj7": "maj7", "add9": "add9",
    "sus4": "sus4", "sus2": "sus2", "add13": "6", "9": "9", "7sus4": "7sus4", "dim": "dim",
    "add11": "add11", "min9": "m9", "minadd13": "m6", "dim7": "dim7", "maj9": "M9",
    "aug": "+", "minmaj7": "mM7", "dimb7": "m7b5", "no3d": "5",
}  # fmt: skip
ROOTS = {"C": "C", "Cs": "C#", "Db": "D-", "D": "D", "Eb": "E-", "E": "E", "F": "F",
         "Fs": "F#", "G": "G", "Ab": "A-", "A": "A", "Bb": "B-", "B": "B"}  # fmt: skip


@pytest.mark.parametrize("suffix", list(SUFFIX_TO_M21))
def test_pitch_classes_match_music21(suffix):
    mismatches = []
    for cn_root, m21_root in ROOTS.items():
        ours = parse_chordonomicon(cn_root + suffix).pcs
        m21_fig = m21_root + SUFFIX_TO_M21[suffix]
        if suffix == "no3d":
            m21_fig = m21_root + "power"
        theirs = frozenset(p.pitchClass for p in harmony.ChordSymbol(m21_fig).pitches)
        if ours != theirs:
            mismatches.append((cn_root + suffix, m21_fig, sorted(ours), sorted(theirs)))
    assert not mismatches, mismatches


def test_slash_bass_matches_music21():
    for cn, fig in [("A/Cs", "A/C#"), ("C/G", "C/G"), ("Amin7/G", "Am7/G"), ("C/Bb", "C/B-")]:
        ours = parse_chordonomicon(cn)
        cs = harmony.ChordSymbol(fig)
        assert ours.pcs == frozenset(p.pitchClass for p in cs.pitches), cn
        assert ours.bass == cs.bass().pitchClass, cn
