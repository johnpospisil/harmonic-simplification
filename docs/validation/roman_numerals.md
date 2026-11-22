# Roman numerals: rules and checks (P07)

Code: `src/hs/build/roman.py` · Report: `data/interim/roman_report.json` · 100-song sample (raw chords, not committed): `data/interim/roman_sample_100.md`

## Rules
- Numerals are named from the tonic with major-scale degrees and accidentals, in both modes. A minor key reads i, ii°, bIII, iv, v/V, bVI, bVII. Case shows quality; suffixes are `7`, `maj7`, `ø7`, `°`, `+`, `sus4`, `5` (power).
- **Category** (first match wins). The diatonic check uses triad + seventh tones; extensions and slash bass are ignored.
  1. **diatonic**: fits the scale. Minor keys accept natural or harmonic minor, so V and vii° count.
  2. **secondary**: a non-diatonic major or dominant-7 chord falling a fifth to a diatonic, non-tonic chord (`V7/ii`, `V/V`, `V/vi`). Power chords are excluded.
  3. **borrowed**: fits the parallel mode (e.g. bVII, bVI, iv in major; IV, I in minor).
  4. **chromatic**: anything else.
- McGill numerals use the annotated local tonic (each key area analysed separately) and the inferred mode (ambiguous → major).

## Category shares

| Corpus | Diatonic | Secondary | Borrowed | Chromatic |
|---|---|---|---|---|
| Chordonomicon (all) | 86.6% | 1.4% | 6.2% | 5.7% |
| — major-key songs | 85.2% | 1.6% | 6.7% | 6.5% |
| — minor-key songs | 91.4% | 0.9% | 4.6% | 3.1% |
| McGill (expert, 1958–91) | 80.3% | 1.6% | 8.8% | 9.4% |

The most common numerals (50k-song sample): I 20.4%, IV 15.4%, V 13.6%, vi 7.0%, i 6.0%, **bVII 5.4%**, bVI 4.0%, bIII 3.1%, ii 3.1%, iii 2.4%, iv 2.3%, V7 1.7%.

McGill is less diatonic than the tabs. This could be era (the tabs are mostly 2000s+), transcription simplification, or both; P16 compares matched songs to tell them apart.

## 100-song eyeball check (seed 18)
- **About 94/100 keys clearly right.** The numerals read as expected: I–V–vi–IV, i–bVI–bIII–bVII loops, ii–V–I, and secondary dominants resolving (`V7/ii`, `V/V`, `V/vi`).
- **One clear parallel-key error** (D major estimated for a D-minor song), which turns its diatonic chords into "borrowed". This matches the ~2% parallel-error rate in P06.
- **3–4 uncertain songs:** all power chords (mode undecidable), or unusual progressions where any key is debatable.
- **Systematic issue: blues dominant sevenths.** I7 and IV7 are chromatic under the current rule. Ignoring sevenths for the category check would move about 1% of chords (chromatic 5.9% → 4.9%, secondary 1.4% → 1.1%) and turn `C7→F` into a diatonic I7 instead of V7/IV. Pending a decision (see CLAUDE.md).
- Chains of secondary dominants (e.g. B → E → A in G) are only labelled at the last link whose target is diatonic. Earlier links are chromatic.

## Outputs
- `data/interim/chordonomicon_roman.parquet`: per song, `roman` (numerals with `<section>` tags kept) and `categories` (one letter per chord: d/s/b/c).
- `data/interim/mcgill_roman.parquet`: the same for 740 McGill songs, plus `mode`.
