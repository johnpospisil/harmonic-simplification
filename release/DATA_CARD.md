# Harmonic measures v1: data card

**What it is.** Per-song harmonic complexity measures for 658,242 songs in the Chordonomicon
dataset that passed our quality filters. These are the values behind *Four Chords and the Truth*.
File: `harmonic_measures_v1.csv.gz`, one row per song.

**What it isn't.** It holds no chord charts, Roman-numeral sequences, song titles, artist names,
chart positions, or Spotify or MusicBrainz identifiers. To get those, join to the original
Chordonomicon dataset on `chordonomicon_id`.

**Licence.** CC BY-NC 4.0 (attribution, non-commercial), matching the source dataset. Please
cite both this release and Chordonomicon (Kantarelis et al., 2024).

**Built by** `make release` (`hs.release`), from `data/processed/songs.parquet`.

## Columns

| Column | Type | Meaning |
|---|---|---|
| `chordonomicon_id` | int | Row `id` in Chordonomicon v2 (join key) |
| `year` | int, nullable | Corrected release year: the earliest of the Chordonomicon date, the MusicBrainz date (second-earliest distinct release) and the Hot 100 debut. Empty for the 238k songs with no date |
| `year_source` | text | Which source set `year`: `chordonomicon`, `musicbrainz`, `hot100`, or `mb+hot100` (a Chordonomicon date judged too early was replaced) |
| `date_checked` | bool | The year was checked against MusicBrainz or the Hot 100 |
| `date_uncertain` | bool | Unchecked, and dated far later than the artist's other songs, so possibly a reissue date |
| `in_window` | bool | `year` is in 1955–2023, the analysis window (the article's trends use 1955–2022) |
| `genre_group` | text, nullable | One of 19 groups built from the artist's Spotify sub-genres (`config/genre_map.csv` in the repo). Empty = unknown (38%) |
| `possible_cover` | bool | Another artist has an earlier song with the same title. A broad flag: it includes different songs that share a title |
| `on_hot100` | bool | Matched to a Billboard Hot 100 entry (9,343 songs) |
| `key_tonic` | text | Estimated tonic (C, C#, … B) |
| `key_mode` | text | Estimated mode: `major` or `minor` |
| `key_low_confidence` | bool | The key estimate is uncertain (about 1 song in 5) |
| `n_changes` | int | Chord changes after collapsing repeats (always ≥ 8) |
| `distinct_chords` | int | Distinct Roman numerals in the whole song |
| `distinct_w` | float | Distinct numerals per 32-change window (mean of up to 5 windows) |
| `h1_w` | float | Conditional entropy of the next chord given the previous one, bits (windowed, Miller–Madow for short songs) |
| `h2_w` | float | Plug-in conditional entropy given the previous two chords. Kept for transparency only: it is degenerate on 32-chord windows |
| `lz_w` | float | Lempel–Ziv (LZ76) phrases per chord (windowed). Lower = more compressible |
| `chord_surprise` | float | **Headline.** Mean online surprisal of each chord given the song's own earlier chords (IDyOM-style short-term model, Witten–Bell backoff), bits per chord, windowed. Lower = more predictable |
| `main_loop` | text, nullable | The song's most-used 4-chord cycle in Roman numerals (rotation-invariant) |
| `loop_coverage` | float | Share of chord positions covered by any rotation of `main_loop` |
| `nondiatonic_share` | float | Share of chords outside the key (secondary + borrowed + chromatic) |
| `nondiatonic_excl_borrowed` | float | The same without chords borrowed from the parallel mode |
| `secondary_share` | float | Share of secondary dominants (e.g. V7/ii) |
| `borrowed_share` | float | Share of chords borrowed from the parallel mode |
| `chromatic_share` | float | Share of other chromatic chords |
| `extended_share` | float | Share of chords with a 7th or other added tone |
| `conventionality_surprisal` | float | Mean surprisal under a corpus trigram model trained on a decade-balanced sample, with 2-fold cross-fitting. Lower = more conventional moves |

## How the values were made

1. **Chords:** the tab chords were parsed. Only 1 token in 52 million failed.
2. **Key:** estimated with a model trained on McGill Billboard expert keys. In cross-validation
   it got 83.4% of tonics and 92.9% of modes right.
3. **Roman numerals:** each chord was converted to a numeral in that key. Minor keys are
   numbered from the minor tonic. Triad tones decide diatonic vs non-diatonic, and sevenths are
   measured separately.
4. **Measures:** computed on numerals with consecutive repeats collapsed.

Validation and robustness are documented in the repo, in `docs/models/` (McGill comparison,
robustness checks).

## Known limitations

- **These are fan transcriptions, not recordings.** Against expert transcriptions (322 songs,
  1958–1991), `chord_surprise`, loops and out-of-key shares are unbiased. Tabs show about 40%
  fewer extended chords, and slightly fewer distinct chords.
- **Coverage isn't uniform.** The corpus favours guitar-friendly and popular songs, and covers
  recent decades much more densely than early ones.
- **Dates:** about 1 in 8 post-2000 songs may carry a reissue date. Where it was checked it has
  been corrected, and the rest are flagged with `date_uncertain`.
- **Genre is per artist, not per song.**
