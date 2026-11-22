# Roman numerals: rules and checks (P07)

Code: `src/hs/build/roman.py` · Report: `data/interim/roman_report.json` · 100-song sample (raw chords, not committed): `data/interim/roman_sample_100.md`

## Rules
- Numerals are named from the tonic with major-scale degrees and accidentals, in both modes. A minor key reads i, ii°, bIII, iv, v/V, bVI, bVII. Case shows quality; suffixes are `7`, `maj7`, `ø7`, `°`, `+`, `sus4`, `5` (power).
- **Category** (first match wins). The check uses **triad tones only**: sevenths, extensions and slash bass are ignored, so blues I7/IV7 are diatonic (decision 2026-11-22). Sevenths are measured separately by `extended_share`.
  1. **diatonic**: fits the scale. Minor keys accept natural or harmonic minor, so V and vii° count.
  2. **secondary**: a non-diatonic major or dominant-7 chord falling a fifth to a diatonic, non-tonic chord (`V7/ii`, `V/V`, `V/vi`). Power chords are excluded.
  3. **borrowed**: fits the parallel mode (e.g. bVII, bVI, iv in major; IV, I in minor).
  4. **chromatic**: anything else.
- McGill numerals use the annotated local tonic (each key area analysed separately) and the inferred mode (ambiguous → major).

## Category shares

| Corpus | Diatonic | Secondary | Borrowed | Chromatic |
|---|---|---|---|---|
| Chordonomicon (all) | 87.6% | 1.2% | 6.4% | 4.8% |
| — major-key songs | 86.3% | 1.3% | 6.8% | 5.6% |
| — minor-key songs | 91.8% | 0.9% | 5.1% | 2.2% |
| McGill (expert, 1958–91) | 85.7% | 1.1% | 9.3% | 4.0% |

Before the triad-only change (sevenths included): Chordonomicon 86.6% diatonic, McGill 80.3%. The change moves McGill more because the experts transcribe many more dominant sevenths.

The most common numerals (50k-song sample): I 20.4%, IV 15.4%, V 13.6%, vi 7.0%, i 6.0%, **bVII 5.4%**, bVI 4.0%, bIII 3.1%, ii 3.1%, iii 2.4%, iv 2.3%, V7 1.7%.

McGill is slightly less diatonic than the tabs and uses far more borrowed chords. This could be era (the tabs are mostly 2000s+), transcription simplification, or both; P16 compares matched songs to tell them apart.

## 100-song eyeball check (seed 18)
- **About 94/100 keys clearly right.** The numerals read as expected: I–V–vi–IV, i–bVI–bIII–bVII loops, ii–V–I, and secondary dominants resolving (`V7/ii`, `V/V`, `V/vi`).
- **One clear parallel-key error** (D major estimated for a D-minor song), which turns its diatonic chords into "borrowed". This matches the ~2% parallel-error rate in P06.
- **3–4 uncertain songs:** all power chords (mode undecidable), or unusual progressions where any key is debatable.
- **Blues dominant sevenths** were chromatic under the first rule (seventh tones included). **Resolved 2026-11-22:** categories now use triad tones, so I7/IV7 are diatonic and `C7→F` reads as I7 rather than V7/IV.
- Chains of secondary dominants (e.g. B → E → A in G) are only labelled at the last link whose target is diatonic. Earlier links are chromatic.

## Outputs
- `data/interim/chordonomicon_roman.parquet`: per song, `roman` (numerals with `<section>` tags kept) and `categories` (one letter per chord: d/s/b/c).
- `data/interim/mcgill_roman.parquet`: the same for 740 McGill songs, plus `mode`.
